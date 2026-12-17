"""
Classic Mode: Traditional arcade Flappy gameplay with fixed difficulty.
"""

from __future__ import annotations

import config
from game.bird import Bird
from game.pipes import PipeManager
from modes.base_mode import BaseGameMode


class ClassicMode(BaseGameMode):
    """Fixed pipe speed and standard gap size."""

    mode_id = "classic"
    title = config.MODE_INFO["classic"]["title"]
    show_guide = False

    def on_start(self, bird: Bird, pipe_manager: PipeManager) -> None:
        bird.reset(y=config.BIRD_START_Y, gravity=config.GRAVITY, flap_strength=config.FLAP_STRENGTH)
        pipe_manager.reset(speed=3.5, gap_size=162.0, spawn_distance=275.0)
