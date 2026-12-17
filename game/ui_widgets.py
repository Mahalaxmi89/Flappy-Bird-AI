"""
Reusable Pygame UI widgets, font loader, card/pill renderers, and text wrapping.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

import pygame

import config


class FontManager:
    """Loads bundled TTF fonts with graceful system-font fallback."""

    def __init__(self) -> None:
        self._cache: dict[tuple[int, bool], pygame.font.Font] = {}
        self.regular_path = config.FONTS_DIR / "DejaVuSans.ttf"
        self.bold_path = config.FONTS_DIR / "DejaVuSans-Bold.ttf"

    def get(self, size: int, bold: bool = False) -> pygame.font.Font:
        key = (size, bold)
        if key in self._cache:
            return self._cache[key]

        path = self.bold_path if bold else self.regular_path
        font: Optional[pygame.font.Font] = None
        if path.exists():
            try:
                font = pygame.font.Font(str(path), size)
            except pygame.error:
                font = None
        if font is None:
            font = pygame.font.SysFont("segoeui,arial,sans-serif", size, bold=bold)

        self._cache[key] = font
        return font


class Button:
    """Modern rounded button with hover transition and click detection."""

    def __init__(
        self,
        rect: Tuple[int, int, int, int],
        text: str,
        bg_color: Tuple[int, int, int] = config.UI_PRIMARY,
        hover_color: Tuple[int, int, int] = config.UI_PRIMARY_HOVER,
        text_color: Tuple[int, int, int] = config.UI_TEXT_DARK,
        border_color: Optional[Tuple[int, int, int]] = None,
        font_size: int = 18,
        bold: bool = True,
        radius: int = 12,
    ) -> None:
        self.rect = pygame.Rect(rect)
        self.text = text
        self.bg_color = bg_color
        self.hover_color = hover_color
        self.text_color = text_color
        self.border_color = border_color
        self.font_size = font_size
        self.bold = bold
        self.radius = radius
        self.hovered = False

    def update(self, mouse_pos: Tuple[int, int]) -> None:
        self.hovered = self.rect.collidepoint(mouse_pos)

    def is_clicked(self, event: pygame.event.Event) -> bool:
        return (
            event.type == pygame.MOUSEBUTTONDOWN
            and event.button == 1
            and self.rect.collidepoint(event.pos)
        )

    def draw(self, surface: pygame.Surface, fonts: FontManager) -> None:
        fill = self.hover_color if self.hovered else self.bg_color
        draw_rect = self.rect.move(0, -1) if self.hovered else self.rect
        pygame.draw.rect(surface, fill, draw_rect, border_radius=self.radius)
        if self.border_color is not None:
            pygame.draw.rect(surface, self.border_color, draw_rect, 2, border_radius=self.radius)
        elif self.hovered:
            pygame.draw.rect(surface, (255, 255, 255), draw_rect, 2, border_radius=self.radius)

        font = fonts.get(self.font_size, bold=self.bold)
        label = font.render(self.text, True, self.text_color)
        surface.blit(label, label.get_rect(center=draw_rect.center))


def draw_glass_card(
    surface: pygame.Surface,
    rect: Tuple[int, int, int, int] | pygame.Rect,
    fill_rgba: Tuple[int, int, int, int] = config.UI_CARD_BG,
    border_color: Tuple[int, int, int] = config.UI_CARD_BORDER,
    radius: int = 18,
    border_width: int = 2,
) -> pygame.Rect:
    """Draw a semi-transparent rounded panel card."""
    r = pygame.Rect(rect)
    panel = pygame.Surface((r.width, r.height), pygame.SRCALPHA)
    pygame.draw.rect(panel, fill_rgba, (0, 0, r.width, r.height), border_radius=radius)
    surface.blit(panel, r.topleft)
    pygame.draw.rect(surface, border_color, r, border_width, border_radius=radius)
    return r


def draw_pill(
    surface: pygame.Surface,
    text: str,
    center: Tuple[int, int],
    fonts: FontManager,
    bg_color: Tuple[int, int, int],
    text_color: Tuple[int, int, int] = config.UI_TEXT_DARK,
    font_size: int = 13,
    pad_x: int = 14,
    pad_y: int = 6,
) -> pygame.Rect:
    """Draw a centered pill badge."""
    font = fonts.get(font_size, bold=True)
    txt_surf = font.render(text, True, text_color)
    rect = pygame.Rect(0, 0, txt_surf.get_width() + pad_x * 2, txt_surf.get_height() + pad_y * 2)
    rect.center = center
    pygame.draw.rect(surface, bg_color, rect, border_radius=rect.height // 2)
    surface.blit(txt_surf, txt_surf.get_rect(center=rect.center))
    return rect


def wrap_text(text: str, font: pygame.font.Font, max_width: int) -> List[str]:
    """Split text cleanly into lines that fit within max_width pixels."""
    words = text.split()
    if not words:
        return []
    lines: List[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        if font.size(candidate)[0] <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines
