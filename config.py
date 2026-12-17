"""
Central configuration constants for FLAPPY BIRD AI – Smart Flight.

All window dimensions, physics constants, color palettes, AI bounds,
and file paths live here so every module stays clean and easy to tune.
"""

from pathlib import Path

# ---------------------------------------------------------------------------
# Project Paths
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
IMAGES_DIR = ASSETS_DIR / "images"
SOUNDS_DIR = ASSETS_DIR / "sounds"
FONTS_DIR = ASSETS_DIR / "fonts"

DATA_DIR = BASE_DIR / "data"
GAMEPLAY_CSV = DATA_DIR / "gameplay.csv"
PLAYER_DB = DATA_DIR / "player_history.db"
SETTINGS_JSON = DATA_DIR / "settings.json"
MODEL_PATH = DATA_DIR / "skill_model.joblib"

# ---------------------------------------------------------------------------
# Display & Window Settings
# ---------------------------------------------------------------------------
APP_TITLE = "FLAPPY BIRD AI – Smart Flight"
SCREEN_WIDTH = 1000
SCREEN_HEIGHT = 640
GROUND_HEIGHT = 86
PLAYABLE_HEIGHT = SCREEN_HEIGHT - GROUND_HEIGHT
FPS = 60

# ---------------------------------------------------------------------------
# Bird Physics & Dimensions
# ---------------------------------------------------------------------------
BIRD_X = 220
BIRD_START_Y = PLAYABLE_HEIGHT // 2
BIRD_RADIUS = 17
BIRD_SPRITE_SIZE = (54, 42)
GRAVITY = 0.44
FLAP_STRENGTH = -8.2
MAX_FALL_SPEED = 10.5
ROTATION_UP_ANGLE = 25.0
ROTATION_DOWN_LIMIT = -70.0
ROTATION_FALL_SPEED = 3.2

# ---------------------------------------------------------------------------
# Pipe Defaults & Safety Bounds
# ---------------------------------------------------------------------------
PIPE_WIDTH = 72
PIPE_CAP_HEIGHT = 26
PIPE_CAP_OVERHANG = 6
PIPE_DEFAULT_SPEED = 3.5
PIPE_DEFAULT_GAP = 165
PIPE_SPAWN_DISTANCE = 275  # horizontal distance between consecutive pipes
PIPE_MIN_TOP = 64
PIPE_MIN_BOTTOM = 64

# Fair adaptive bounds so AI / Survival never create impossible pipes
MIN_PIPE_GAP = 115
MAX_PIPE_GAP = 225
MIN_PIPE_SPEED = 2.4
MAX_PIPE_SPEED = 6.2

# ---------------------------------------------------------------------------
# Bird Skins & Visual Themes
# ---------------------------------------------------------------------------
BIRD_SKINS = {
    "sky_jay": {
        "name": "Sky Jay",
        "body": (56, 189, 248),
        "belly": (224, 242, 254),
        "wing": (14, 116, 144),
        "accent": (250, 204, 21),
        "visor": None,
    },
    "solar_finch": {
        "name": "Solar Finch",
        "body": (251, 191, 36),
        "belly": (254, 243, 199),
        "wing": (217, 119, 6),
        "accent": (249, 115, 22),
        "visor": None,
    },
    "cyber_owl": {
        "name": "Cyber Owl",
        "body": (139, 92, 246),
        "belly": (221, 214, 254),
        "wing": (76, 29, 149),
        "accent": (34, 211, 238),
        "visor": (34, 211, 238),
    },
    "crimson_hawk": {
        "name": "Crimson Hawk",
        "body": (239, 68, 68),
        "belly": (254, 226, 226),
        "wing": (153, 27, 27),
        "accent": (251, 146, 60),
        "visor": None,
    },
}

VISUAL_THEMES = ["auto", "day", "cloudy", "night", "rainy"]
THEME_LABELS = {
    "auto": "Auto Cycle",
    "day": "Sunny Day",
    "cloudy": "Cloudy Dusk",
    "night": "Starry Night",
    "rainy": "Rainy Storm",
}

# Theme sky/ground palettes for smooth interpolation
THEME_PALETTES = {
    "day": {
        "sky_top": (56, 189, 248),
        "sky_bottom": (186, 230, 253),
        "horizon_hill_far": (110, 193, 214),
        "horizon_hill_near": (74, 168, 130),
        "cloud_color": (255, 255, 255),
        "cloud_alpha": 225,
        "ground_top": (74, 222, 128),
        "ground_body": (180, 130, 82),
        "ground_stripe": (154, 106, 64),
        "pipe_main": (34, 197, 94),
        "pipe_highlight": (134, 239, 172),
        "pipe_shadow": (21, 128, 61),
        "star_alpha": 0,
        "rain_intensity": 0,
    },
    "cloudy": {
        "sky_top": (100, 116, 139),
        "sky_bottom": (203, 213, 225),
        "horizon_hill_far": (120, 135, 155),
        "horizon_hill_near": (71, 115, 108),
        "cloud_color": (226, 232, 240),
        "cloud_alpha": 235,
        "ground_top": (52, 168, 106),
        "ground_body": (145, 108, 76),
        "ground_stripe": (122, 88, 60),
        "pipe_main": (22, 163, 74),
        "pipe_highlight": (110, 231, 183),
        "pipe_shadow": (20, 83, 45),
        "star_alpha": 0,
        "rain_intensity": 0,
    },
    "night": {
        "sky_top": (15, 23, 42),
        "sky_bottom": (49, 46, 129),
        "horizon_hill_far": (30, 41, 82),
        "horizon_hill_near": (20, 62, 68),
        "cloud_color": (100, 116, 160),
        "cloud_alpha": 135,
        "ground_top": (22, 130, 88),
        "ground_body": (92, 68, 52),
        "ground_stripe": (74, 52, 40),
        "pipe_main": (16, 185, 129),
        "pipe_highlight": (110, 231, 183),
        "pipe_shadow": (6, 95, 70),
        "star_alpha": 230,
        "rain_intensity": 0,
    },
    "rainy": {
        "sky_top": (30, 41, 59),
        "sky_bottom": (71, 85, 105),
        "horizon_hill_far": (51, 65, 85),
        "horizon_hill_near": (34, 78, 74),
        "cloud_color": (148, 163, 184),
        "cloud_alpha": 230,
        "ground_top": (34, 139, 94),
        "ground_body": (108, 82, 60),
        "ground_stripe": (88, 65, 46),
        "pipe_main": (20, 184, 166),
        "pipe_highlight": (94, 234, 212),
        "pipe_shadow": (17, 94, 89),
        "star_alpha": 0,
        "rain_intensity": 90,
    },
}

# ---------------------------------------------------------------------------
# UI Color System (Modern Slate + Cyan/Emerald Accent Theme)
# ---------------------------------------------------------------------------
UI_BG_DARK = (15, 23, 42)
UI_CARD_BG = (22, 33, 56, 232)
UI_CARD_SOLID = (24, 35, 58)
UI_CARD_BORDER = (71, 98, 145)
UI_PRIMARY = (56, 189, 248)
UI_PRIMARY_HOVER = (125, 211, 252)
UI_ACCENT = (16, 185, 129)
UI_ACCENT_HOVER = (52, 211, 153)
UI_WARNING = (245, 158, 11)
UI_DANGER = (239, 68, 68)
UI_DANGER_HOVER = (248, 113, 113)
UI_PURPLE = (139, 92, 246)
UI_TEXT = (248, 250, 252)
UI_TEXT_MUTED = (148, 163, 184)
UI_TEXT_DARK = (15, 23, 42)

# ---------------------------------------------------------------------------
# Game Modes & AI Skill Tiers
# ---------------------------------------------------------------------------
GAME_MODES = ["classic", "ai_challenge", "survival", "practice"]
MODE_INFO = {
    "classic": {
        "title": "Classic Mode",
        "subtitle": "Fixed Speed & Gap",
        "description": "Traditional arcade flight with steady pipe speed and standard gap size.",
        "color": (56, 189, 248),
    },
    "ai_challenge": {
        "title": "AI Challenge",
        "subtitle": "Adaptive Difficulty",
        "description": "Scikit-learn analyzes your skill and dynamically tunes gap size and pipe speed.",
        "color": (139, 92, 246),
    },
    "survival": {
        "title": "Survival Mode",
        "subtitle": "Progressive Escalation",
        "description": "Starts fair and steadily accelerates as you survive longer and score higher.",
        "color": (245, 158, 11),
    },
    "practice": {
        "title": "Practice Mode",
        "subtitle": "Wide Gaps & Guide",
        "description": "Relaxed speed, wider pipe openings, and a subtle gap-center guide for learning.",
        "color": (16, 185, 129),
    },
}

SKILL_LEVELS = ["Beginner", "Intermediate", "Advanced"]
SKILL_COLORS = {
    "Beginner": (56, 189, 248),
    "Intermediate": (245, 158, 11),
    "Advanced": (16, 185, 129),
}
RETRAIN_EVERY_N_GAMES = 5
