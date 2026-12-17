"""
Base class for playable game modes.
"""

from __future__ import annotations

from typing import Optional

import config
from game.bird import Bird
from game.pipes import PipeManager


class BaseGameMode:
    """Common interface for Classic, AI Challenge, Survival, and Practice modes."""

    mode_id: str = "classic"
    title: str = "Classic Mode"
    show_guide: bool = False

    def on_start(self, bird: Bird, pipe_manager: PipeManager) -> None:
        """Configure initial bird physics and pipe parameters for a new run."""
        bird.reset(y=config.BIRD_START_Y, gravity=config.GRAVITY, flap_strength=config.FLAP_STRENGTH)
        pipe_manager.reset(
            speed=config.PIPE_DEFAULT_SPEED,
            gap_size=config.PIPE_DEFAULT_GAP,
            spawn_distance=config.PIPE_SPAWN_DISTANCE,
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
        """Update mode-specific difficulty; optionally return an event tag like 'tier_up'."""
        return None

    def get_hud_badge(self, pipe_manager: PipeManager) -> str:
        """Return a concise status string for the in-game HUD."""
        return f"Speed {pipe_manager.speed:.1f}  |  Gap {int(pipe_manager.gap_size)}"
