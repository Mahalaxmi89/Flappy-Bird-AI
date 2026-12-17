"""
Bird character physics, animation, and skin rendering.
"""

from __future__ import annotations

import math
from typing import Dict, List

import pygame

import config


class Bird:
    """Represents the player-controlled bird with smooth physics and skin sprites."""

    def __init__(self, x: float = config.BIRD_X, y: float = config.BIRD_START_Y, skin_key: str = "sky_jay") -> None:
        self.x = float(x)
        self.y = float(y)
        self.vy = 0.0
        self.angle = 0.0
        self.radius = config.BIRD_RADIUS
        self.gravity = config.GRAVITY
        self.flap_strength = config.FLAP_STRENGTH

        self.skin_key = skin_key if skin_key in config.BIRD_SKINS else "sky_jay"
        self.frames: Dict[str, List[pygame.Surface]] = {}
        self.anim_timer = 0.0
        self.frame_index = 1
        self.hover_phase = 0.0
        self.flap_count = 0

        self._load_all_skins()

    def _load_all_skins(self) -> None:
        """Load sprite frames from assets/images/ with procedural fallback."""
        for key, skin_cfg in config.BIRD_SKINS.items():
            skin_frames: List[pygame.Surface] = []
            for idx in range(3):
                path = config.IMAGES_DIR / f"bird_{key}_{idx}.png"
                if path.exists():
                    try:
                        surf = pygame.image.load(str(path))
                        if pygame.display.get_surface() is not None:
                            surf = surf.convert_alpha()
                        skin_frames.append(surf)
                        continue
                    except pygame.error:
                        pass
                skin_frames.append(self._make_fallback_sprite(skin_cfg, idx))
            self.frames[key] = skin_frames

    @staticmethod
    def _make_fallback_sprite(skin_cfg: dict, wing_state: int) -> pygame.Surface:
        """Create a clean procedural bird surface if PNG files are unavailable."""
        w, h = config.BIRD_SPRITE_SIZE
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.ellipse(surf, skin_cfg["body"], (8, 6, 36, 30))
        pygame.draw.ellipse(surf, skin_cfg["belly"], (14, 19, 26, 15))
        pygame.draw.polygon(surf, skin_cfg["accent"], [(40, 17), (52, 21), (40, 26)])
        wing_y = 9 if wing_state == 0 else (15 if wing_state == 1 else 21)
        pygame.draw.ellipse(surf, skin_cfg["wing"], (14, wing_y, 17, 12))
        pygame.draw.circle(surf, (255, 255, 255), (34, 15), 5)
        pygame.draw.circle(surf, (15, 23, 42), (35, 15), 2)
        return surf

    def set_skin(self, skin_key: str) -> None:
        """Switch the active bird skin."""
        if skin_key in self.frames:
            self.skin_key = skin_key

    def reset(self, y: float = config.BIRD_START_Y, gravity: float = config.GRAVITY, flap_strength: float = config.FLAP_STRENGTH) -> None:
        """Reset bird state for a new run."""
        self.x = float(config.BIRD_X)
        self.y = float(y)
        self.vy = 0.0
        self.angle = 0.0
        self.gravity = gravity
        self.flap_strength = flap_strength
        self.anim_timer = 0.0
        self.frame_index = 1
        self.hover_phase = 0.0
        self.flap_count = 0

    def flap(self) -> None:
        """Apply upward impulse and trigger upward tilt + wing animation."""
        self.vy = self.flap_strength
        self.angle = config.ROTATION_UP_ANGLE
        self.flap_count += 1
        self.frame_index = 0
        self.anim_timer = 0.0

    def update_hover(self, dt: float) -> None:
        """Gentle bobbing animation used in menus and the pre-flight ready screen."""
        self.hover_phase += dt * 4.2
        self.y = config.BIRD_START_Y + math.sin(self.hover_phase) * 9.0
        self.angle = math.sin(self.hover_phase) * 4.0
        self._advance_wing_animation(dt, rate=7.5)

    def update(self, dt: float) -> None:
        """Advance physics and rotation for one frame (scaled to 60 FPS)."""
        frame_scale = dt * 60.0
        self.vy = min(self.vy + self.gravity * frame_scale, config.MAX_FALL_SPEED)
        self.y += self.vy * frame_scale

        # Smoothly tilt upward after flapping, nose-dive while falling
        if self.vy < 1.2:
            target_angle = config.ROTATION_UP_ANGLE
            self.angle += (target_angle - self.angle) * min(1.0, 0.25 * frame_scale)
        else:
            self.angle = max(
                config.ROTATION_DOWN_LIMIT,
                self.angle - config.ROTATION_FALL_SPEED * frame_scale,
            )

        flap_rate = 12.0 if self.vy < 0 else 6.0
        self._advance_wing_animation(dt, rate=flap_rate)

    def _advance_wing_animation(self, dt: float, rate: float) -> None:
        """Cycle through up-mid-down-mid wing frames."""
        self.anim_timer += dt * rate
        cycle = [0, 1, 2, 1]
        self.frame_index = cycle[int(self.anim_timer) % len(cycle)]

    def draw(self, surface: pygame.Surface, position: tuple[float, float] | None = None) -> None:
        """Draw the rotated bird sprite centered at its position (or preview position)."""
        px, py = position if position is not None else (self.x, self.y)
        base_frame = self.frames[self.skin_key][self.frame_index]
        rotated = pygame.transform.rotozoom(base_frame, self.angle, 1.0)
        rect = rotated.get_rect(center=(int(px), int(py)))
        surface.blit(rotated, rect)

    def get_circle_hitbox(self) -> tuple[float, float, float]:
        """Return (center_x, center_y, radius) for fair collision checks."""
        return self.x, self.y, float(self.radius)
