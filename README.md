# FLAPPY BIRD AI – Smart Flight

A complete, original 2D side-scrolling arcade game built with **Python**, **Pygame (pygame-ce)**, **Scikit-learn**, **Pandas**, **NumPy**, and **Matplotlib**. Beyond classic tap-to-fly gameplay, **Smart Flight** integrates machine-learning skill classification, adaptive difficulty, an AI Performance Coach, dynamic weather/day-night environments, and an interactive Statistics Dashboard.

---

## 1. Key Features

- **Core Arcade Flight**: Smooth 60 FPS gravity, upward flap impulse, wing-flap animation, circle-vs-rect collision detection, pause/resume, and persistent high scores.
- **Four Playable Game Modes**:
  1. **Classic Mode** – Traditional fixed speed and standard pipe gaps.
  2. **AI Challenge Mode** – Uses Scikit-learn to classify your skill (`Beginner`, `Intermediate`, `Advanced`) and dynamically adjusts pipe gap size and speed smoothly while keeping runs fair.
  3. **Survival Mode** – Steadily increases pipe speed and tightens gaps as you survive longer.
  4. **Practice Mode** – Wider gaps, gentler gravity, slower scroll speed, and a dashed gap-center guide line.
- **Dynamic Environment & Customization**:
  - Smoothly transitioning **Sunny Day**, **Cloudy Dusk**, **Starry Night**, and **Rainy Storm** themes (or **Auto Cycle**).
  - Four selectable original bird skins: **Sky Jay**, **Solar Finch**, **Cyber Owl**, and **Crimson Hawk**.
  - Original synthesized WAV sound effects and looping ambient music with **Music** and **SFX** mute toggles (`M` shortcut).
- **AI Performance Coach**: Post-game summary displaying Skill Tier + confidence, Final Score, Survival Time, Flaps, Collisions, and personalized coaching tips derived from your actual telemetry (flap rate, collision location, gap-centering offset, and personal average).
- **Statistics Dashboard**: Powered by **Pandas** and **Matplotlib** with KPI cards (Total Games, Highest Score, Average Score, Average Survival Time), Score Progress + Skill Tier charts, recent run history table, and baseline dataset preview toggle.

---

## 2. Project Architecture

```text
FLAPPY_BIRD_AI/
├── main.py                     # Application entry point
├── config.py                   # Window, physics, palette, mode, and AI bounds config
├── requirements.txt            # Python dependencies
├── README.md                   # Documentation & setup guide
├── assets/
│   ├── generate_assets.py      # Generates original bird PNGs, WAV audio, and TTF fonts
│   ├── images/                 # Bird skin sprite frames & app icon
│   ├── sounds/                 # Synthesized SFX (flap, score, collision, click, level_up) & music
│   └── fonts/                  # Open-source DejaVuSans fonts
├── game/
│   ├── bird.py                 # Bird physics, rotation, wing animation, skin loading
│   ├── pipes.py                # PipePair & PipeManager (fair gap transitions, scoring)
│   ├── background.py           # Parallax sky, stars, clouds, rain, ground, smooth RGB transitions
│   ├── collision.py            # Circle-vs-rect collision detection with impact reason
│   ├── sound_manager.py        # Audio playback & mute state management
│   ├── ui_widgets.py           # Reusable glass cards, buttons, pills, text wrapping
│   └── game_engine.py          # Top-level state machine, screens, HUD, and 60 FPS loop
├── ai/
│   ├── data_collector.py       # CSV + SQLite + JSON persistence & baseline dataset seeder
│   ├── train_model.py          # Scikit-learn Pipeline(StandardScaler + RandomForestClassifier)
│   ├── player_analyzer.py      # Skill classification, fallback rubric, and AI Coach feedback
│   └── difficulty_model.py     # Smooth adaptive gap/speed controller for AI Challenge Mode
├── modes/
│   ├── base_mode.py            # Common GameMode interface
│   ├── classic.py              # Classic fixed-difficulty mode
│   ├── ai_mode.py              # AI Challenge adaptive mode
│   ├── survival.py             # Progressive escalation mode
│   └── practice.py             # Beginner learning mode with guide line
├── dashboard/
│   └── statistics.py           # Pandas aggregation & Matplotlib-to-Pygame chart rendering
├── data/
│   ├── gameplay.csv            # Sample baseline dataset + appended player runs
│   ├── player_history.db       # SQLite storage for player sessions & per-mode high scores
│   ├── settings.json           # Saved skin, theme, audio, and selected mode
│   └── skill_model.joblib      # Serialized Scikit-learn classifier
└── tests/
    └── test_game_and_ai.py     # Automated unit & headless integration test suite
```

---

## 3. How the AI Model Works

1. **Data Collection (`ai/data_collector.py`)**:
   - Every completed run records `score`, `survival_time`, `flaps`, `collisions`, derived `flap_rate` (`flaps / survival_time`), `score_per_sec`, `avg_gap_offset` (average vertical distance from pipe gap centers), and `collision_reason` (`top_pipe`, `bottom_pipe`, `ceiling`, `ground`).
   - Runs are persisted to both `data/player_history.db` (SQLite) and `data/gameplay.csv`.
   - On first launch, `data/gameplay.csv` is initialized with a **48-row labeled baseline dataset** spanning Beginner, Intermediate, and Advanced runs so the classifier works out of the box.
2. **Classification (`ai/train_model.py` & `ai/player_analyzer.py`)**:
   - Trains a Scikit-learn `Pipeline` combining `StandardScaler` and `RandomForestClassifier(n_estimators=100, max_depth=6)` on 5 numeric features: `score`, `survival_time`, `flaps`, `flap_rate`, `score_per_sec`.
   - If fewer than 12 valid labeled rows are available, the system falls back gracefully to a deterministic rule-based baseline (`Rule-Based Baseline`) without crashing.
   - **Real Retraining**: The model genuinely retrains automatically every 5 completed player games—or immediately whenever you click **Retrain AI Model** in **Settings** or **Statistics**.
3. **Adaptive Difficulty (`ai/difficulty_model.py`)**:
   - Maps your predicted skill tier to target difficulty presets (`Beginner`: wider gap & slower pipes; `Intermediate`: balanced; `Advanced`: tighter gap & faster pipes).
   - Continuously refines targets using live score momentum and gap-centering precision, with exponential smoothing and strict safety clamps (`MIN_PIPE_GAP=115`, `MAX_PIPE_GAP=225`, `MIN_PIPE_SPEED=2.4`, `MAX_PIPE_SPEED=6.2`) so pipes never become impossible.

---

## 4. Installation & Running the Game

### Prerequisites
- Python 3.10+ (tested on Python 3.14.0 on Windows)

### Setup
```bash
cd FLAPPY_BIRD_AI
pip install -r requirements.txt
```

### Generate Assets / Train Initial Model (Optional — happens automatically on first run)
```bash
python -m assets.generate_assets
python -m ai.train_model
```

### Run the Game
```bash
python main.py
```

---

## 5. Controls

| Input | Action |
| :--- | :--- |
| `SPACE` / `W` / `UP` / `Left Click` | Flap upward |
| `P` or `ESC` | Pause / Resume during flight |
| `M` | Quick Mute / Unmute all audio |
| `R` | Quick Restart from Game Over |

---

## 6. Testing Instructions

Run the automated unit and headless integration test suite:
```bash
python -m unittest discover -s tests -v
```
This verifies bird physics, pipe scoring, collision detection, weather theme interpolation, all 4 game modes, CSV/SQLite persistence, Scikit-learn training & insufficient-data fallback, Pandas/Matplotlib chart generation, and headless `GameEngine` screen rendering.

---

## 7. Future Improvements

- **Reinforcement Learning Autopilot Demo**: Add a watchable DQN/NEAT AI bird mode so players can compare their flight style against an RL agent.
- **Global & Local Leaderboards**: Support named player profiles for classroom demos or tournaments.
- **Power-ups & Moving Pipes**: Add optional vertical oscillating pipes or temporary shield pickups in Survival Mode.
- **Time-Series Telemetry Export**: Export per-frame flight trajectories for deeper exploratory data analysis notebooks.
