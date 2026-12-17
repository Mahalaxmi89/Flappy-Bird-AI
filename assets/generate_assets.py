"""
Original asset generator for FLAPPY BIRD AI – Smart Flight.

Generates:
- Original multi-frame bird sprite PNGs for every skin in assets/images/
- Original app icon PNG in assets/images/app_icon.png
- Synthesized WAV sound effects and looping background music in assets/sounds/
- Bundled open-source TTF fonts (DejaVuSans) copied into assets/fonts/

All visuals and audio are 100% original and royalty-free.
"""

from __future__ import annotations

import math
import shutil
import wave
from pathlib import Path

import matplotlib
import numpy as np
from PIL import Image, ImageDraw

import config


def _generate_bird_frame(skin_key: str, skin: dict, wing_state: int) -> Image.Image:
    """Render an original stylized bird sprite frame at 2x resolution then downsample."""
    scale = 2
    w, h = config.BIRD_SPRITE_SIZE[0] * scale, config.BIRD_SPRITE_SIZE[1] * scale
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    body = skin["body"]
    belly = skin["belly"]
    wing = skin["wing"]
    accent = skin["accent"]
    visor = skin.get("visor")
    outline = (15, 23, 42, 255)

    # Tail feathers
    tail_pts = [(16, 38), (2, 28), (8, 44), (2, 54), (18, 48)]
    draw.polygon(tail_pts, fill=wing + (255,), outline=outline)

    # Main rounded body
    draw.ellipse((16, 12, 88, 72), fill=body + (255,), outline=outline, width=4)

    # Belly highlight
    draw.ellipse((28, 38, 82, 68), fill=belly + (235,))

    # Beak (upper and lower)
    draw.polygon([(80, 34), (104, 42), (80, 48)], fill=accent + (255,), outline=outline)
    draw.polygon([(80, 46), (98, 50), (80, 54)], fill=(234, 88, 12, 255), outline=outline)

    # Eye or cyber visor
    if visor is not None:
        # Sleek AI visor for Cyber Owl
        draw.rounded_rectangle((56, 20, 86, 40), radius=6, fill=(15, 23, 42, 255), outline=visor + (255,), width=3)
        draw.ellipse((68, 25, 80, 35), fill=visor + (255,))
    else:
        draw.ellipse((58, 18, 80, 40), fill=(255, 255, 255, 255), outline=outline, width=3)
        draw.ellipse((67, 24, 77, 34), fill=(15, 23, 42, 255))
        draw.ellipse((71, 25, 75, 29), fill=(255, 255, 255, 255))

    # Wing position by flap animation state (0=up, 1=mid, 2=down)
    if wing_state == 0:
        wing_box = (28, 16, 62, 42)
    elif wing_state == 1:
        wing_box = (26, 28, 62, 52)
    else:
        wing_box = (28, 38, 62, 64)
    draw.ellipse(wing_box, fill=wing + (255,), outline=outline, width=3)

    return img.resize(config.BIRD_SPRITE_SIZE, Image.Resampling.LANCZOS)


def generate_images() -> None:
    """Generate all bird skin sprite PNGs and the window icon."""
    config.IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    for skin_key, skin in config.BIRD_SKINS.items():
        for frame_idx in range(3):
            sprite = _generate_bird_frame(skin_key, skin, frame_idx)
            sprite.save(config.IMAGES_DIR / f"bird_{skin_key}_{frame_idx}.png")

    # App icon (64x64)
    icon_base = _generate_bird_frame("cyber_owl", config.BIRD_SKINS["cyber_owl"], 1)
    icon_canvas = Image.new("RGBA", (64, 64), (15, 23, 42, 255))
    draw = ImageDraw.Draw(icon_canvas)
    draw.rounded_rectangle((2, 2, 61, 61), radius=14, fill=(24, 38, 68, 255), outline=(56, 189, 248, 255), width=3)
    icon_canvas.paste(icon_base, (5, 11), icon_base)
    icon_canvas.save(config.IMAGES_DIR / "app_icon.png")


def _write_wav(path: Path, samples: np.ndarray, sample_rate: int = 22050) -> None:
    """Normalize float samples [-1, 1] and write a 16-bit mono WAV file."""
    clipped = np.clip(samples, -1.0, 1.0)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())


def generate_sounds() -> None:
    """Synthesize clean original sound effects and an ambient background loop."""
    config.SOUNDS_DIR.mkdir(parents=True, exist_ok=True)
    sr = 22050

    # 1. Flap sound: soft upward pitch sweep with quick decay
    t = np.linspace(0, 0.11, int(sr * 0.11), endpoint=False)
    freq = 280 + 340 * (t / 0.11)
    env = np.exp(-t * 24) * np.sin(np.pi * t / 0.11)
    flap = 0.45 * np.sin(2 * np.pi * np.cumsum(freq) / sr) * env
    _write_wav(config.SOUNDS_DIR / "flap.wav", flap, sr)

    # 2. Score chime: pleasant two-note major fifth ding
    t1 = np.linspace(0, 0.09, int(sr * 0.09), endpoint=False)
    t2 = np.linspace(0, 0.16, int(sr * 0.16), endpoint=False)
    note1 = np.sin(2 * np.pi * 659.25 * t1) * np.exp(-t1 * 18)
    note2 = np.sin(2 * np.pi * 987.77 * t2) * np.exp(-t2 * 14)
    score_sfx = 0.4 * np.concatenate([note1, note2])
    _write_wav(config.SOUNDS_DIR / "score.wav", score_sfx, sr)

    # 3. Collision thud: filtered downward bass + soft noise burst
    t = np.linspace(0, 0.24, int(sr * 0.24), endpoint=False)
    rng = np.random.default_rng(42)
    thud_freq = 160 * np.exp(-t * 10) + 45
    thud = 0.55 * np.sin(2 * np.pi * np.cumsum(thud_freq) / sr) * np.exp(-t * 12)
    noise = 0.22 * rng.standard_normal(len(t)) * np.exp(-t * 22)
    _write_wav(config.SOUNDS_DIR / "collision.wav", thud + noise, sr)

    # 4. UI click: subtle crisp pop
    t = np.linspace(0, 0.045, int(sr * 0.045), endpoint=False)
    click = 0.35 * np.sin(2 * np.pi * 880 * t) * np.exp(-t * 60)
    _write_wav(config.SOUNDS_DIR / "click.wav", click, sr)

    # 5. Level-up / AI tier shift chime
    notes = [523.25, 659.25, 783.99, 1046.50]
    parts = []
    for f in notes:
        tn = np.linspace(0, 0.085, int(sr * 0.085), endpoint=False)
        parts.append(0.32 * np.sin(2 * np.pi * f * tn) * np.exp(-tn * 12))
    _write_wav(config.SOUNDS_DIR / "level_up.wav", np.concatenate(parts), sr)

    # 6. Gentle looping ambient synth melody (8 seconds seamless loop)
    bar_freqs = [
        261.63, 329.63, 392.00, 523.25,
        293.66, 349.23, 440.00, 587.33,
        246.94, 329.63, 392.00, 493.88,
        261.63, 329.63, 392.00, 523.25,
    ]
    note_dur = 0.5
    music_parts = []
    for idx, f in enumerate(bar_freqs):
        tn = np.linspace(0, note_dur, int(sr * note_dur), endpoint=False)
        # Soft triangle-like pad + subtle octave shimmer
        env = np.sin(np.pi * tn / note_dur) ** 0.7
        pad = 0.14 * np.sin(2 * np.pi * f * tn) + 0.06 * np.sin(2 * np.pi * (f * 0.5) * tn)
        # Seamless fade at note boundary
        music_parts.append(pad * env)
    bg_music = np.concatenate(music_parts)
    _write_wav(config.SOUNDS_DIR / "bg_music.wav", bg_music, sr)


def copy_fonts() -> None:
    """Copy open-source DejaVu Sans TTF fonts from matplotlib into assets/fonts/."""
    config.FONTS_DIR.mkdir(parents=True, exist_ok=True)
    mpl_fonts = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
    for fname in ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf"):
        src = mpl_fonts / fname
        dst = config.FONTS_DIR / fname
        if src.exists() and not dst.exists():
            shutil.copy2(src, dst)


def ensure_assets() -> None:
    """Ensure all generated image, sound, and font assets exist on disk."""
    sample_sprite = config.IMAGES_DIR / "bird_sky_jay_0.png"
    sample_sound = config.SOUNDS_DIR / "bg_music.wav"
    if not sample_sprite.exists():
        generate_images()
    if not sample_sound.exists():
        generate_sounds()
    copy_fonts()


if __name__ == "__main__":
    generate_images()
    generate_sounds()
    copy_fonts()
    print("Original assets generated successfully.")
