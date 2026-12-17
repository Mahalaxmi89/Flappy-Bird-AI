"""
Gameplay telemetry collection and persistent storage (CSV + SQLite + JSON settings).

Stores:
- data/gameplay.csv: Combined sample training dataset + recorded player sessions for Scikit-learn.
- data/player_history.db: SQLite database for player sessions and per-mode high scores.
- data/settings.json: User preferences (bird skin, visual theme, mute settings, last mode).
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

import numpy as np
import pandas as pd

import config

CSV_COLUMNS = [
    "timestamp",
    "source",
    "mode",
    "score",
    "survival_time",
    "flaps",
    "collisions",
    "flap_rate",
    "score_per_sec",
    "avg_gap_offset",
    "collision_reason",
    "skill_label",
]


def compute_rule_skill_label(score: int, survival_time: float, flap_rate: float) -> str:
    """
    Deterministic baseline performance rubric used to label baseline training rows
    and as a safe fallback when ML training data is insufficient.
    """
    score_per_sec = score / max(survival_time, 1.0)
    composite = score * 1.4 + survival_time * 0.45 + score_per_sec * 12.0
    if 1.2 <= flap_rate <= 2.9:
        composite += 2.0

    if score >= 18 or (score >= 14 and survival_time >= 24.0) or composite >= 36.0:
        return "Advanced"
    if score >= 6 or survival_time >= 11.0 or composite >= 15.0:
        return "Intermediate"
    return "Beginner"


def _build_sample_dataset() -> pd.DataFrame:
    """Create a realistic 48-row labeled baseline training dataset across all 3 skill tiers."""
    rng = np.random.default_rng(2026)
    rows: List[Dict[str, Any]] = []
    tiers = [
        # (skill_label, count, score_range, time_per_pt, flap_rate_range, offset_range)
        ("Beginner", 16, (0, 5), (1.4, 2.5), (2.2, 4.1), (26.0, 58.0)),
        ("Intermediate", 16, (6, 16), (1.2, 1.8), (1.5, 2.8), (14.0, 34.0)),
        ("Advanced", 16, (18, 42), (0.95, 1.45), (1.3, 2.4), (5.0, 19.0)),
    ]

    for idx_tier, (label, count, s_rng, t_rng, fr_rng, off_rng) in enumerate(tiers):
        for i in range(count):
            score = int(rng.integers(s_rng[0], s_rng[1] + 1))
            base_time = max(1.8, score * float(rng.uniform(*t_rng)) + float(rng.uniform(1.2, 4.0)))
            flap_rate = round(float(rng.uniform(*fr_rng)), 3)
            flaps = max(1, int(round(base_time * flap_rate)))
            actual_rate = round(flaps / base_time, 3)
            score_per_sec = round(score / base_time, 3)
            avg_offset = round(float(rng.uniform(*off_rng)), 2)
            reason = str(rng.choice(["top_pipe", "bottom_pipe", "ground", "ceiling"], p=[0.38, 0.38, 0.18, 0.06]))
            rows.append(
                {
                    "timestamp": f"2026-01-{(idx_tier * 16 + i) % 28 + 1:02d}T12:00:00",
                    "source": "baseline",
                    "mode": str(rng.choice(["classic", "ai_challenge", "survival"])),
                    "score": score,
                    "survival_time": round(base_time, 2),
                    "flaps": flaps,
                    "collisions": 1,
                    "flap_rate": actual_rate,
                    "score_per_sec": score_per_sec,
                    "avg_gap_offset": avg_offset,
                    "collision_reason": reason,
                    "skill_label": label,
                }
            )
    return pd.DataFrame(rows, columns=CSV_COLUMNS)


class DataCollector:
    """Handles persistence of gameplay runs, high scores, and user settings."""

    def __init__(
        self,
        csv_path: Path = config.GAMEPLAY_CSV,
        db_path: Path = config.PLAYER_DB,
        settings_path: Path = config.SETTINGS_JSON,
    ) -> None:
        self.csv_path = Path(csv_path)
        self.db_path = Path(db_path)
        self.settings_path = Path(settings_path)
        self._ensure_storage()

    def _ensure_storage(self) -> None:
        self.csv_path.parent.mkdir(parents=True, exist_ok=True)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        if not self.csv_path.exists() or self.csv_path.stat().st_size == 0:
            sample_df = _build_sample_dataset()
            sample_df.to_csv(self.csv_path, index=False)

        with self._connect_db() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    score INTEGER NOT NULL,
                    survival_time REAL NOT NULL,
                    flaps INTEGER NOT NULL,
                    collisions INTEGER NOT NULL,
                    flap_rate REAL NOT NULL,
                    score_per_sec REAL NOT NULL,
                    avg_gap_offset REAL NOT NULL,
                    collision_reason TEXT NOT NULL,
                    skill_label TEXT NOT NULL,
                    confidence REAL NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS high_scores (
                    mode TEXT PRIMARY KEY,
                    best_score INTEGER NOT NULL
                )
                """
            )
            conn.commit()

        if not self.settings_path.exists():
            self.save_settings(self.default_settings())

    @contextmanager
    def _connect_db(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path))
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @staticmethod
    def default_settings() -> Dict[str, Any]:
        return {
            "skin": "sky_jay",
            "theme": "auto",
            "music_muted": False,
            "sfx_muted": False,
            "selected_mode": "classic",
        }

    def load_settings(self) -> Dict[str, Any]:
        defaults = self.default_settings()
        if not self.settings_path.exists():
            return defaults
        try:
            with self.settings_path.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                defaults.update(data)
        except (OSError, json.JSONDecodeError):
            pass
        return defaults

    def save_settings(self, settings: Dict[str, Any]) -> None:
        self.settings_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with self.settings_path.open("w", encoding="utf-8") as fh:
                json.dump(settings, fh, indent=2)
        except OSError:
            pass

    def record_session(
        self,
        mode: str,
        score: int,
        survival_time: float,
        flaps: int,
        collisions: int,
        avg_gap_offset: float,
        collision_reason: str,
        skill_label: str,
        confidence: float,
    ) -> Dict[str, Any]:
        """Save a finished game session to SQLite and append it to gameplay.csv."""
        self._ensure_storage()
        timestamp = datetime.now().isoformat(timespec="seconds")
        safe_time = round(max(0.1, float(survival_time)), 2)
        flap_rate = round(float(flaps) / max(0.5, safe_time), 3)
        score_per_sec = round(float(score) / max(0.5, safe_time), 3)
        safe_offset = round(float(avg_gap_offset), 2)

        with self._connect_db() as conn:
            conn.execute(
                """
                INSERT INTO sessions (
                    timestamp, mode, score, survival_time, flaps, collisions,
                    flap_rate, score_per_sec, avg_gap_offset, collision_reason,
                    skill_label, confidence
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    timestamp,
                    mode,
                    int(score),
                    safe_time,
                    int(flaps),
                    int(collisions),
                    flap_rate,
                    score_per_sec,
                    safe_offset,
                    collision_reason,
                    skill_label,
                    round(float(confidence), 3),
                ),
            )
            cur = conn.execute("SELECT best_score FROM high_scores WHERE mode = ?", (mode,))
            row = cur.fetchone()
            prev_best = int(row[0]) if row else 0
            new_best = max(prev_best, int(score))
            conn.execute(
                """
                INSERT INTO high_scores (mode, best_score) VALUES (?, ?)
                ON CONFLICT(mode) DO UPDATE SET best_score = excluded.best_score
                """,
                (mode, new_best),
            )
            conn.commit()

        # Append to CSV using the baseline rubric for clean supervised retraining labels
        training_label = compute_rule_skill_label(int(score), safe_time, flap_rate)
        csv_row = pd.DataFrame(
            [
                {
                    "timestamp": timestamp,
                    "source": "player",
                    "mode": mode,
                    "score": int(score),
                    "survival_time": safe_time,
                    "flaps": int(flaps),
                    "collisions": int(collisions),
                    "flap_rate": flap_rate,
                    "score_per_sec": score_per_sec,
                    "avg_gap_offset": safe_offset,
                    "collision_reason": collision_reason,
                    "skill_label": training_label,
                }
            ],
            columns=CSV_COLUMNS,
        )
        csv_row.to_csv(self.csv_path, mode="a", header=not self.csv_path.exists(), index=False)

        return {
            "timestamp": timestamp,
            "mode": mode,
            "score": int(score),
            "survival_time": safe_time,
            "flaps": int(flaps),
            "collisions": int(collisions),
            "flap_rate": flap_rate,
            "score_per_sec": score_per_sec,
            "avg_gap_offset": safe_offset,
            "collision_reason": collision_reason,
            "skill_label": skill_label,
            "confidence": float(confidence),
            "is_new_high_score": int(score) > prev_best and int(score) > 0,
            "mode_high_score": new_best,
        }

    def get_high_score(self, mode: Optional[str] = None) -> int:
        """Return best score for a specific mode, or overall best score if mode is None."""
        self._ensure_storage()
        with self._connect_db() as conn:
            if mode is None:
                row = conn.execute("SELECT MAX(best_score) FROM high_scores").fetchone()
            else:
                row = conn.execute("SELECT best_score FROM high_scores WHERE mode = ?", (mode,)).fetchone()
        return int(row[0]) if row and row[0] is not None else 0

    def get_all_high_scores(self) -> Dict[str, int]:
        self._ensure_storage()
        scores = {m: 0 for m in config.GAME_MODES}
        with self._connect_db() as conn:
            for mode, best in conn.execute("SELECT mode, best_score FROM high_scores").fetchall():
                scores[mode] = int(best)
        return scores

    def get_player_sessions_df(self) -> pd.DataFrame:
        """Return player's recorded runs from SQLite as a Pandas DataFrame."""
        self._ensure_storage()
        with self._connect_db() as conn:
            df = pd.read_sql_query("SELECT * FROM sessions ORDER BY id ASC", conn)
        return df

    def get_player_game_count(self) -> int:
        self._ensure_storage()
        with self._connect_db() as conn:
            row = conn.execute("SELECT COUNT(*) FROM sessions").fetchone()
        return int(row[0]) if row else 0

    def get_training_dataframe(self) -> pd.DataFrame:
        """Load gameplay.csv safely for Scikit-learn training."""
        self._ensure_storage()
        try:
            df = pd.read_csv(self.csv_path)
            if df.empty or not set(["score", "survival_time", "flaps", "skill_label"]).issubset(df.columns):
                return _build_sample_dataset()
            return df
        except Exception:
            return _build_sample_dataset()

    def clear_player_history(self) -> None:
        """Clear recorded player runs (keeps baseline training data intact)."""
        self._ensure_storage()
        with self._connect_db() as conn:
            conn.execute("DELETE FROM sessions")
            conn.execute("DELETE FROM high_scores")
            conn.commit()
        try:
            df = self.get_training_dataframe()
            baseline_only = df[df["source"] == "baseline"]
            if baseline_only.empty:
                baseline_only = _build_sample_dataset()
            baseline_only.to_csv(self.csv_path, index=False)
        except Exception:
            _build_sample_dataset().to_csv(self.csv_path, index=False)
