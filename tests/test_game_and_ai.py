"""
Comprehensive unit and integration tests for FLAPPY BIRD AI – Smart Flight.

Covers core physics, pipes, collisions, backgrounds, all 4 game modes,
data persistence (CSV + SQLite + JSON), Scikit-learn training & inference,
adaptive difficulty, Pandas/Matplotlib dashboard, and headless GameEngine screens.
"""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

import config
from ai.data_collector import DataCollector
from ai.difficulty_model import AdaptiveDifficultyModel
from ai.player_analyzer import PlayerAnalyzer
from ai.train_model import train_skill_model
from dashboard.statistics import StatisticsDashboard
from game.background import BackgroundManager
from game.bird import Bird
from game.collision import check_collision
from game.game_engine import GameEngine
from game.pipes import PipeManager, PipePair
from modes.ai_mode import AIChallengeMode
from modes.classic import ClassicMode
from modes.practice import PracticeMode
from modes.survival import SurvivalMode


class TestCoreGameplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        pygame.init()
        pygame.display.set_mode((config.SCREEN_WIDTH, config.SCREEN_HEIGHT), pygame.HIDDEN)

    def test_bird_flap_gravity_and_skins(self) -> None:
        bird = Bird()
        start_y = bird.y
        bird.flap()
        self.assertLess(bird.vy, 0)
        self.assertEqual(bird.flap_count, 1)
        bird.update(1 / 60.0)
        self.assertLess(bird.y, start_y)

        # Gravity eventually pulls bird downward
        for _ in range(40):
            bird.update(1 / 60.0)
        self.assertGreater(bird.vy, 0)

        bird.set_skin("cyber_owl")
        self.assertEqual(bird.skin_key, "cyber_owl")

    def test_pipe_spawning_and_scoring(self) -> None:
        pm = PipeManager(rng_seed=7)
        pm.reset(speed=4.0, gap_size=160.0)
        pm.spawn_pipe(config.BIRD_X + 10)
        scored = 0
        for _ in range(30):
            scored += pm.update(1 / 60.0, config.BIRD_X)
        self.assertEqual(scored, 1)
        self.assertTrue(all(config.MIN_PIPE_GAP <= p.gap_size <= config.MAX_PIPE_GAP for p in pm.pipes))

    def test_collision_detection_cases(self) -> None:
        bird = Bird(x=200, y=250)
        safe_pipe = PipePair(x=170, gap_y=250, gap_size=180)
        self.assertFalse(check_collision(bird, [safe_pipe]).collided)

        bird.y = 40
        self.assertEqual(check_collision(bird, [safe_pipe]).reason, "top_pipe")

        bird.y = 460
        self.assertEqual(check_collision(bird, [safe_pipe]).reason, "bottom_pipe")

        bird.y = config.PLAYABLE_HEIGHT - 2
        self.assertEqual(check_collision(bird, []).reason, "ground")

        bird.y = 2
        self.assertEqual(check_collision(bird, []).reason, "ceiling")

    def test_background_theme_transitions(self) -> None:
        bg = BackgroundManager("auto")
        surf = pygame.Surface((config.SCREEN_WIDTH, config.SCREEN_HEIGHT))
        for theme in config.VISUAL_THEMES:
            bg.set_theme_mode(theme)
            for _ in range(5):
                bg.update(0.2, scroll_speed=3.5)
            bg.draw_sky(surf)
            bg.draw_weather_and_ground(surf)
        self.assertIn("rain_intensity", bg.current_palette)


class TestAIAndDashboard(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        root = Path(self.tmp_dir.name)
        self.collector = DataCollector(
            csv_path=root / "gameplay.csv",
            db_path=root / "player_history.db",
            settings_path=root / "settings.json",
        )
        self.model_path = root / "skill_model.joblib"

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_model_training_and_insufficient_data_fallback(self) -> None:
        # Insufficient data case
        small_csv = Path(self.tmp_dir.name) / "tiny.csv"
        small_csv.write_text(
            "timestamp,source,mode,score,survival_time,flaps,collisions,flap_rate,score_per_sec,avg_gap_offset,collision_reason,skill_label\n"
            "2026-01-01,baseline,classic,2,4.0,8,1,2.0,0.5,25.0,ground,Beginner\n",
            encoding="utf-8",
        )
        tiny_collector = DataCollector(
            csv_path=small_csv,
            db_path=Path(self.tmp_dir.name) / "tiny.db",
            settings_path=Path(self.tmp_dir.name) / "tiny.json",
        )
        tiny_report = train_skill_model(tiny_collector, Path(self.tmp_dir.name) / "tiny_model.joblib")
        self.assertFalse(tiny_report.success)

        tiny_analyzer = PlayerAnalyzer(tiny_collector, Path(self.tmp_dir.name) / "tiny_model.joblib")
        fallback_pred = tiny_analyzer.classify_performance(score=22, survival_time=28.0, flaps=50)
        self.assertEqual(fallback_pred.level, "Advanced")
        self.assertEqual(fallback_pred.model_source, "Rule-Based Baseline")

        # Full baseline dataset training
        report = train_skill_model(self.collector, self.model_path)
        self.assertTrue(report.success)
        self.assertGreaterEqual(report.sample_count, 40)

        analyzer = PlayerAnalyzer(self.collector, self.model_path)
        pred_beg = analyzer.classify_performance(score=1, survival_time=3.5, flaps=10)
        pred_adv = analyzer.classify_performance(score=26, survival_time=32.0, flaps=56)
        self.assertEqual(pred_beg.level, "Beginner")
        self.assertEqual(pred_adv.level, "Advanced")

    def test_adaptive_difficulty_and_modes(self) -> None:
        bird = Bird()
        pm = PipeManager()
        analyzer = PlayerAnalyzer(self.collector, self.model_path)

        for mode in (ClassicMode(), PracticeMode(), SurvivalMode(), AIChallengeMode(analyzer)):
            mode.on_start(bird, pm)
            for _ in range(15):
                mode.on_update(0.2, score=12, survival_time=18.0, flaps=32, avg_gap_offset=18.0, pipe_manager=pm)
            self.assertTrue(config.MIN_PIPE_GAP <= pm.gap_size <= config.MAX_PIPE_GAP)
            self.assertTrue(config.MIN_PIPE_SPEED <= pm.speed <= config.MAX_PIPE_SPEED)

        diff = AdaptiveDifficultyModel("Intermediate")
        state = diff.update_from_live_performance(0.5, score=15, survival_time=20.0, flaps=36, avg_gap_offset=12.0, predicted_tier="Advanced")
        self.assertTrue(config.MIN_PIPE_GAP <= state.pipe_gap <= config.MAX_PIPE_GAP)

    def test_dashboard_empty_and_populated(self) -> None:
        dash = StatisticsDashboard(self.collector)
        empty_sum = dash.compute_summary(include_baseline=False)
        self.assertEqual(empty_sum.total_games, 0)
        empty_chart = dash.render_chart_surface(480, 240, include_baseline=False)
        self.assertEqual(empty_chart.get_size(), (480, 240))

        self.collector.record_session("classic", 10, 14.2, 26, 1, 18.5, "top_pipe", "Intermediate", 0.89)
        self.collector.record_session("ai_challenge", 18, 22.8, 41, 1, 14.0, "bottom_pipe", "Advanced", 0.92)
        pop_sum = dash.compute_summary(include_baseline=False)
        self.assertEqual(pop_sum.total_games, 2)
        self.assertEqual(pop_sum.highest_score, 18)
        self.assertEqual(self.collector.get_high_score("ai_challenge"), 18)
        pop_chart = dash.render_chart_surface(480, 240, include_baseline=False)
        self.assertEqual(pop_chart.get_size(), (480, 240))


class TestHeadlessEngine(unittest.TestCase):
    def test_all_screens_and_game_loop_smoke(self) -> None:
        engine = GameEngine(headless=True)
        for state in (
            engine.MENU,
            engine.MODE_SELECT,
            engine.SETTINGS,
            engine.INSTRUCTIONS,
            engine.STATISTICS,
            engine.READY,
            engine.PLAYING,
            engine.PAUSED,
        ):
            engine.state = state
            engine._update(1 / 60.0)
            engine._render()

        engine.start_new_run("ai_challenge")
        engine.state = engine.PLAYING
        engine.bird.flap()
        for _ in range(10):
            engine._update(1 / 60.0)
            engine._render()

        # Verify Game Over + AI Performance Coach rendering (using temp collector so workspace DB stays clean)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            engine.collector = DataCollector(
                csv_path=root / "gameplay.csv",
                db_path=root / "player_history.db",
                settings_path=root / "settings.json",
            )
            engine.analyzer.collector = engine.collector
            engine.dashboard.collector = engine.collector
            engine.score = 7
            engine.survival_time = 11.5
            engine._handle_game_over("top_pipe")
            self.assertEqual(engine.state, engine.GAME_OVER)
            engine._render()

        pygame.quit()


if __name__ == "__main__":
    unittest.main()
