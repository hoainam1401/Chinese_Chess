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
            self.assertEqual(app.game.bottom_side, PURPLE)
            app.start_game("cpu", 2, GREEN)
            self.assertEqual(app.game.bottom_side, GREEN)
            self._wait_for_ai(app)
            self.assertEqual(app.game.turn, GREEN)
            self.assertEqual(len(app.game.history), 1)
            self.assertEqual(app.ai_side, PURPLE)
            app.game.update_effects(1.0)
            x, y = app.game.screen_point(0, 0)
            app._process_playing([pygame.event.Event(
                pygame.MOUSEBUTTONDOWN, button=1, pos=(x, y))])
            self.assertEqual(app.game.selected, (0, 0))
            app.start_game("pvp", 2, GREEN)
            self.assertEqual(app.game.bottom_side, PURPLE)
            app._go_menu()
            self.assertEqual(app.state, "menu")
            self.assertIsNone(app.game)
        finally:
            app._cancel_ai()

    def test_run_loop_can_restart_in_same_process(self):
        # Regression: cached Font objects survived pygame.quit(); a second
        # Application in the same process then crashed SDL_ttf/HarfBuzz in
        # font_render (FT_Get_Char_Index segfault). Run in a subprocess so a
        # regression fails the test instead of killing the test runner.
        import os
        import subprocess
        import sys
        import textwrap
        code = textwrap.dedent("""
            import os, sys
            os.environ["SDL_VIDEODRIVER"] = "dummy"
            os.environ["SDL_AUDIODRIVER"] = "dummy"
            import pygame
            import main
            from xiangqi.constants import board_point
            app = main.Application()
            pygame.time.set_timer(pygame.QUIT, 150)
            app.run()
            app = main.Application("cpu", 2, 1)
            pygame.time.set_timer(pygame.QUIT, 600)
            def click_at(r, c):
                x, y = board_point(r, c)
                pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(x, y)))
            state = {"n": 0}
            orig_get = pygame.event.get
            def patched_get():
                out = []
                for e in orig_get():
                    if e.type == pygame.USEREVENT + 1:
                        state["n"] += 1
                        if state["n"] == 1:
                            click_at(7, 1)
                        elif state["n"] == 2:
                            click_at(7, 4)
                    else:
                        out.append(e)
                return out
            pygame.time.set_timer(pygame.USEREVENT + 1, 120)
            pygame.event.get = patched_get
            app.run()
            print("restart-ok")
        """)
        result = subprocess.run(
            [sys.executable, "-u", "-c", code], cwd=os.getcwd(),
            capture_output=True, text=True, timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stderr[-2000:])
        self.assertIn("restart-ok", result.stdout)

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
