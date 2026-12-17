"""
Statistics Dashboard powered by Pandas and Matplotlib.

Analyzes recorded player gameplay history and renders dark-themed
Matplotlib progress charts directly onto Pygame surfaces.
"""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from typing import Dict, List

# Ensure Matplotlib uses a writable config/cache directory before importing pyplot
os.environ.setdefault("MPLCONFIGDIR", os.path.join(tempfile.gettempdir(), "flappy_bird_ai_mpl"))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import pygame

import config
from ai.data_collector import DataCollector


@dataclass
class DashboardSummary:
    """Aggregated player metrics computed with Pandas."""
    total_games: int
    highest_score: int
    average_score: float
    average_survival_time: float
    average_flaps: float
    latest_skill: str
    skill_counts: Dict[str, int]
    recent_rows: List[Dict[str, object]]


class StatisticsDashboard:
    """Computes summary metrics and renders Matplotlib charts for Pygame."""

    def __init__(self, data_collector: DataCollector) -> None:
        self.collector = data_collector
        self._cached_surface: pygame.Surface | None = None
        self._cache_key: tuple | None = None

    def invalidate_cache(self) -> None:
        self._cached_surface = None
        self._cache_key = None

    def load_dataframe(self, include_baseline: bool = False) -> pd.DataFrame:
        """Load player gameplay history (or combined CSV if include_baseline=True)."""
        if include_baseline:
            df = self.collector.get_training_dataframe()
            if "confidence" not in df.columns:
                df["confidence"] = 0.85
            return df.reset_index(drop=True)
        return self.collector.get_player_sessions_df()

    def compute_summary(self, include_baseline: bool = False) -> DashboardSummary:
        """Compute summary KPIs and recent history rows via Pandas."""
        df = self.load_dataframe(include_baseline=include_baseline)
        if df.empty:
            return DashboardSummary(
                total_games=0,
                highest_score=0,
                average_score=0.0,
                average_survival_time=0.0,
                average_flaps=0.0,
                latest_skill="Unranked",
                skill_counts={k: 0 for k in config.SKILL_LEVELS},
                recent_rows=[],
            )

        counts_series = df["skill_label"].value_counts()
        skill_counts = {lvl: int(counts_series.get(lvl, 0)) for lvl in config.SKILL_LEVELS}

        recent_df = df.tail(6).iloc[::-1]
        recent_rows: List[Dict[str, object]] = []
        for _, row in recent_df.iterrows():
            mode_key = str(row.get("mode", "classic"))
            mode_title = config.MODE_INFO.get(mode_key, {}).get("title", mode_key.title())
            recent_rows.append(
                {
                    "mode": mode_title,
                    "score": int(row["score"]),
                    "survival_time": round(float(row["survival_time"]), 1),
                    "flaps": int(row["flaps"]),
                    "skill_label": str(row["skill_label"]),
                }
            )

        return DashboardSummary(
            total_games=int(len(df)),
            highest_score=int(df["score"].max()),
            average_score=round(float(df["score"].mean()), 2),
            average_survival_time=round(float(df["survival_time"].mean()), 2),
            average_flaps=round(float(df["flaps"].mean()), 1),
            latest_skill=str(df.iloc[-1]["skill_label"]),
            skill_counts=skill_counts,
            recent_rows=recent_rows,
        )

    def render_chart_surface(
        self,
        width: int = 560,
        height: int = 290,
        include_baseline: bool = False,
    ) -> pygame.Surface:
        """Render Score Progress + Performance Breakdown charts into a Pygame Surface."""
        df = self.load_dataframe(include_baseline=include_baseline)
        key = (width, height, include_baseline, len(df), int(df["score"].sum()) if not df.empty else 0)
        if self._cached_surface is not None and self._cache_key == key:
            return self._cached_surface

        dpi = 100
        fig, (ax1, ax2) = plt.subplots(
            1,
            2,
            figsize=(width / dpi, height / dpi),
            dpi=dpi,
            gridspec_kw={"width_ratios": [1.55, 1.0]},
        )
        fig.patch.set_facecolor("#162138")

        for ax in (ax1, ax2):
            ax.set_facecolor("#0f172a")
            for spine in ax.spines.values():
                spine.set_color("#334155")
            ax.tick_params(colors="#cbd5e1", labelsize=8)

        if df.empty:
            ax1.text(
                0.5,
                0.5,
                "No player runs yet.\nPlay a game to track\nyour score progress!",
                ha="center",
                va="center",
                color="#94a3b8",
                fontsize=10,
                transform=ax1.transAxes,
            )
            ax1.set_title("Score Progress", color="#f8fafc", fontsize=10, fontweight="bold", pad=8)
            ax1.set_xticks([])
            ax1.set_yticks([])

            ax2.bar(config.SKILL_LEVELS, [0, 0, 0], color=["#38bdf8", "#f59e0b", "#10b981"], width=0.55)
            ax2.set_title("Skill Breakdown", color="#f8fafc", fontsize=10, fontweight="bold", pad=8)
            ax2.set_ylim(0, 5)
        else:
            # Show up to last 30 games on score chart for clarity
            recent = df.tail(30).reset_index(drop=True)
            games_x = list(range(1, len(recent) + 1))
            scores_y = recent["score"].astype(float)

            ax1.plot(games_x, scores_y, marker="o", markersize=4, linewidth=2.0, color="#38bdf8", label="Score")
            ax1.fill_between(games_x, scores_y, color="#38bdf8", alpha=0.14)

            if len(recent) >= 3:
                rolling = scores_y.rolling(window=min(5, len(recent)), min_periods=1).mean()
                ax1.plot(games_x, rolling, linestyle="--", linewidth=1.6, color="#10b981", label="Trend")
                ax1.legend(loc="upper left", frameon=False, fontsize=7.5, labelcolor="#e2e8f0")

            ax1.set_title("Score Progress (Recent Runs)", color="#f8fafc", fontsize=9.5, fontweight="bold", pad=8)
            ax1.set_xlabel("Game #", color="#94a3b8", fontsize=8)
            ax1.set_ylabel("Score", color="#94a3b8", fontsize=8)
            ax1.grid(color="#1e293b", linestyle="-", linewidth=0.7)
            ax1.set_ylim(bottom=0)

            # Right chart: AI Skill Distribution
            counts = [int((df["skill_label"] == lvl).sum()) for lvl in config.SKILL_LEVELS]
            short_labels = ["Beg", "Int", "Adv"]
            bars = ax2.bar(short_labels, counts, color=["#38bdf8", "#f59e0b", "#10b981"], width=0.52)
            ax2.set_title("AI Skill Tiers", color="#f8fafc", fontsize=9.5, fontweight="bold", pad=8)
            ax2.set_ylabel("Games", color="#94a3b8", fontsize=8)
            ax2.grid(axis="y", color="#1e293b", linestyle="-", linewidth=0.7)
            ax2.set_ylim(0, max(counts + [3]) * 1.22)
            for bar, cnt in zip(bars, counts):
                ax2.text(
                    bar.get_x() + bar.get_width() / 2.0,
                    bar.get_height() + 0.15,
                    str(cnt),
                    ha="center",
                    va="bottom",
                    color="#f8fafc",
                    fontsize=8,
                    fontweight="bold",
                )

        plt.tight_layout(pad=1.1)
        fig.canvas.draw()
        rgba_bytes = fig.canvas.buffer_rgba()
        chart_surf = pygame.image.frombuffer(rgba_bytes, (width, height), "RGBA").copy()
        plt.close(fig)

        self._cached_surface = chart_surf
        self._cache_key = key
        return chart_surf
