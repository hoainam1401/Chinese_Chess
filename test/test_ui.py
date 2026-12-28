import unittest

import pygame

from xiangqi.constants import ACCENT, GREEN, HEIGHT, PURPLE, SIDEBAR_X, WIDTH
from xiangqi.game import Game
from xiangqi.ui import HUD, Menu, ResultScreen, make_scanlines


class TestUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.font.init()

    def setUp(self):
        self.surface = pygame.Surface((WIDTH, HEIGHT))
        self.game = Game(self.surface)

    def test_menu_renders_and_keyboard_selects_mode(self):
        menu = Menu()
        menu.update(0.1, (0, 0))
        menu.draw(self.surface, (0, 0))
        event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_2)
        self.assertIsNone(menu.handle_event(event))
        self.assertEqual(menu.mode, "cpu")
        event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_c)
        menu.handle_event(event)
        self.assertEqual(menu.side, GREEN)
        event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)
        action = menu.handle_event(event)
        self.assertEqual(action, ("start", "cpu", 3, GREEN))
        menu.update(0.1, (0, 0))
        menu.draw(self.surface, (0, 0))

    def test_menu_mouse_flow(self):
        menu = Menu()
        menu.update(0.01, (0, 0))
        click = lambda pos: pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos)
        menu.handle_event(click(menu.mode_buttons[1].rect.center))
        self.assertEqual(menu.mode, "cpu")
        menu.handle_event(click(menu.difficulty_buttons[2].rect.center))
        self.assertEqual(menu.depth, 4)
        menu.handle_event(click(menu.side_buttons[1].rect.center))
        self.assertEqual(menu.side, GREEN)
        action = menu.handle_event(click(menu.start_button.rect.center))
        self.assertEqual(action, ("start", "cpu", 4, GREEN))

    def test_hud_renders_in_both_modes(self):
        hud = HUD()
        hud.update(0.1, (0, 0), self.game)
        # With no snapshots the undo button is disabled.
        self.assertIsNone(hud.button_action((SIDEBAR_X + 30, 380), self.game))
        hud.draw(self.surface, self.game, "pvp", 3, (0, 0), human_side=PURPLE)
        hud.draw(
            self.surface, self.game, "cpu", 3, (0, 0),
            ai_thinking=True, ai_depth=3, human_side=GREEN,
        )
        self.game.select(9, 0)
        self.game.select(8, 0)
        self.game.update_effects(0.5)
        hud.update(0.1, (0, 0), self.game)
        action = hud.button_action((SIDEBAR_X + 30, 380), self.game)
        self.assertEqual(action, "undo")

    def test_result_screen_renders_win_and_draw(self):
        screen = ResultScreen()
        win = {
            "title": "Purple Wins!",
            "subtitle": "Checkmate!",
            "detail": "Green's general has no escape.",
            "accent": ACCENT,
            "side": PURPLE,
            "is_draw": False,
        }
        screen.show(win, 12)
        screen.update(0.1, (0, 0))
        screen.draw(self.surface, (0, 0))
        self.assertEqual(
            screen.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)),
            "play_again",
        )
        draw = {
            "title": "Draw!",
            "subtitle": "An evenly matched battle.",
            "detail": "60 full moves passed without a capture or soldier move.",
            "accent": ACCENT,
            "side": None,
            "is_draw": True,
        }
        screen.show(draw, 120)
        screen.update(0.1, (0, 0))
        screen.draw(self.surface, (0, 0))
        self.assertEqual(
            screen.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)),
            "menu",
        )

    def test_scanlines_match_window_size(self):
        lines = make_scanlines((WIDTH, HEIGHT))
        self.assertEqual(lines.get_size(), (WIDTH, HEIGHT))


if __name__ == "__main__":
    unittest.main()
