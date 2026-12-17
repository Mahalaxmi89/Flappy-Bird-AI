"""
Sound effects and background music manager with graceful fallback and mute toggles.
"""

from __future__ import annotations

from typing import Dict

import pygame

import config


class SoundManager:
    """Handles SFX playback, looping background music, and mute state."""

    def __init__(self, music_muted: bool = False, sfx_muted: bool = False) -> None:
        self.audio_available = False
        self.music_muted = music_muted
        self.sfx_muted = sfx_muted
        self.sounds: Dict[str, pygame.mixer.Sound] = {}
        self._music_loaded = False

        self._init_mixer()

    def _init_mixer(self) -> None:
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            self.audio_available = True
        except pygame.error:
            self.audio_available = False
            return

        sfx_files = {
            "flap": "flap.wav",
            "score": "score.wav",
            "collision": "collision.wav",
            "click": "click.wav",
            "level_up": "level_up.wav",
        }
        for name, filename in sfx_files.items():
            path = config.SOUNDS_DIR / filename
            if path.exists():
                try:
                    snd = pygame.mixer.Sound(str(path))
                    snd.set_volume(0.55 if name != "flap" else 0.4)
                    self.sounds[name] = snd
                except pygame.error:
                    pass

        music_path = config.SOUNDS_DIR / "bg_music.wav"
        if music_path.exists():
            try:
                pygame.mixer.music.load(str(music_path))
                pygame.mixer.music.set_volume(0.24)
                self._music_loaded = True
                if not self.music_muted:
                    pygame.mixer.music.play(-1)
            except pygame.error:
                self._music_loaded = False

    def play_sfx(self, name: str) -> None:
        """Play a named sound effect if SFX are enabled."""
        if not self.audio_available or self.sfx_muted:
            return
        snd = self.sounds.get(name)
        if snd is not None:
            snd.play()

    def set_music_muted(self, muted: bool) -> None:
        self.music_muted = muted
        if not self.audio_available or not self._music_loaded:
            return
        try:
            if muted:
                pygame.mixer.music.pause()
            else:
                if not pygame.mixer.music.get_busy():
                    pygame.mixer.music.play(-1)
                else:
                    pygame.mixer.music.unpause()
        except pygame.error:
            pass

    def set_sfx_muted(self, muted: bool) -> None:
        self.sfx_muted = muted

    def toggle_music(self) -> bool:
        self.set_music_muted(not self.music_muted)
        return self.music_muted

    def toggle_sfx(self) -> bool:
        self.set_sfx_muted(not self.sfx_muted)
        return self.sfx_muted

    def toggle_all(self) -> bool:
        """Toggle master mute (used by quick HUD mute button / 'M' key)."""
        new_mute = not (self.music_muted and self.sfx_muted)
        self.set_music_muted(new_mute)
        self.set_sfx_muted(new_mute)
        return new_mute

    @property
    def is_any_muted(self) -> bool:
        return self.music_muted and self.sfx_muted
