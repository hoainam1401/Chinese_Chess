import os
import time
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from main import Application
from xiangqi.constants import GREEN, PURPLE


class TestApplication(unittest.TestCase):
    def _wait_for_ai(self, app, max_seconds=5.0):
        deadline = time.time() + max_seconds
        while app.game.turn == app.ai_side and time.time() < deadline:
            app._update_ai()
            app.game.update_effects(0.1)
            time.sleep(0.01)

    def test_ai_replies_undo_and_ai_moves_first_as_purple(self):
        app = Application(start_mode="cpu", start_depth=2, start_side=PURPLE)
        try:
            self.assertTrue(app.game.select(7, 1))
            self.assertTrue(app.game.select(7, 4))
            app.game.update_effects(1.0)
            self._wait_for_ai(app)
            self.assertEqual(app.game.turn, PURPLE)
            self.assertEqual(len(app.game.history), 2)
            app._undo()
            self.assertEqual(app.game.turn, PURPLE)
            self.assertEqual(app.game.history, [])
            app.start_game("cpu", 2, GREEN)
            self._wait_for_ai(app)
            self.assertEqual(app.game.turn, GREEN)
            self.assertEqual(len(app.game.history), 1)
            self.assertEqual(app.ai_side, PURPLE)
            app._go_menu()
            self.assertEqual(app.state, "menu")
            self.assertIsNone(app.game)
        finally:
            app._cancel_ai()

    def test_game_over_flow_and_quit(self):
        app = Application()
        try:
            app.start_game("pvp", 3, PURPLE)
            app._finish_game({
                "title": "Purple Wins!", "subtitle": "Checkmate!", "detail": "x",
                "accent": (190, 120, 255), "side": PURPLE, "is_draw": False,
                "reason": "checkmate",
            })
            self.assertEqual(app.state, "game_over")
            app._process_game_over([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, mod=0)])
            self.assertEqual(app.state, "playing")
            self.assertEqual(app.game.turn, PURPLE)
            app._process_playing([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0)])
            self.assertEqual(app.state, "menu")
        finally:
            app._cancel_ai()


if __name__ == "__main__":
    unittest.main()
