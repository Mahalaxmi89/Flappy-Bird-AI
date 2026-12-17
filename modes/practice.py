"""
Practice Mode: Wider pipe gaps, gentler physics, slower scrolling, and visual guide.
"""

from __future__ import annotations

import config
from game.bird import Bird
from game.pipes import PipeManager
from modes.base_mode import BaseGameMode


class PracticeMode(BaseGameMode):
    """Beginner-friendly learning mode."""

    mode_id = "practice"
    title = config.MODE_INFO["practice"]["title"]
    show_guide = True

    def on_start(self, bird: Bird, pipe_manager: PipeManager) -> None:
        # Slightly gentler gravity and softer flap for relaxed control
        bird.reset(y=config.BIRD_START_Y, gravity=0.38, flap_strength=-7.5)
        pipe_manager.reset(speed=2.8, gap_size=208.0, spawn_distance=300.0)
