"""
AI Player Performance Analyzer & Supportive Coach.

Classifies player runs using the trained Scikit-learn model (with graceful
rule-based fallback) and generates personalized, data-backed coaching tips.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional

import joblib
import pandas as pd

import config
from ai.data_collector import DataCollector, compute_rule_skill_label
from ai.train_model import FEATURE_COLUMNS, TrainingReport, train_skill_model


@dataclass
class SkillPrediction:
    """Result of classifying a player's skill level."""
    level: str
    confidence: float
    probabilities: Dict[str, float]
    model_source: str  # 'Scikit-learn RandomForest' or 'Rule-Based Baseline'


class PlayerAnalyzer:
    """Loads/retrains the ML classifier and generates coaching feedback."""

    def __init__(
        self,
        data_collector: Optional[DataCollector] = None,
        model_path: Path = config.MODEL_PATH,
    ) -> None:
        self.collector = data_collector or DataCollector()
        self.model_path = Path(model_path)
        self.pipeline = None
        self.model_metadata: Dict[str, object] = {}
        self.load_or_train()

    def load_or_train(self) -> None:
        """Load saved joblib model or train one from gameplay.csv."""
        if self.model_path.exists():
            try:
                bundle = joblib.load(self.model_path)
                self.pipeline = bundle["pipeline"]
                self.model_metadata = {
                    "sample_count": bundle.get("sample_count", 0),
                    "player_sample_count": bundle.get("player_sample_count", 0),
                    "cv_accuracy": bundle.get("cv_accuracy"),
                }
                return
            except Exception:
                self.pipeline = None

        report = train_skill_model(self.collector, self.model_path)
        if report.success and self.model_path.exists():
            try:
                bundle = joblib.load(self.model_path)
                self.pipeline = bundle["pipeline"]
                self.model_metadata = {
                    "sample_count": report.sample_count,
                    "player_sample_count": report.player_sample_count,
                    "cv_accuracy": report.cv_accuracy,
                }
            except Exception:
                self.pipeline = None

    def retrain_model(self) -> TrainingReport:
        """Explicitly retrain the Scikit-learn classifier on latest CSV data."""
        report = train_skill_model(self.collector, self.model_path)
        if report.success:
            self.load_or_train()
        return report

    def maybe_retrain_after_game(self) -> Optional[TrainingReport]:
        """Retrain periodically every N player games so the model genuinely updates."""
        total_player_games = self.collector.get_player_game_count()
        if total_player_games > 0 and total_player_games % config.RETRAIN_EVERY_N_GAMES == 0:
            return self.retrain_model()
        return None

    def classify_performance(self, score: int, survival_time: float, flaps: int) -> SkillPrediction:
        """Classify performance into Beginner, Intermediate, or Advanced."""
        safe_time = max(0.5, float(survival_time))
        flap_rate = float(flaps) / safe_time
        score_per_sec = float(score) / safe_time

        if self.pipeline is not None:
            try:
                row = pd.DataFrame(
                    [
                        {
                            "score": float(score),
                            "survival_time": float(survival_time),
                            "flaps": float(flaps),
                            "flap_rate": flap_rate,
                            "score_per_sec": score_per_sec,
                        }
                    ],
                    columns=FEATURE_COLUMNS,
                )
                probs_arr = self.pipeline.predict_proba(row)[0]
                classes = list(self.pipeline.classes_)
                prob_map = {cls: round(float(p), 3) for cls, p in zip(classes, probs_arr)}
                best_idx = int(probs_arr.argmax())
                return SkillPrediction(
                    level=str(classes[best_idx]),
                    confidence=float(probs_arr[best_idx]),
                    probabilities=prob_map,
                    model_source="Scikit-learn RandomForest",
                )
            except Exception:
                pass

        # Safe fallback when insufficient training data or model load error
        fallback_level = compute_rule_skill_label(score, safe_time, flap_rate)
        probs = {lvl: (0.78 if lvl == fallback_level else 0.11) for lvl in config.SKILL_LEVELS}
        return SkillPrediction(
            level=fallback_level,
            confidence=0.78,
            probabilities=probs,
            model_source="Rule-Based Baseline",
        )

    def get_current_player_tier(self) -> SkillPrediction:
        """Estimate the player's current overall skill tier from recent history."""
        df = self.collector.get_player_sessions_df()
        if df.empty:
            return SkillPrediction(
                level="Beginner",
                confidence=0.70,
                probabilities={"Beginner": 0.70, "Intermediate": 0.20, "Advanced": 0.10},
                model_source="Default Cold-Start",
            )
        recent = df.tail(5)
        avg_score = int(round(float(recent["score"].mean())))
        avg_time = float(recent["survival_time"].mean())
        avg_flaps = int(round(float(recent["flaps"].mean())))
        return self.classify_performance(avg_score, avg_time, avg_flaps)

    @staticmethod
    def generate_coach_feedback(
        score: int,
        survival_time: float,
        flaps: int,
        collision_reason: str,
        avg_gap_offset: float,
        prediction: SkillPrediction,
        history_df: Optional[pd.DataFrame] = None,
    ) -> str:
        """Generate supportive, actionable coaching feedback grounded in actual metrics."""
        safe_time = max(0.5, float(survival_time))
        flap_rate = flaps / safe_time
        tips = []

        # 1. Personalized encouragement based on trend vs history
        if history_df is not None and len(history_df) >= 2:
            prev_avg = float(history_df.iloc[:-1]["score"].mean())
            if score > prev_avg + 2:
                tips.append(f"Great jump—you beat your {prev_avg:.1f} average score!")
            elif score >= prev_avg:
                tips.append(f"Solid consistency right above your {prev_avg:.1f} average.")

        # 2. Collision-specific spatial feedback
        if collision_reason == "ceiling":
            tips.append("You hit the upper boundary—pause a beat after each flap when flying high.")
        elif collision_reason == "ground":
            tips.append("Try tapping a little earlier before descending near the ground.")
        elif collision_reason == "top_pipe":
            tips.append("You clipped the upper pipe—wait slightly longer before flapping through high gaps.")
        elif collision_reason == "bottom_pipe":
            tips.append("You grazed the lower pipe—tap slightly sooner to stay aligned with the gap center.")

        # 3. Flap rhythm & gap-centering analysis
        if flap_rate > 3.1:
            tips.append(
                f"Your tap pace was fast ({flap_rate:.1f}/s); calmer, rhythmic taps help stabilize altitude."
            )
        elif flap_rate < 1.15 and survival_time > 2.5:
            tips.append(
                f"Your tap pace was light ({flap_rate:.1f}/s); quicker double-taps can recover steep drops."
            )
        elif avg_gap_offset > 38.0 and score >= 1:
            tips.append(
                f"Average gap offset was {avg_gap_offset:.0f}px—aiming closer to the gap center gives extra margin."
            )
        elif prediction.level == "Advanced":
            tips.append(
                f"Sharp flight control ({flap_rate:.1f} flaps/s, {avg_gap_offset:.0f}px avg offset)—try Survival or AI Challenge!"
            )

        if not tips:
            tips.append(
                f"Steady rhythm at {flap_rate:.1f} flaps/s. Keep aiming for the middle third of each pipe gap."
            )

        return " ".join(tips[:2])
