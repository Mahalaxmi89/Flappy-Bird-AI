"""
Survival Mode: Difficulty ramps up steadily as the player survives longer.
"""

from __future__ import annotations

from typing import Optional

import config
from game.bird import Bird
from game.pipes import PipeManager
from modes.base_mode import BaseGameMode


class SurvivalMode(BaseGameMode):
    """Progressive speed escalation and tightening pipe gaps."""

    mode_id = "survival"
    title = config.MODE_INFO["survival"]["title"]
    show_guide = False

    def on_start(self, bird: Bird, pipe_manager: PipeManager) -> None:
        bird.reset(y=config.BIRD_START_Y, gravity=config.GRAVITY, flap_strength=config.FLAP_STRENGTH)
        pipe_manager.reset(speed=3.2, gap_size=174.0, spawn_distance=285.0)

    def on_update(
        self,
        dt: float,
        score: int,
        survival_time: float,
        flaps: int,
        avg_gap_offset: float,
        pipe_manager: PipeManager,
    ) -> Optional[str]:
        # Gradual ramp based on both elapsed time and score, safely clamped
        target_speed = min(config.MAX_PIPE_SPEED, 3.2 + survival_time * 0.042 + score * 0.045)
        target_gap = max(config.MIN_PIPE_GAP + 4, 174.0 - survival_time * 0.75 - score * 0.85)
        target_dist = max(240.0, 285.0 - survival_time * 0.6)
        pipe_manager.set_difficulty(speed=target_speed, gap_size=target_gap, spawn_distance=target_dist)
        return None
