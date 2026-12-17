"""
AI Challenge Mode: Scikit-learn classifies player skill and dynamically adapts
pipe gap size and movement speed to keep gameplay challenging yet fair.
"""

from __future__ import annotations

from typing import Optional

import config
from ai.difficulty_model import AdaptiveDifficultyModel
from ai.player_analyzer import PlayerAnalyzer
from game.bird import Bird
from game.pipes import PipeManager
from modes.base_mode import BaseGameMode


class AIChallengeMode(BaseGameMode):
    """AI-powered adaptive difficulty mode."""

    mode_id = "ai_challenge"
    title = config.MODE_INFO["ai_challenge"]["title"]
    show_guide = False

    def __init__(self, analyzer: PlayerAnalyzer) -> None:
        self.analyzer = analyzer
        self.difficulty_model = AdaptiveDifficultyModel()
        self.current_tier = "Beginner"
        self._eval_timer = 0.0
        self._tier_rank = {"Beginner": 0, "Intermediate": 1, "Advanced": 2}

    def on_start(self, bird: Bird, pipe_manager: PipeManager) -> None:
        bird.reset(y=config.BIRD_START_Y, gravity=config.GRAVITY, flap_strength=config.FLAP_STRENGTH)
        prediction = self.analyzer.get_current_player_tier()
        self.current_tier = prediction.level
        self._eval_timer = 0.0

        state = self.difficulty_model.reset(self.current_tier)
        pipe_manager.reset(
            speed=state.pipe_speed,
            gap_size=state.pipe_gap,
            spawn_distance=state.spawn_distance,
        )

    def on_update(
        self,
        dt: float,
        score: int,
        survival_time: float,
        flaps: int,
        avg_gap_offset: float,
        pipe_manager: PipeManager,
    ) -> Optional[str]:
        event: Optional[str] = None
        self._eval_timer += dt

        # Re-classify live performance periodically (every 1.2s once run starts)
        predicted_tier = self.current_tier
        if self._eval_timer >= 1.2 and survival_time >= 2.0:
            self._eval_timer = 0.0
            pred = self.analyzer.classify_performance(score, survival_time, flaps)
            predicted_tier = pred.level
            if self._tier_rank.get(predicted_tier, 0) > self._tier_rank.get(self.current_tier, 0):
                event = "tier_up"
            self.current_tier = predicted_tier

        state = self.difficulty_model.update_from_live_performance(
            dt=dt,
            score=score,
            survival_time=survival_time,
            flaps=flaps,
            avg_gap_offset=avg_gap_offset,
            predicted_tier=self.current_tier,
        )
        pipe_manager.set_difficulty(
            speed=state.pipe_speed,
            gap_size=state.pipe_gap,
            spawn_distance=state.spawn_distance,
        )
        return event

    def get_hud_badge(self, pipe_manager: PipeManager) -> str:
        return f"Tier: {self.current_tier}  |  {pipe_manager.speed:.1f}x  |  Gap {int(pipe_manager.gap_size)}"
