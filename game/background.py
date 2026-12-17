"""
Dynamic parallax background, weather themes (day, cloudy, night, rainy),
and smooth transitions.
"""

from __future__ import annotations

import math
import random
from typing import Dict, List, Tuple

import pygame

import config


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _lerp_color(c1: Tuple[int, int, int], c2: Tuple[int, int, int], t: float) -> Tuple[int, int, int]:
    return (
        int(_lerp(c1[0], c2[0], t)),
        int(_lerp(c1[1], c2[1], t)),
        int(_lerp(c1[2], c2[2], t)),
    )


class BackgroundManager:
    """Renders multi-layer parallax skies, weather particles, and scrolling ground."""

    CYCLE_ORDER = ["day", "cloudy", "night", "rainy"]
    CYCLE_SECONDS = 18.0

    def __init__(self, theme_mode: str = "auto") -> None:
        self.theme_mode = theme_mode if theme_mode in config.VISUAL_THEMES else "auto"
        self.cycle_timer = 0.0
        self.ground_offset = 0.0
        self.hill_offset = 0.0
        self.current_palette = dict(config.THEME_PALETTES["day"])

        rng = random.Random(101)
        self.clouds: List[Dict[str, float]] = [
            {
                "x": rng.uniform(0, config.SCREEN_WIDTH),
                "y": rng.uniform(45, 210),
                "w": rng.uniform(95, 165),
                "h": rng.uniform(34, 52),
                "speed": rng.uniform(14, 30),
            }
            for _ in range(7)
        ]
        self.stars: List[Tuple[int, int, float, float]] = [
            (
                rng.randint(10, config.SCREEN_WIDTH - 10),
                rng.randint(12, config.PLAYABLE_HEIGHT // 2 + 40),
                rng.uniform(1.2, 2.8),
                rng.uniform(0, math.pi * 2),
            )
            for _ in range(48)
        ]
        self.raindrops: List[Dict[str, float]] = [
            {
                "x": rng.uniform(0, config.SCREEN_WIDTH),
                "y": rng.uniform(0, config.PLAYABLE_HEIGHT),
                "len": rng.uniform(12, 22),
                "speed": rng.uniform(420, 620),
            }
            for _ in range(110)
        ]
        self._gradient_cache_key: Tuple[Tuple[int, int, int], Tuple[int, int, int]] | None = None
        self._gradient_surface = pygame.Surface((config.SCREEN_WIDTH, config.PLAYABLE_HEIGHT))

    def set_theme_mode(self, theme_mode: str) -> None:
        """Select 'auto' or a fixed theme ('day', 'cloudy', 'night', 'rainy')."""
        if theme_mode in config.VISUAL_THEMES:
            self.theme_mode = theme_mode

    def reset_cycle(self) -> None:
        self.cycle_timer = 0.0

    def update(self, dt: float, scroll_speed: float = config.PIPE_DEFAULT_SPEED) -> None:
        """Advance parallax elements, weather particles, and palette interpolation."""
        self.cycle_timer += dt
        self._update_palette(dt)

        # Scroll ground & hills in sync with game speed
        px_delta = scroll_speed * (dt * 60.0)
        self.ground_offset = (self.ground_offset + px_delta) % 48
        self.hill_offset = (self.hill_offset + px_delta * 0.22) % config.SCREEN_WIDTH

        for cloud in self.clouds:
            cloud["x"] -= cloud["speed"] * dt
            if cloud["x"] + cloud["w"] < -20:
                cloud["x"] = config.SCREEN_WIDTH + 20

        rain_count = int(self.current_palette["rain_intensity"])
        if rain_count > 0:
            for drop in self.raindrops[:rain_count]:
                drop["x"] -= drop["speed"] * 0.18 * dt
                drop["y"] += drop["speed"] * dt
                if drop["y"] > config.PLAYABLE_HEIGHT:
                    drop["y"] = -20
                    drop["x"] = (drop["x"] + config.SCREEN_WIDTH) % config.SCREEN_WIDTH

    def _update_palette(self, dt: float) -> None:
        """Smoothly blend active sky/pipe/ground colors toward target theme."""
        if self.theme_mode == "auto":
            total = len(self.CYCLE_ORDER)
            progress = (self.cycle_timer / self.CYCLE_SECONDS) % total
            idx_a = int(progress) % total
            idx_b = (idx_a + 1) % total
            frac = progress - int(progress)
            # Stay mostly in each theme and transition smoothly in the final 30%
            blend = max(0.0, (frac - 0.70) / 0.30)
            target = self._blend_palettes(
                config.THEME_PALETTES[self.CYCLE_ORDER[idx_a]],
                config.THEME_PALETTES[self.CYCLE_ORDER[idx_b]],
                blend,
            )
            smooth = min(1.0, dt * 4.0)
        else:
            target = config.THEME_PALETTES[self.theme_mode]
            smooth = min(1.0, dt * 3.5)

        self.current_palette = self._blend_palettes(self.current_palette, target, smooth)

    @staticmethod
    def _blend_palettes(p1: dict, p2: dict, t: float) -> dict:
        out = {}
        for key, val in p1.items():
            if isinstance(val, tuple):
                out[key] = _lerp_color(val, p2[key], t)
            else:
                out[key] = _lerp(float(val), float(p2[key]), t)
        return out

    def get_pipe_colors(self) -> Dict[str, Tuple[int, int, int]]:
        return {
            "pipe_main": self.current_palette["pipe_main"],
            "pipe_highlight": self.current_palette["pipe_highlight"],
            "pipe_shadow": self.current_palette["pipe_shadow"],
        }

    def get_active_theme_label(self) -> str:
        if self.theme_mode != "auto":
            return config.THEME_LABELS[self.theme_mode]
        idx = int((self.cycle_timer / self.CYCLE_SECONDS) % len(self.CYCLE_ORDER))
        return f"Auto ({config.THEME_LABELS[self.CYCLE_ORDER[idx]]})"

    def _draw_sky_gradient(self, surface: pygame.Surface) -> None:
        top = self.current_palette["sky_top"]
        bottom = self.current_palette["sky_bottom"]
        key = (top, bottom)
        if self._gradient_cache_key != key:
            h = config.PLAYABLE_HEIGHT
            for y in range(h):
                t = y / max(1, h - 1)
                col = _lerp_color(top, bottom, t)
                pygame.draw.line(self._gradient_surface, col, (0, y), (config.SCREEN_WIDTH, y))
            self._gradient_cache_key = key
        surface.blit(self._gradient_surface, (0, 0))

    def draw_sky(self, surface: pygame.Surface) -> None:
        """Render sky gradient, stars, moon/sun, clouds, and distant hills."""
        self._draw_sky_gradient(surface)

        # Twinkling stars and moon during night transition
        star_alpha = int(self.current_palette["star_alpha"])
        if star_alpha > 8:
            star_layer = pygame.Surface((config.SCREEN_WIDTH, config.PLAYABLE_HEIGHT), pygame.SRCALPHA)
            for sx, sy, sr, phase in self.stars:
                twinkle = 0.55 + 0.45 * math.sin(self.cycle_timer * 2.5 + phase)
                alpha = int(star_alpha * twinkle)
                pygame.draw.circle(star_layer, (241, 245, 249, alpha), (sx, sy), max(1, int(sr)))
            # Crescent moon
            pygame.draw.circle(star_layer, (254, 249, 195, min(255, star_alpha)), (850, 96), 28)
            pygame.draw.circle(star_layer, self.current_palette["sky_top"] + (255,), (862, 88), 24)
            surface.blit(star_layer, (0, 0))

        # Soft clouds
        cloud_col = self.current_palette["cloud_color"]
        cloud_alpha = int(self.current_palette["cloud_alpha"])
        cloud_surf = pygame.Surface((config.SCREEN_WIDTH, 260), pygame.SRCALPHA)
        for c in self.clouds:
            cx, cy, cw, ch = int(c["x"]), int(c["y"]), int(c["w"]), int(c["h"])
            col_a = cloud_col + (cloud_alpha,)
            pygame.draw.ellipse(cloud_surf, col_a, (cx, cy, cw, ch))
            pygame.draw.ellipse(cloud_surf, col_a, (cx + cw // 5, cy - ch // 3, cw // 2, ch))
            pygame.draw.ellipse(cloud_surf, col_a, (cx + cw // 2, cy - ch // 5, cw // 2, ch))
        surface.blit(cloud_surf, (0, 0))

        # Parallax rolling hills
        self._draw_hill_layer(surface, self.current_palette["horizon_hill_far"], base_y=config.PLAYABLE_HEIGHT - 46, amp=28, freq=0.009, offset=self.hill_offset * 0.5)
        self._draw_hill_layer(surface, self.current_palette["horizon_hill_near"], base_y=config.PLAYABLE_HEIGHT - 22, amp=22, freq=0.014, offset=self.hill_offset)

    @staticmethod
    def _draw_hill_layer(surface: pygame.Surface, color: Tuple[int, int, int], base_y: int, amp: float, freq: float, offset: float) -> None:
        pts: List[Tuple[int, int]] = [(0, config.PLAYABLE_HEIGHT)]
        for x in range(0, config.SCREEN_WIDTH + 25, 25):
            y = base_y - abs(math.sin((x + offset) * freq)) * amp
            pts.append((x, int(y)))
        pts.append((config.SCREEN_WIDTH, config.PLAYABLE_HEIGHT))
        pygame.draw.polygon(surface, color, pts)

    def draw_weather_and_ground(self, surface: pygame.Surface) -> None:
        """Render foreground rain streaks and scrolling ground strip."""
        rain_count = int(self.current_palette["rain_intensity"])
        if rain_count > 0:
            rain_layer = pygame.Surface((config.SCREEN_WIDTH, config.PLAYABLE_HEIGHT), pygame.SRCALPHA)
            for drop in self.raindrops[:rain_count]:
                x1, y1 = int(drop["x"]), int(drop["y"])
                x2, y2 = int(x1 - drop["len"] * 0.18), int(y1 + drop["len"])
                pygame.draw.line(rain_layer, (186, 230, 253, 130), (x1, y1), (x2, y2), 1)
            surface.blit(rain_layer, (0, 0))

        # Ground strip
        y0 = config.PLAYABLE_HEIGHT
        pygame.draw.rect(surface, self.current_palette["ground_body"], (0, y0, config.SCREEN_WIDTH, config.GROUND_HEIGHT))
        pygame.draw.rect(surface, self.current_palette["ground_top"], (0, y0, config.SCREEN_WIDTH, 16))
        pygame.draw.line(surface, (15, 23, 42), (0, y0), (config.SCREEN_WIDTH, y0), 3)

        # Diagonal moving stripes on top edge of soil
        stripe_col = self.current_palette["ground_stripe"]
        start_x = -int(self.ground_offset)
        for sx in range(start_x, config.SCREEN_WIDTH + 48, 48):
            pts = [(sx, y0 + 18), (sx + 22, y0 + 18), (sx + 10, y0 + 34), (sx - 12, y0 + 34)]
            pygame.draw.polygon(surface, stripe_col, pts)
