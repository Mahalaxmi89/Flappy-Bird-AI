"""
Pipe obstacle generation, movement, scoring, and stylized rendering.
"""

from __future__ import annotations

import random
from typing import Dict, List, Optional, Tuple

import pygame

import config


class PipePair:
    """A single vertical pair of top and bottom pipes with a passable gap."""

    def __init__(self, x: float, gap_y: float, gap_size: float) -> None:
        self.x = float(x)
        self.gap_y = float(gap_y)
        self.gap_size = float(gap_size)
        self.width = config.PIPE_WIDTH
        self.passed = False

    @property
    def top_height(self) -> float:
        return max(config.PIPE_MIN_TOP, self.gap_y - self.gap_size / 2.0)

    @property
    def bottom_y(self) -> float:
        return min(config.PLAYABLE_HEIGHT - config.PIPE_MIN_BOTTOM, self.gap_y + self.gap_size / 2.0)

    def get_rects(self) -> Tuple[pygame.Rect, pygame.Rect, pygame.Rect, pygame.Rect]:
        """Return (top_body, top_cap, bottom_body, bottom_cap) rectangles."""
        x_int = int(self.x)
        top_h = int(self.top_height)
        cap_h = config.PIPE_CAP_HEIGHT
        overhang = config.PIPE_CAP_OVERHANG

        top_body = pygame.Rect(x_int, 0, self.width, max(0, top_h - cap_h))
        top_cap = pygame.Rect(x_int - overhang, top_h - cap_h, self.width + overhang * 2, cap_h)

        bot_y = int(self.bottom_y)
        bot_h = max(0, config.PLAYABLE_HEIGHT - bot_y)
        bottom_cap = pygame.Rect(x_int - overhang, bot_y, self.width + overhang * 2, cap_h)
        bottom_body = pygame.Rect(x_int, bot_y + cap_h, self.width, max(0, bot_h - cap_h))
        return top_body, top_cap, bottom_body, bottom_cap

    def update(self, speed: float, dt: float) -> None:
        """Scroll pipe leftward based on speed (pixels per 60 FPS frame)."""
        self.x -= speed * (dt * 60.0)

    def is_offscreen(self) -> bool:
        return self.x + self.width + config.PIPE_CAP_OVERHANG < -10

    def draw(self, surface: pygame.Surface, colors: Dict[str, Tuple[int, int, int]], show_guide: bool = False) -> None:
        """Draw shaded original pipes with caps and optional practice guide."""
        main_col = colors["pipe_main"]
        hi_col = colors["pipe_highlight"]
        sh_col = colors["pipe_shadow"]
        outline = (15, 23, 42)

        top_body, top_cap, bottom_body, bottom_cap = self.get_rects()

        for rect in (top_body, bottom_body):
            if rect.height <= 0:
                continue
            pygame.draw.rect(surface, main_col, rect)
            # Vertical highlight & shadow stripes for 3D depth
            hi_rect = pygame.Rect(rect.x + 8, rect.y, 10, rect.height)
            sh_rect = pygame.Rect(rect.right - 14, rect.y, 14, rect.height)
            pygame.draw.rect(surface, hi_col, hi_rect)
            pygame.draw.rect(surface, sh_col, sh_rect)
            pygame.draw.rect(surface, outline, rect, 2)

        for cap in (top_cap, bottom_cap):
            pygame.draw.rect(surface, main_col, cap, border_radius=5)
            hi_cap = pygame.Rect(cap.x + 8, cap.y + 3, 12, max(1, cap.height - 6))
            sh_cap = pygame.Rect(cap.right - 16, cap.y + 3, 12, max(1, cap.height - 6))
            pygame.draw.rect(surface, hi_col, hi_cap, border_radius=3)
            pygame.draw.rect(surface, sh_col, sh_cap, border_radius=3)
            pygame.draw.rect(surface, outline, cap, 2, border_radius=5)

        if show_guide:
            center_y = int(self.gap_y)
            for dx in range(int(self.x) + 6, int(self.x + self.width) - 4, 12):
                pygame.draw.line(surface, (16, 185, 129), (dx, center_y), (dx + 6, center_y), 2)


class PipeManager:
    """Manages spawning, scrolling, gap transitions, and scoring for pipes."""

    def __init__(self, rng_seed: Optional[int] = None) -> None:
        self.pipes: List[PipePair] = []
        self.speed = float(config.PIPE_DEFAULT_SPEED)
        self.gap_size = float(config.PIPE_DEFAULT_GAP)
        self.spawn_distance = float(config.PIPE_SPAWN_DISTANCE)
        self._last_gap_y: Optional[float] = None
        self._rng = random.Random(rng_seed)

    def reset(self, speed: float, gap_size: float, spawn_distance: float = config.PIPE_SPAWN_DISTANCE) -> None:
        """Clear existing pipes and apply initial mode parameters."""
        self.pipes.clear()
        self.speed = float(speed)
        self.gap_size = float(gap_size)
        self.spawn_distance = float(spawn_distance)
        self._last_gap_y = config.PLAYABLE_HEIGHT / 2.0

    def set_difficulty(self, speed: float, gap_size: float, spawn_distance: Optional[float] = None) -> None:
        """Update pipe difficulty parameters smoothly."""
        self.speed = float(max(config.MIN_PIPE_SPEED, min(config.MAX_PIPE_SPEED, speed)))
        self.gap_size = float(max(config.MIN_PIPE_GAP, min(config.MAX_PIPE_GAP, gap_size)))
        if spawn_distance is not None:
            self.spawn_distance = float(spawn_distance)

    def _choose_next_gap_y(self) -> float:
        """Choose a fair vertical gap center constrained relative to the previous pipe."""
        min_center = config.PIPE_MIN_TOP + self.gap_size / 2.0
        max_center = config.PLAYABLE_HEIGHT - config.PIPE_MIN_BOTTOM - self.gap_size / 2.0
        if min_center >= max_center:
            return config.PLAYABLE_HEIGHT / 2.0

        if self._last_gap_y is None:
            chosen = self._rng.uniform(min_center, max_center)
        else:
            # Limit vertical jump between consecutive pipes so runs stay fair
            max_delta = 155.0
            lo = max(min_center, self._last_gap_y - max_delta)
            hi = min(max_center, self._last_gap_y + max_delta)
            chosen = self._rng.uniform(lo, hi)

        self._last_gap_y = chosen
        return chosen

    def spawn_pipe(self, x: float) -> PipePair:
        """Spawn a new PipePair at horizontal coordinate x."""
        gap_y = self._choose_next_gap_y()
        pipe = PipePair(x=x, gap_y=gap_y, gap_size=self.gap_size)
        self.pipes.append(pipe)
        return pipe

    def update(self, dt: float, bird_x: float) -> int:
        """Move pipes, spawn new ones, remove offscreen ones, and return newly scored points."""
        if not self.pipes:
            self.spawn_pipe(config.SCREEN_WIDTH + 60)

        points_earned = 0
        for pipe in self.pipes:
            pipe.update(self.speed, dt)
            if not pipe.passed and (pipe.x + pipe.width / 2.0) < bird_x:
                pipe.passed = True
                points_earned += 1

        # Spawn next pipe once rightmost pipe has moved far enough inward
        rightmost_x = max(p.x for p in self.pipes)
        if rightmost_x <= config.SCREEN_WIDTH - self.spawn_distance:
            self.spawn_pipe(rightmost_x + self.spawn_distance + config.PIPE_WIDTH)

        self.pipes = [p for p in self.pipes if not p.is_offscreen()]
        return points_earned

    def get_next_pipe(self, bird_x: float) -> Optional[PipePair]:
        """Return the closest pipe ahead of or currently aligned with the bird."""
        upcoming = [p for p in self.pipes if p.x + p.width >= bird_x - 16]
        if not upcoming:
            return None
        return min(upcoming, key=lambda p: p.x)

    def draw(self, surface: pygame.Surface, colors: Dict[str, Tuple[int, int, int]], show_guide: bool = False) -> None:
        for pipe in self.pipes:
            pipe.draw(surface, colors, show_guide=show_guide)
