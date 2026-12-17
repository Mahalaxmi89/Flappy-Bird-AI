"""
Collision detection helpers between the bird, pipes, and screen boundaries.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import pygame

import config
from game.bird import Bird
from game.pipes import PipePair


@dataclass(frozen=True)
class CollisionResult:
    """Outcome of a collision check for a frame."""
    collided: bool
    reason: str = "none"  # 'none', 'ground', 'ceiling', 'top_pipe', 'bottom_pipe'


def circle_intersects_rect(cx: float, cy: float, radius: float, rect: pygame.Rect) -> bool:
    """Exact circle-vs-axis-aligned-rectangle intersection test."""
    if rect.width <= 0 or rect.height <= 0:
        return False
    closest_x = max(float(rect.left), min(cx, float(rect.right)))
    closest_y = max(float(rect.top), min(cy, float(rect.bottom)))
    dx = cx - closest_x
    dy = cy - closest_y
    return (dx * dx + dy * dy) < (radius * radius)


def check_collision(bird: Bird, pipes: Iterable[PipePair]) -> CollisionResult:
    """Check whether the bird hit the ceiling, ground, or any pipe rectangle."""
    cx, cy, radius = bird.get_circle_hitbox()

    if cy + radius >= config.PLAYABLE_HEIGHT:
        return CollisionResult(True, "ground")
    if cy - radius <= 0:
        return CollisionResult(True, "ceiling")

    for pipe in pipes:
        # Fast broadphase check
        if cx + radius < pipe.x - config.PIPE_CAP_OVERHANG or cx - radius > pipe.x + pipe.width + config.PIPE_CAP_OVERHANG:
            continue

        top_body, top_cap, bottom_body, bottom_cap = pipe.get_rects()
        if circle_intersects_rect(cx, cy, radius, top_body) or circle_intersects_rect(cx, cy, radius, top_cap):
            return CollisionResult(True, "top_pipe")
        if circle_intersects_rect(cx, cy, radius, bottom_body) or circle_intersects_rect(cx, cy, radius, bottom_cap):
            return CollisionResult(True, "bottom_pipe")

    return CollisionResult(False, "none")
