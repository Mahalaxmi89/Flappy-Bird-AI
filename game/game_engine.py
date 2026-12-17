"""
Main GameEngine coordinating states, UI screens, gameplay loop, AI integration,
sound, dynamic backgrounds, and statistics dashboard.
"""

from __future__ import annotations

from typing import Dict, List, Optional

import pygame

import config
from ai.data_collector import DataCollector
from ai.player_analyzer import PlayerAnalyzer, SkillPrediction
from assets.generate_assets import ensure_assets
from dashboard.statistics import StatisticsDashboard
from game.background import BackgroundManager
from game.bird import Bird
from game.collision import check_collision
from game.pipes import PipeManager
from game.sound_manager import SoundManager
from game.ui_widgets import Button, FontManager, draw_glass_card, draw_pill, wrap_text
from modes.ai_mode import AIChallengeMode
from modes.base_mode import BaseGameMode
from modes.classic import ClassicMode
from modes.practice import PracticeMode
from modes.survival import SurvivalMode


class GameEngine:
    """Top-level state machine and Pygame loop controller."""

    MENU = "MAIN_MENU"
    MODE_SELECT = "MODE_SELECT"
    SETTINGS = "SETTINGS"
    INSTRUCTIONS = "INSTRUCTIONS"
    STATISTICS = "STATISTICS"
    READY = "READY"
    PLAYING = "PLAYING"
    PAUSED = "PAUSED"
    GAME_OVER = "GAME_OVER"

    def __init__(self, headless: bool = False) -> None:
        ensure_assets()
        pygame.init()
        self.headless = headless
        flags = pygame.HIDDEN if headless else 0
        self.screen = pygame.display.set_mode((config.SCREEN_WIDTH, config.SCREEN_HEIGHT), flags)
        pygame.display.set_caption(config.APP_TITLE)

        icon_path = config.IMAGES_DIR / "app_icon.png"
        if icon_path.exists() and not headless:
            try:
                pygame.display.set_icon(pygame.image.load(str(icon_path)))
            except pygame.error:
                pass

        self.clock = pygame.time.Clock()
        self.running = True
        self.fonts = FontManager()

        # Core Data, AI & Stats
        self.collector = DataCollector()
        self.settings = self.collector.load_settings()
        self.analyzer = PlayerAnalyzer(self.collector)
        self.dashboard = StatisticsDashboard(self.collector)

        # Audio, Visuals & Game Objects
        self.sound = SoundManager(
            music_muted=bool(self.settings.get("music_muted", False)),
            sfx_muted=bool(self.settings.get("sfx_muted", False)),
        )
        self.background = BackgroundManager(theme_mode=str(self.settings.get("theme", "auto")))
        self.bird = Bird(skin_key=str(self.settings.get("skin", "sky_jay")))
        self.pipe_manager = PipeManager()

        # Game Modes
        self.modes: Dict[str, BaseGameMode] = {
            "classic": ClassicMode(),
            "ai_challenge": AIChallengeMode(self.analyzer),
            "survival": SurvivalMode(),
            "practice": PracticeMode(),
        }
        selected_mode = str(self.settings.get("selected_mode", "classic"))
        self.active_mode_id = selected_mode if selected_mode in self.modes else "classic"

        # Current Run Telemetry
        self.state = self.MENU
        self.score = 0
        self.survival_time = 0.0
        self.collisions = 0
        self.gap_offsets: List[float] = []
        self.last_run_summary: Optional[Dict[str, object]] = None
        self.last_prediction: Optional[SkillPrediction] = None
        self.coach_feedback: str = ""
        self.ai_notice: str = ""
        self.ai_notice_timer: float = 0.0

        # Screen-local UI state
        self.stats_include_baseline = False
        self.confirm_reset_stats = False
        self.settings_status_msg = ""

        # Persistent Buttons per screen
        self._init_buttons()

    def _init_buttons(self) -> None:
        cx = config.SCREEN_WIDTH // 2
        self.menu_buttons = {
            "play": Button((cx - 140, 238, 280, 52), "Play Now", config.UI_ACCENT, config.UI_ACCENT_HOVER, font_size=21),
            "modes": Button((cx - 140, 304, 280, 46), "Select Game Mode", config.UI_PRIMARY, config.UI_PRIMARY_HOVER, font_size=17),
            "stats": Button((cx - 140, 362, 134, 44), "Statistics", (51, 65, 85), (71, 85, 105), config.UI_TEXT, config.UI_CARD_BORDER, font_size=16),
            "settings": Button((cx + 6, 362, 134, 44), "Settings", (51, 65, 85), (71, 85, 105), config.UI_TEXT, config.UI_CARD_BORDER, font_size=16),
            "instructions": Button((cx - 140, 418, 134, 44), "How to Play", (51, 65, 85), (71, 85, 105), config.UI_TEXT, config.UI_CARD_BORDER, font_size=16),
            "quit": Button((cx + 6, 418, 134, 44), "Quit", config.UI_DANGER, config.UI_DANGER_HOVER, config.UI_TEXT, font_size=16),
        }
        self.hud_mute_btn = Button((config.SCREEN_WIDTH - 118, 14, 52, 34), "SFX", (30, 41, 59), (51, 65, 85), config.UI_TEXT, config.UI_CARD_BORDER, font_size=13, radius=10)
        self.hud_pause_btn = Button((config.SCREEN_WIDTH - 58, 14, 42, 34), "||", (30, 41, 59), (51, 65, 85), config.UI_TEXT, config.UI_CARD_BORDER, font_size=14, radius=10)

        self.pause_buttons = {
            "resume": Button((cx - 115, 250, 230, 46), "Resume", config.UI_ACCENT, config.UI_ACCENT_HOVER, font_size=18),
            "restart": Button((cx - 115, 308, 230, 46), "Restart Run", config.UI_PRIMARY, config.UI_PRIMARY_HOVER, font_size=17),
            "menu": Button((cx - 115, 366, 230, 46), "Main Menu", (51, 65, 85), (71, 85, 105), config.UI_TEXT, config.UI_CARD_BORDER, font_size=17),
        }

        self.gameover_buttons = {
            "restart": Button((145, 514, 165, 46), "Play Again", config.UI_ACCENT, config.UI_ACCENT_HOVER, font_size=17),
            "modes": Button((325, 514, 165, 46), "Change Mode", config.UI_PRIMARY, config.UI_PRIMARY_HOVER, font_size=16),
            "stats": Button((505, 514, 165, 46), "Statistics", (51, 65, 85), (71, 85, 105), config.UI_TEXT, config.UI_CARD_BORDER, font_size=16),
            "menu": Button((685, 514, 165, 46), "Main Menu", (51, 65, 85), (71, 85, 105), config.UI_TEXT, config.UI_CARD_BORDER, font_size=16),
        }

        self.back_button = Button((36, 24, 120, 40), "<- Back", (30, 41, 59), (51, 65, 85), config.UI_TEXT, config.UI_CARD_BORDER, font_size=15, radius=10)

        # Mode Select card buttons (2x2 grid)
        self.mode_card_rects: Dict[str, pygame.Rect] = {}
        self.mode_play_buttons: Dict[str, Button] = {}
        positions = [(78, 120), (512, 120), (78, 344), (512, 344)]
        for mode_id, (mx, my) in zip(config.GAME_MODES, positions):
            self.mode_card_rects[mode_id] = pygame.Rect(mx, my, 410, 200)
            col = config.MODE_INFO[mode_id]["color"]
            self.mode_play_buttons[mode_id] = Button(
                (mx + 224, my + 144, 164, 40),
                "Play Mode",
                col,
                config.UI_TEXT,
                config.UI_TEXT_DARK,
                font_size=15,
                radius=10,
            )

        # Settings screen buttons
        self.skin_rects: Dict[str, pygame.Rect] = {}
        for idx, skin_key in enumerate(config.BIRD_SKINS):
            self.skin_rects[skin_key] = pygame.Rect(88 + idx * 208, 152, 192, 122)

        self.theme_buttons: Dict[str, Button] = {}
        for idx, theme_key in enumerate(config.VISUAL_THEMES):
            self.theme_buttons[theme_key] = Button(
                (88 + idx * 168, 326, 154, 40),
                config.THEME_LABELS[theme_key],
                (51, 65, 85),
                (71, 85, 105),
                config.UI_TEXT,
                config.UI_CARD_BORDER,
                font_size=13,
                radius=10,
            )

        self.music_toggle_btn = Button((88, 424, 240, 44), "Music: ON", config.UI_ACCENT, config.UI_ACCENT_HOVER, font_size=15, radius=10)
        self.sfx_toggle_btn = Button((348, 424, 240, 44), "Sound FX: ON", config.UI_ACCENT, config.UI_ACCENT_HOVER, font_size=15, radius=10)
        self.retrain_btn = Button((608, 424, 304, 44), "Retrain AI Model", config.UI_PURPLE, (167, 139, 250), config.UI_TEXT, font_size=15, radius=10)

        # Instructions screen extra Play button
        self.instr_play_btn = Button((cx - 120, 548, 240, 46), "Start Flying!", config.UI_ACCENT, config.UI_ACCENT_HOVER, font_size=18)

        # Statistics screen bottom controls
        self.stats_toggle_btn = Button((46, 566, 260, 42), "View: Player History", config.UI_PRIMARY, config.UI_PRIMARY_HOVER, font_size=14, radius=10)
        self.stats_retrain_btn = Button((324, 566, 200, 42), "Retrain AI Model", config.UI_PURPLE, (167, 139, 250), config.UI_TEXT, font_size=14, radius=10)
        self.stats_reset_btn = Button((542, 566, 220, 42), "Reset Player History", (71, 85, 105), config.UI_DANGER, config.UI_TEXT, config.UI_CARD_BORDER, font_size=14, radius=10)
        self.stats_back_btn = Button((780, 566, 174, 42), "Main Menu", (51, 65, 85), (71, 85, 105), config.UI_TEXT, config.UI_CARD_BORDER, font_size=14, radius=10)

    @property
    def active_mode(self) -> BaseGameMode:
        return self.modes[self.active_mode_id]

    def _save_current_settings(self) -> None:
        self.settings["skin"] = self.bird.skin_key
        self.settings["theme"] = self.background.theme_mode
        self.settings["music_muted"] = self.sound.music_muted
        self.settings["sfx_muted"] = self.sound.sfx_muted
        self.settings["selected_mode"] = self.active_mode_id
        self.collector.save_settings(self.settings)

    def start_new_run(self, mode_id: Optional[str] = None) -> None:
        """Reset world state and enter READY pre-flight hover state."""
        if mode_id is not None and mode_id in self.modes:
            self.active_mode_id = mode_id
            self._save_current_settings()

        self.score = 0
        self.survival_time = 0.0
        self.collisions = 0
        self.gap_offsets.clear()
        self.last_run_summary = None
        self.last_prediction = None
        self.coach_feedback = ""
        self.ai_notice = ""
        self.ai_notice_timer = 0.0

        self.active_mode.on_start(self.bird, self.pipe_manager)
        self.background.reset_cycle()
        self.state = self.READY

    def _handle_game_over(self, collision_reason: str) -> None:
        """Finalize telemetry, run Scikit-learn classification + AI Coach, and save history."""
        self.collisions = 1
        self.sound.play_sfx("collision")

        avg_offset = float(sum(self.gap_offsets) / len(self.gap_offsets)) if self.gap_offsets else 28.0
        prediction = self.analyzer.classify_performance(
            score=self.score,
            survival_time=self.survival_time,
            flaps=self.bird.flap_count,
        )
        summary = self.collector.record_session(
            mode=self.active_mode_id,
            score=self.score,
            survival_time=self.survival_time,
            flaps=self.bird.flap_count,
            collisions=self.collisions,
            avg_gap_offset=avg_offset,
            collision_reason=collision_reason,
            skill_label=prediction.level,
            confidence=prediction.confidence,
        )

        history_df = self.collector.get_player_sessions_df()
        self.coach_feedback = self.analyzer.generate_coach_feedback(
            score=self.score,
            survival_time=self.survival_time,
            flaps=self.bird.flap_count,
            collision_reason=collision_reason,
            avg_gap_offset=avg_offset,
            prediction=prediction,
            history_df=history_df,
        )

        retrain_report = self.analyzer.maybe_retrain_after_game()
        if retrain_report is not None and retrain_report.success:
            self.ai_notice = f"AI Model updated on {retrain_report.sample_count} runs!"

        self.last_run_summary = summary
        self.last_prediction = prediction
        self.dashboard.invalidate_cache()
        self.state = self.GAME_OVER

    def run(self) -> None:
        """Main 60 FPS game loop."""
        while self.running:
            dt = min(0.05, self.clock.tick(config.FPS) / 1000.0)
            self._handle_events()
            self._update(dt)
            self._render()
            pygame.display.flip()
        pygame.quit()

    def _handle_events(self) -> None:
        mouse_pos = pygame.mouse.get_pos()
        self._update_button_hover(mouse_pos)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                return

            if event.type == pygame.KEYDOWN and event.key == pygame.K_m:
                self.sound.toggle_all()
                self._save_current_settings()
                continue

            if self.state == self.MENU:
                self._events_menu(event)
            elif self.state == self.MODE_SELECT:
                self._events_mode_select(event)
            elif self.state == self.SETTINGS:
                self._events_settings(event)
            elif self.state == self.INSTRUCTIONS:
                self._events_instructions(event)
            elif self.state == self.STATISTICS:
                self._events_statistics(event)
            elif self.state == self.READY:
                self._events_ready(event)
            elif self.state == self.PLAYING:
                self._events_playing(event)
            elif self.state == self.PAUSED:
                self._events_paused(event)
            elif self.state == self.GAME_OVER:
                self._events_game_over(event)

    def _update_button_hover(self, pos: tuple[int, int]) -> None:
        self.hud_mute_btn.update(pos)
        self.hud_pause_btn.update(pos)
        for btn in self.menu_buttons.values():
            btn.update(pos)
        for btn in self.pause_buttons.values():
            btn.update(pos)
        for btn in self.gameover_buttons.values():
            btn.update(pos)
        for btn in self.mode_play_buttons.values():
            btn.update(pos)
        for btn in self.theme_buttons.values():
            btn.update(pos)
        self.back_button.update(pos)
        self.music_toggle_btn.update(pos)
        self.sfx_toggle_btn.update(pos)
        self.retrain_btn.update(pos)
        self.instr_play_btn.update(pos)
        self.stats_toggle_btn.update(pos)
        self.stats_retrain_btn.update(pos)
        self.stats_reset_btn.update(pos)
        self.stats_back_btn.update(pos)

    def _events_menu(self, event: pygame.event.Event) -> None:
        if self.hud_mute_btn.is_clicked(event):
            self.sound.toggle_all()
            self._save_current_settings()
            return
        if self.menu_buttons["play"].is_clicked(event):
            self.sound.play_sfx("click")
            self.start_new_run()
        elif self.menu_buttons["modes"].is_clicked(event):
            self.sound.play_sfx("click")
            self.state = self.MODE_SELECT
        elif self.menu_buttons["stats"].is_clicked(event):
            self.sound.play_sfx("click")
            self.confirm_reset_stats = False
            self.state = self.STATISTICS
        elif self.menu_buttons["settings"].is_clicked(event):
            self.sound.play_sfx("click")
            self.settings_status_msg = ""
            self.state = self.SETTINGS
        elif self.menu_buttons["instructions"].is_clicked(event):
            self.sound.play_sfx("click")
            self.state = self.INSTRUCTIONS
        elif self.menu_buttons["quit"].is_clicked(event):
            self.running = False
        elif event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_SPACE):
            self.sound.play_sfx("click")
            self.start_new_run()

    def _events_mode_select(self, event: pygame.event.Event) -> None:
        if self.back_button.is_clicked(event) or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
            self.sound.play_sfx("click")
            self.state = self.MENU
            return
        for mode_id, btn in self.mode_play_buttons.items():
            if btn.is_clicked(event):
                self.sound.play_sfx("click")
                self.start_new_run(mode_id)
                return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for mode_id, rect in self.mode_card_rects.items():
                if rect.collidepoint(event.pos):
                    self.sound.play_sfx("click")
                    self.active_mode_id = mode_id
                    self._save_current_settings()
                    return

    def _events_settings(self, event: pygame.event.Event) -> None:
        if self.back_button.is_clicked(event) or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
            self.sound.play_sfx("click")
            self.state = self.MENU
            return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for skin_key, rect in self.skin_rects.items():
                if rect.collidepoint(event.pos):
                    self.sound.play_sfx("click")
                    self.bird.set_skin(skin_key)
                    self._save_current_settings()
                    return

        for theme_key, btn in self.theme_buttons.items():
            if btn.is_clicked(event):
                self.sound.play_sfx("click")
                self.background.set_theme_mode(theme_key)
                self._save_current_settings()
                return

        if self.music_toggle_btn.is_clicked(event):
            self.sound.toggle_music()
            self.sound.play_sfx("click")
            self._save_current_settings()
        elif self.sfx_toggle_btn.is_clicked(event):
            self.sound.toggle_sfx()
            self.sound.play_sfx("click")
            self._save_current_settings()
        elif self.retrain_btn.is_clicked(event):
            self.sound.play_sfx("click")
            report = self.analyzer.retrain_model()
            self.settings_status_msg = report.message

    def _events_instructions(self, event: pygame.event.Event) -> None:
        if self.back_button.is_clicked(event) or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
            self.sound.play_sfx("click")
            self.state = self.MENU
        elif self.instr_play_btn.is_clicked(event):
            self.sound.play_sfx("click")
            self.start_new_run()

    def _events_statistics(self, event: pygame.event.Event) -> None:
        if self.stats_back_btn.is_clicked(event) or self.back_button.is_clicked(event) or (
            event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE
        ):
            self.sound.play_sfx("click")
            self.confirm_reset_stats = False
            self.state = self.MENU
            return
        if self.stats_toggle_btn.is_clicked(event):
            self.sound.play_sfx("click")
            self.stats_include_baseline = not self.stats_include_baseline
            self.dashboard.invalidate_cache()
        elif self.stats_retrain_btn.is_clicked(event):
            self.sound.play_sfx("click")
            report = self.analyzer.retrain_model()
            self.ai_notice = report.message
            self.ai_notice_timer = 4.0
        elif self.stats_reset_btn.is_clicked(event):
            self.sound.play_sfx("click")
            if not self.confirm_reset_stats:
                self.confirm_reset_stats = True
            else:
                self.collector.clear_player_history()
                self.analyzer.retrain_model()
                self.dashboard.invalidate_cache()
                self.confirm_reset_stats = False

    def _events_ready(self, event: pygame.event.Event) -> None:
        if self.hud_mute_btn.is_clicked(event):
            self.sound.toggle_all()
            self._save_current_settings()
            return
        if self.hud_pause_btn.is_clicked(event) or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
            self.sound.play_sfx("click")
            self.state = self.MENU
            return
        if self._is_flap_input(event):
            self.state = self.PLAYING
            self.bird.flap()
            self.sound.play_sfx("flap")

    def _events_playing(self, event: pygame.event.Event) -> None:
        if self.hud_mute_btn.is_clicked(event):
            self.sound.toggle_all()
            self._save_current_settings()
            return
        if self.hud_pause_btn.is_clicked(event) or (
            event.type == pygame.KEYDOWN and event.key in (pygame.K_p, pygame.K_ESCAPE)
        ):
            self.sound.play_sfx("click")
            self.state = self.PAUSED
            return
        if self._is_flap_input(event):
            self.bird.flap()
            self.sound.play_sfx("flap")

    def _events_paused(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_p, pygame.K_ESCAPE):
            self.sound.play_sfx("click")
            self.state = self.PLAYING
            return
        if self.pause_buttons["resume"].is_clicked(event):
            self.sound.play_sfx("click")
            self.state = self.PLAYING
        elif self.pause_buttons["restart"].is_clicked(event):
            self.sound.play_sfx("click")
            self.start_new_run()
        elif self.pause_buttons["menu"].is_clicked(event):
            self.sound.play_sfx("click")
            self.state = self.MENU

    def _events_game_over(self, event: pygame.event.Event) -> None:
        if self.gameover_buttons["restart"].is_clicked(event) or (
            event.type == pygame.KEYDOWN and event.key in (pygame.K_r, pygame.K_SPACE, pygame.K_RETURN)
        ):
            self.sound.play_sfx("click")
            self.start_new_run()
        elif self.gameover_buttons["modes"].is_clicked(event):
            self.sound.play_sfx("click")
            self.state = self.MODE_SELECT
        elif self.gameover_buttons["stats"].is_clicked(event):
            self.sound.play_sfx("click")
            self.confirm_reset_stats = False
            self.state = self.STATISTICS
        elif self.gameover_buttons["menu"].is_clicked(event) or (
            event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE
        ):
            self.sound.play_sfx("click")
            self.state = self.MENU

    @staticmethod
    def _is_flap_input(event: pygame.event.Event) -> bool:
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
            return True
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            return True
        return False

    def _update(self, dt: float) -> None:
        if self.ai_notice_timer > 0:
            self.ai_notice_timer = max(0.0, self.ai_notice_timer - dt)

        if self.state in (self.MENU, self.MODE_SELECT, self.SETTINGS, self.INSTRUCTIONS, self.STATISTICS):
            self.background.update(dt, scroll_speed=1.8)
            self.bird.update_hover(dt)
        elif self.state == self.READY:
            self.background.update(dt, scroll_speed=self.pipe_manager.speed * 0.65)
            self.bird.update_hover(dt)
        elif self.state == self.PLAYING:
            self.survival_time += dt
            self.background.update(dt, scroll_speed=self.pipe_manager.speed)
            self.bird.update(dt)

            earned = self.pipe_manager.update(dt, self.bird.x)
            if earned > 0:
                self.score += earned
                self.sound.play_sfx("score")

            next_pipe = self.pipe_manager.get_next_pipe(self.bird.x)
            if next_pipe is not None and abs((next_pipe.x + next_pipe.width / 2.0) - self.bird.x) < 35:
                self.gap_offsets.append(abs(self.bird.y - next_pipe.gap_y))

            avg_offset = float(sum(self.gap_offsets) / len(self.gap_offsets)) if self.gap_offsets else 25.0
            mode_event = self.active_mode.on_update(
                dt=dt,
                score=self.score,
                survival_time=self.survival_time,
                flaps=self.bird.flap_count,
                avg_gap_offset=avg_offset,
                pipe_manager=self.pipe_manager,
            )
            if mode_event == "tier_up":
                self.sound.play_sfx("level_up")
                self.ai_notice = f"AI Tier Promoted -> {self.modes['ai_challenge'].current_tier}!"
                self.ai_notice_timer = 2.6

            collision = check_collision(self.bird, self.pipe_manager.pipes)
            if collision.collided:
                self._handle_game_over(collision.reason)

    def _render(self) -> None:
        self.background.draw_sky(self.screen)

        if self.state in (self.READY, self.PLAYING, self.PAUSED, self.GAME_OVER):
            self.pipe_manager.draw(
                self.screen,
                self.background.get_pipe_colors(),
                show_guide=self.active_mode.show_guide,
            )

        self.background.draw_weather_and_ground(self.screen)

        if self.state in (self.READY, self.PLAYING, self.PAUSED):
            self.bird.draw(self.screen)
            self._render_hud()

        if self.state == self.MENU:
            self._render_menu()
        elif self.state == self.MODE_SELECT:
            self._render_mode_select()
        elif self.state == self.SETTINGS:
            self._render_settings()
        elif self.state == self.INSTRUCTIONS:
            self._render_instructions()
        elif self.state == self.STATISTICS:
            self._render_statistics()
        elif self.state == self.READY:
            self._render_ready_banner()
        elif self.state == self.PAUSED:
            self._render_pause_overlay()
        elif self.state == self.GAME_OVER:
            self.bird.draw(self.screen)
            self._render_game_over()

    def _render_menu(self) -> None:
        # Subtle dark scrim so cards read sharply over any weather theme
        scrim = pygame.Surface((config.SCREEN_WIDTH, config.SCREEN_HEIGHT), pygame.SRCALPHA)
        scrim.fill((10, 18, 35, 95))
        self.screen.blit(scrim, (0, 0))

        self.bird.draw(self.screen, position=(170, self.bird.y - 40))

        draw_glass_card(self.screen, (295, 58, 410, 442), radius=24)
        title_font = self.fonts.get(36, bold=True)
        sub_font = self.fonts.get(16, bold=True)
        info_font = self.fonts.get(13)

        title = title_font.render("FLAPPY BIRD AI", True, config.UI_TEXT)
        sub = sub_font.render("SMART FLIGHT EDITION", True, config.UI_PRIMARY)
        self.screen.blit(title, title.get_rect(center=(config.SCREEN_WIDTH // 2, 108)))
        self.screen.blit(sub, sub.get_rect(center=(config.SCREEN_WIDTH // 2, 142)))

        best_overall = self.collector.get_high_score(None)
        tier_pred = self.analyzer.get_current_player_tier()
        mode_title = config.MODE_INFO[self.active_mode_id]["title"]
        draw_pill(
            self.screen,
            f"Best: {best_overall}   |   AI Tier: {tier_pred.level}",
            (config.SCREEN_WIDTH // 2, 182),
            self.fonts,
            bg_color=(30, 41, 59),
            text_color=config.SKILL_COLORS.get(tier_pred.level, config.UI_PRIMARY),
            font_size=13,
        )
        mode_lbl = info_font.render(f"Active Mode: {mode_title}  |  Theme: {self.background.get_active_theme_label()}", True, config.UI_TEXT_MUTED)
        self.screen.blit(mode_lbl, mode_lbl.get_rect(center=(config.SCREEN_WIDTH // 2, 214)))

        for btn in self.menu_buttons.values():
            btn.draw(self.screen, self.fonts)

        self._draw_mute_button()

    def _render_mode_select(self) -> None:
        self._draw_header("Select Game Mode", "Choose how you want to fly today")
        self.back_button.draw(self.screen, self.fonts)

        high_scores = self.collector.get_all_high_scores()
        title_font = self.fonts.get(22, bold=True)
        sub_font = self.fonts.get(13, bold=True)
        body_font = self.fonts.get(14)

        for mode_id, rect in self.mode_card_rects.items():
            info = config.MODE_INFO[mode_id]
            is_selected = mode_id == self.active_mode_id
            border = info["color"] if is_selected else config.UI_CARD_BORDER
            draw_glass_card(self.screen, rect, border_color=border, border_width=3 if is_selected else 2)

            title_surf = title_font.render(info["title"], True, config.UI_TEXT)
            self.screen.blit(title_surf, (rect.x + 22, rect.y + 18))

            draw_pill(
                self.screen,
                info["subtitle"],
                (rect.right - 92, rect.y + 30),
                self.fonts,
                bg_color=info["color"],
                text_color=config.UI_TEXT_DARK,
                font_size=12,
                pad_x=10,
                pad_y=4,
            )

            lines = wrap_text(info["description"], body_font, rect.width - 44)
            for idx, line in enumerate(lines[:3]):
                ls = body_font.render(line, True, config.UI_TEXT_MUTED)
                self.screen.blit(ls, (rect.x + 22, rect.y + 62 + idx * 22))

            best_txt = sub_font.render(f"Mode Best: {high_scores.get(mode_id, 0)}", True, config.UI_WARNING)
            self.screen.blit(best_txt, (rect.x + 22, rect.y + 154))
            self.mode_play_buttons[mode_id].draw(self.screen, self.fonts)

    def _render_settings(self) -> None:
        self._draw_header("Settings & Customization", "Choose your bird skin, dynamic sky, audio, and AI model")
        self.back_button.draw(self.screen, self.fonts)

        draw_glass_card(self.screen, (56, 98, 888, 492))
        sec_font = self.fonts.get(17, bold=True)
        lbl_font = self.fonts.get(14, bold=True)
        small_font = self.fonts.get(13)

        # Bird Skins
        self.screen.blit(sec_font.render("Bird Skin", True, config.UI_TEXT), (88, 118))
        for skin_key, rect in self.skin_rects.items():
            selected = skin_key == self.bird.skin_key
            border = config.UI_PRIMARY if selected else config.UI_CARD_BORDER
            draw_glass_card(self.screen, rect, fill_rgba=(15, 23, 42, 220), border_color=border, radius=14, border_width=3 if selected else 1)

            frame = self.bird.frames[skin_key][self.bird.frame_index]
            self.screen.blit(frame, frame.get_rect(center=(rect.centerx, rect.y + 50)))
            name_surf = lbl_font.render(config.BIRD_SKINS[skin_key]["name"], True, config.UI_TEXT if selected else config.UI_TEXT_MUTED)
            self.screen.blit(name_surf, name_surf.get_rect(center=(rect.centerx, rect.y + 98)))

        # Visual Themes
        self.screen.blit(sec_font.render("Dynamic Environment Theme", True, config.UI_TEXT), (88, 294))
        for theme_key, btn in self.theme_buttons.items():
            if theme_key == self.background.theme_mode:
                btn.bg_color = config.UI_PRIMARY
                btn.hover_color = config.UI_PRIMARY_HOVER
                btn.text_color = config.UI_TEXT_DARK
            else:
                btn.bg_color = (30, 41, 59)
                btn.hover_color = (51, 65, 85)
                btn.text_color = config.UI_TEXT
            btn.draw(self.screen, self.fonts)

        # Audio & AI Retraining
        self.screen.blit(sec_font.render("Audio & Scikit-learn AI Model", True, config.UI_TEXT), (88, 390))
        self.music_toggle_btn.text = "Music: MUTED" if self.sound.music_muted else "Music: ON"
        self.music_toggle_btn.bg_color = (71, 85, 105) if self.sound.music_muted else config.UI_ACCENT
        self.music_toggle_btn.text_color = config.UI_TEXT if self.sound.music_muted else config.UI_TEXT_DARK

        self.sfx_toggle_btn.text = "Sound FX: MUTED" if self.sound.sfx_muted else "Sound FX: ON"
        self.sfx_toggle_btn.bg_color = (71, 85, 105) if self.sound.sfx_muted else config.UI_ACCENT
        self.sfx_toggle_btn.text_color = config.UI_TEXT if self.sound.sfx_muted else config.UI_TEXT_DARK

        self.music_toggle_btn.draw(self.screen, self.fonts)
        self.sfx_toggle_btn.draw(self.screen, self.fonts)
        self.retrain_btn.draw(self.screen, self.fonts)

        # Model Metadata Line
        meta = self.analyzer.model_metadata
        samples = meta.get("sample_count", 0)
        cv_acc = meta.get("cv_accuracy")
        acc_str = f" | CV Accuracy: {cv_acc * 100:.1f}%" if cv_acc is not None else ""
        default_info = f"Active Classifier: RandomForest ({samples} training rows{acc_str}) — auto-retrains every {config.RETRAIN_EVERY_N_GAMES} games."
        status_text = self.settings_status_msg or default_info
        status_col = config.UI_ACCENT if self.settings_status_msg else config.UI_TEXT_MUTED
        self.screen.blit(small_font.render(status_text, True, status_col), (88, 492))

        note_txt = small_font.render("Tip: Press M anytime during flight to mute or unmute all audio.", True, config.UI_TEXT_MUTED)
        self.screen.blit(note_txt, (88, 522))

    def _render_instructions(self) -> None:
        self._draw_header("How to Play", "Controls, Game Modes, and Smart Flight AI")
        self.back_button.draw(self.screen, self.fonts)

        left_card = draw_glass_card(self.screen, (56, 104, 428, 424))
        right_card = draw_glass_card(self.screen, (516, 104, 428, 424))

        h_font = self.fonts.get(19, bold=True)
        b_font = self.fonts.get(14)

        self.screen.blit(h_font.render("Flight Controls", True, config.UI_PRIMARY), (left_card.x + 24, left_card.y + 22))
        controls = [
            "SPACE / W / UP / Left Click : Flap upward",
            "P or ESC : Pause / Resume mid-flight",
            "M : Quick Mute / Unmute audio",
            "R : Quick Restart on Game Over",
            "",
            "Scoring & Tips:",
            "- Pass cleanly through each pipe gap for +1 point.",
            "- Avoid pipes, the ground, and the upper ceiling.",
            "- Steady rhythmic taps keep you near gap centers.",
            "- Practice Mode shows green center guide lines!",
        ]
        for idx, line in enumerate(controls):
            surf = b_font.render(line, True, config.UI_TEXT if ":" in line else config.UI_TEXT_MUTED)
            self.screen.blit(surf, (left_card.x + 24, left_card.y + 62 + idx * 30))

        self.screen.blit(h_font.render("AI & Game Modes", True, config.UI_PURPLE), (right_card.x + 24, right_card.y + 22))
        ai_lines = [
            "Classic Mode: Fixed speed and standard gap.",
            "AI Challenge: Scikit-learn predicts your skill tier",
            "(Beginner / Intermediate / Advanced) and adapts",
            "pipe gap size and speed smoothly in real time.",
            "Survival Mode: Speed rises and gaps tighten over time.",
            "Practice Mode: Wider gaps and slower pace.",
            "",
            "AI Performance Coach:",
            "After every game, your score, survival time, flaps,",
            "and collision type are analyzed to give tailored tips.",
        ]
        for idx, line in enumerate(ai_lines):
            surf = b_font.render(line, True, config.UI_TEXT if ":" in line else config.UI_TEXT_MUTED)
            self.screen.blit(surf, (right_card.x + 24, right_card.y + 62 + idx * 30))

        self.instr_play_btn.draw(self.screen, self.fonts)

    def _render_statistics(self) -> None:
        self._draw_header("Statistics Dashboard", "Pandas Analytics & Matplotlib Performance Charts")
        summary = self.dashboard.compute_summary(include_baseline=self.stats_include_baseline)

        # Top 5 KPI cards
        kpis = [
            ("Total Games", str(summary.total_games), config.UI_PRIMARY),
            ("Highest Score", str(summary.highest_score), config.UI_WARNING),
            ("Average Score", f"{summary.average_score:.1f}", config.UI_ACCENT),
            ("Avg Survival", f"{summary.average_survival_time:.1f}s", config.UI_PRIMARY),
            ("Latest AI Tier", summary.latest_skill, config.SKILL_COLORS.get(summary.latest_skill, config.UI_TEXT_MUTED)),
        ]
        lbl_f = self.fonts.get(12, bold=True)
        val_f = self.fonts.get(22, bold=True)
        for idx, (label, val, col) in enumerate(kpis):
            kx = 46 + idx * 184
            card = draw_glass_card(self.screen, (kx, 96, 172, 74), radius=12)
            self.screen.blit(lbl_f.render(label, True, config.UI_TEXT_MUTED), (card.x + 14, card.y + 12))
            self.screen.blit(val_f.render(val, True, col), (card.x + 14, card.y + 34))

        # Left Chart Panel (Matplotlib surface)
        chart_card = draw_glass_card(self.screen, (46, 184, 578, 314), radius=14)
        chart_surf = self.dashboard.render_chart_surface(
            width=558,
            height=294,
            include_baseline=self.stats_include_baseline,
        )
        self.screen.blit(chart_surf, (chart_card.x + 10, chart_card.y + 10))

        # Right History Table Panel
        hist_card = draw_glass_card(self.screen, (640, 184, 314, 314), radius=14)
        h_font = self.fonts.get(15, bold=True)
        row_font = self.fonts.get(12)
        self.screen.blit(h_font.render("Recent Performance History", True, config.UI_TEXT), (hist_card.x + 16, hist_card.y + 14))

        headers = [("Mode", 16), ("Scr", 128), ("Time", 174), ("Flp", 222), ("Tier", 256)]
        for h_txt, hx in headers:
            self.screen.blit(lbl_f.render(h_txt, True, config.UI_TEXT_MUTED), (hist_card.x + hx, hist_card.y + 44))
        pygame.draw.line(self.screen, config.UI_CARD_BORDER, (hist_card.x + 14, hist_card.y + 64), (hist_card.right - 14, hist_card.y + 64), 1)

        if not summary.recent_rows:
            empty_msg = row_font.render("No runs recorded yet.", True, config.UI_TEXT_MUTED)
            self.screen.blit(empty_msg, (hist_card.x + 16, hist_card.y + 90))
        else:
            for idx, r in enumerate(summary.recent_rows[:6]):
                ry = hist_card.y + 76 + idx * 36
                mode_short = str(r["mode"]).replace(" Mode", "").replace(" Challenge", "")
                tier_str = str(r["skill_label"])[:3]
                tier_col = config.SKILL_COLORS.get(str(r["skill_label"]), config.UI_TEXT)
                self.screen.blit(row_font.render(mode_short[:13], True, config.UI_TEXT), (hist_card.x + 16, ry))
                self.screen.blit(row_font.render(str(r["score"]), True, config.UI_WARNING), (hist_card.x + 128, ry))
                self.screen.blit(row_font.render(f"{r['survival_time']}s", True, config.UI_TEXT_MUTED), (hist_card.x + 174, ry))
                self.screen.blit(row_font.render(str(r["flaps"]), True, config.UI_TEXT_MUTED), (hist_card.x + 222, ry))
                self.screen.blit(row_font.render(tier_str, True, tier_col), (hist_card.x + 256, ry))

        # Status notice banner if retraining occurred
        if self.ai_notice_timer > 0 and self.ai_notice:
            draw_pill(self.screen, self.ai_notice, (config.SCREEN_WIDTH // 2, 532), self.fonts, config.UI_ACCENT, config.UI_TEXT_DARK, font_size=13)

        self.stats_toggle_btn.text = "View: All Data (+Sample)" if self.stats_include_baseline else "View: Player History"
        self.stats_reset_btn.text = "Click Again to Confirm!" if self.confirm_reset_stats else "Reset Player History"
        self.stats_reset_btn.bg_color = config.UI_DANGER if self.confirm_reset_stats else (71, 85, 105)

        self.stats_toggle_btn.draw(self.screen, self.fonts)
        self.stats_retrain_btn.draw(self.screen, self.fonts)
        self.stats_reset_btn.draw(self.screen, self.fonts)
        self.stats_back_btn.draw(self.screen, self.fonts)

    def _render_hud(self) -> None:
        # Top-left mode & live telemetry pill
        badge_text = f"{self.active_mode.title}  |  {self.active_mode.get_hud_badge(self.pipe_manager)}"
        pill_font = self.fonts.get(13, bold=True)
        txt_surf = pill_font.render(badge_text, True, config.UI_TEXT)
        pill_rect = pygame.Rect(16, 14, txt_surf.get_width() + 26, 34)
        draw_glass_card(self.screen, pill_rect, fill_rgba=(15, 23, 42, 205), radius=10, border_width=1)
        self.screen.blit(txt_surf, txt_surf.get_rect(center=pill_rect.center))

        # Center large score
        score_font = self.fonts.get(44, bold=True)
        shadow = score_font.render(str(self.score), True, (15, 23, 42))
        main_s = score_font.render(str(self.score), True, (255, 255, 255))
        self.screen.blit(shadow, shadow.get_rect(center=(config.SCREEN_WIDTH // 2 + 2, 46)))
        self.screen.blit(main_s, main_s.get_rect(center=(config.SCREEN_WIDTH // 2, 44)))

        if self.ai_notice_timer > 0 and self.ai_notice:
            draw_pill(self.screen, self.ai_notice, (config.SCREEN_WIDTH // 2, 92), self.fonts, config.UI_PURPLE, config.UI_TEXT, font_size=13)

        self._draw_mute_button()
        self.hud_pause_btn.draw(self.screen, self.fonts)

    def _draw_mute_button(self) -> None:
        self.hud_mute_btn.text = "MUTE" if self.sound.is_any_muted else "SND"
        self.hud_mute_btn.bg_color = (127, 29, 29) if self.sound.is_any_muted else (30, 41, 59)
        self.hud_mute_btn.draw(self.screen, self.fonts)

    def _render_ready_banner(self) -> None:
        draw_glass_card(self.screen, (320, 198, 360, 108), radius=16)
        h_font = self.fonts.get(22, bold=True)
        s_font = self.fonts.get(14)
        t1 = h_font.render("Ready to Fly!", True, config.UI_TEXT)
        t2 = s_font.render("Press SPACE or Click anywhere to flap", True, config.UI_PRIMARY)
        self.screen.blit(t1, t1.get_rect(center=(config.SCREEN_WIDTH // 2, 234)))
        self.screen.blit(t2, t2.get_rect(center=(config.SCREEN_WIDTH // 2, 272)))

    def _render_pause_overlay(self) -> None:
        overlay = pygame.Surface((config.SCREEN_WIDTH, config.SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((10, 18, 35, 160))
        self.screen.blit(overlay, (0, 0))

        draw_glass_card(self.screen, (335, 160, 330, 290), radius=20)
        title = self.fonts.get(28, bold=True).render("Game Paused", True, config.UI_TEXT)
        self.screen.blit(title, title.get_rect(center=(config.SCREEN_WIDTH // 2, 206)))
        for btn in self.pause_buttons.values():
            btn.draw(self.screen, self.fonts)

    def _render_game_over(self) -> None:
        overlay = pygame.Surface((config.SCREEN_WIDTH, config.SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((10, 18, 35, 165))
        self.screen.blit(overlay, (0, 0))

        card = draw_glass_card(self.screen, (115, 56, 770, 526), radius=22)
        summary = self.last_run_summary or {}
        pred = self.last_prediction

        # Header
        title = self.fonts.get(32, bold=True).render("Flight Complete", True, config.UI_TEXT)
        self.screen.blit(title, title.get_rect(center=(card.centerx, card.y + 38)))

        if summary.get("is_new_high_score"):
            draw_pill(self.screen, "NEW HIGH SCORE!", (card.centerx, card.y + 76), self.fonts, config.UI_WARNING, config.UI_TEXT_DARK, font_size=13)
        else:
            mode_lbl = config.MODE_INFO[self.active_mode_id]["title"]
            draw_pill(self.screen, f"{mode_lbl}", (card.centerx, card.y + 76), self.fonts, (51, 65, 85), config.UI_TEXT, font_size=13)

        # 5 Stat Tiles
        stats = [
            ("Final Score", str(summary.get("score", self.score)), config.UI_PRIMARY),
            ("Best Score", str(summary.get("mode_high_score", self.score)), config.UI_WARNING),
            ("Survival Time", f"{summary.get('survival_time', self.survival_time):.1f}s", config.UI_ACCENT),
            ("Total Flaps", str(summary.get("flaps", self.bird.flap_count)), config.UI_TEXT),
            ("Collisions", str(summary.get("collisions", 1)), config.UI_DANGER),
        ]
        lbl_f = self.fonts.get(12, bold=True)
        val_f = self.fonts.get(22, bold=True)
        for idx, (lbl, val, col) in enumerate(stats):
            tx = card.x + 28 + idx * 144
            tile = draw_glass_card(self.screen, (tx, card.y + 106, 134, 82), fill_rgba=(15, 23, 42, 225), radius=12, border_width=1)
            self.screen.blit(lbl_f.render(lbl, True, config.UI_TEXT_MUTED), (tile.x + 12, tile.y + 12))
            self.screen.blit(val_f.render(val, True, col), (tile.x + 12, tile.y + 38))

        # AI Performance Coach Panel
        coach_box = draw_glass_card(self.screen, (card.x + 28, card.y + 204, card.width - 56, 226), fill_rgba=(15, 23, 42, 230), border_color=config.UI_PURPLE, radius=16)
        self.screen.blit(self.fonts.get(18, bold=True).render("AI Performance Coach", True, config.UI_TEXT), (coach_box.x + 20, coach_box.y + 16))

        if pred is not None:
            tier_col = config.SKILL_COLORS.get(pred.level, config.UI_PRIMARY)
            draw_pill(
                self.screen,
                f"Skill Level: {pred.level} ({int(pred.confidence * 100)}%)",
                (coach_box.right - 145, coach_box.y + 28),
                self.fonts,
                bg_color=tier_col,
                text_color=config.UI_TEXT_DARK,
                font_size=13,
            )
            meta_txt = f"Classifier: {pred.model_source}  |  Tap Pace: {summary.get('flap_rate', 0.0):.2f}/s  |  Avg Gap Offset: {summary.get('avg_gap_offset', 0.0):.0f}px"
            self.screen.blit(self.fonts.get(12).render(meta_txt, True, config.UI_TEXT_MUTED), (coach_box.x + 20, coach_box.y + 52))

        coach_font = self.fonts.get(15)
        lines = wrap_text(self.coach_feedback, coach_font, coach_box.width - 44)
        for idx, line in enumerate(lines[:4]):
            self.screen.blit(coach_font.render(line, True, config.UI_TEXT), (coach_box.x + 20, coach_box.y + 92 + idx * 26))

        if self.ai_notice:
            self.screen.blit(self.fonts.get(12, bold=True).render(self.ai_notice, True, config.UI_ACCENT), (coach_box.x + 20, coach_box.bottom - 28))

        for btn in self.gameover_buttons.values():
            btn.draw(self.screen, self.fonts)

    def _draw_header(self, title: str, subtitle: str) -> None:
        t_surf = self.fonts.get(28, bold=True).render(title, True, config.UI_TEXT)
        s_surf = self.fonts.get(14).render(subtitle, True, config.UI_TEXT_MUTED)
        self.screen.blit(t_surf, t_surf.get_rect(center=(config.SCREEN_WIDTH // 2, 34)))
        self.screen.blit(s_surf, s_surf.get_rect(center=(config.SCREEN_WIDTH // 2, 64)))
