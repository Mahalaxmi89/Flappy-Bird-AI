"""
Adaptive Difficulty Model for AI Challenge Mode.

Translates the player's ML-predicted skill tier and live flight telemetry
into smooth, fair pipe gap sizes and horizontal speeds.
"""

from __future__ import annotations

from dataclasses import dataclass

import config


@dataclass
class DifficultyState:
    """Current adaptive difficulty parameters and human-readable status."""
    skill_tier: str
    pipe_gap: float
    pipe_speed: float
    spawn_distance: float


class AdaptiveDifficultyModel:
    """Smoothly adjusts pipe gap and speed while keeping runs challenging and fair."""

    TIER_TARGETS = {
        "Beginner": {"gap": 186.0, "speed": 2.95, "spawn_dist": 295.0},
        "Intermediate": {"gap": 160.0, "speed": 3.55, "spawn_dist": 275.0},
        "Advanced": {"gap": 136.0, "speed": 4.25, "spawn_dist": 258.0},
    }

    def __init__(self, initial_tier: str = "Beginner") -> None:
        self.initial_tier = initial_tier if initial_tier in self.TIER_TARGETS else "Beginner"
        base = self.TIER_TARGETS[self.initial_tier]
        self.current_gap = base["gap"]
        self.current_speed = base["speed"]
        self.current_spawn_dist = base["spawn_dist"]
        self.target_gap = base["gap"]
        self.target_speed = base["speed"]
        self.target_spawn_dist = base["spawn_dist"]
        self.active_tier = self.initial_tier

    def reset(self, initial_tier: str) -> DifficultyState:
        """Reset adaptive targets to match the player's latest skill tier."""
        self.initial_tier = initial_tier if initial_tier in self.TIER_TARGETS else "Beginner"
        self.active_tier = self.initial_tier
        base = self.TIER_TARGETS[self.initial_tier]
        self.current_gap = base["gap"]
        self.current_speed = base["speed"]
        self.current_spawn_dist = base["spawn_dist"]
        self.target_gap = base["gap"]
        self.target_speed = base["speed"]
        self.target_spawn_dist = base["spawn_dist"]
        return self.get_state()

    def update_from_live_performance(
        self,
        dt: float,
        score: int,
        survival_time: float,
        flaps: int,
        avg_gap_offset: float,
        predicted_tier: str,
    ) -> DifficultyState:
        """
        Compute fair adaptive targets from live ML tier + precision telemetry,
        then ease current gap/speed smoothly so transitions never jolt the player.
        """
        self.active_tier = predicted_tier if predicted_tier in self.TIER_TARGETS else self.active_tier
        base = self.TIER_TARGETS[self.active_tier]

        # Fine-grained micro-adjustment within tier based on precision & momentum
        precision_bonus = max(-10.0, min(10.0, (28.0 - avg_gap_offset) * 0.35)) if score >= 2 else 0.0
        momentum_speed = min(0.85, score * 0.032 + survival_time * 0.008)
        momentum_gap_tighten = min(16.0, score * 0.55)

        raw_gap = base["gap"] - momentum_gap_tighten - max(0.0, precision_bonus * 0.5)
        raw_speed = base["speed"] + momentum_speed

        # If player is struggling (lots of frantic flapping early), gently give breathing room
        flap_rate = flaps / max(1.0, survival_time)
        if flap_rate > 3.2 and score < 5:
            raw_gap += 10.0
            raw_speed -= 0.25

        self.target_gap = max(float(config.MIN_PIPE_GAP), min(float(config.MAX_PIPE_GAP), raw_gap))
        self.target_speed = max(float(config.MIN_PIPE_SPEED), min(float(config.MAX_PIPE_SPEED), raw_speed))
        self.target_spawn_dist = max(245.0, min(310.0, base["spawn_dist"] - momentum_speed * 14.0))

        # Smooth interpolation per frame
        alpha = min(1.0, dt * 1.4)
        self.current_gap += (self.target_gap - self.current_gap) * alpha
        self.current_speed += (self.target_speed - self.current_speed) * alpha
        self.current_spawn_dist += (self.target_spawn_dist - self.current_spawn_dist) * alpha

        return self.get_state()

    def get_state(self) -> DifficultyState:
        return DifficultyState(
            skill_tier=self.active_tier,
            pipe_gap=round(self.current_gap, 1),
            pipe_speed=round(self.current_speed, 2),
            spawn_distance=round(self.current_spawn_dist, 1),
        )
