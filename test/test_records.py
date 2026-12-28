import json
import os
import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from main import Application
from xiangqi import records
from xiangqi.constants import HEIGHT, PURPLE, WIDTH
from xiangqi.game import Game
from xiangqi.ui import ResultScreen


def play_moves(game, moves):
    for move in moves:
        assert game.ai_move(move), move
        game.update_effects(1.0)


class TestRecords(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.font.init()

    def setUp(self):
        self.surface = pygame.Surface((WIDTH, HEIGHT))
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_save_load_list_roundtrip_and_corrupt_files(self):
        game = Game(self.surface)
        play_moves(game, [(7, 1, 7, 4), (3, 4, 4, 4)])
        result = {"title": "Draw!", "subtitle": "Test", "detail": "Test", "reason": "draw",
                  "side": None, "is_draw": True, "accent": (1, 2, 3)}
        record = records.build_record(game, "cpu", 3, PURPLE, result)
        self.assertEqual(len(record["moves"]), 2)
        self.assertEqual(record["moves"][0]["move"], [7, 1, 7, 4])
        self.assertEqual(record["moves"][1]["text"], "e6–e5")
        path = records.save_game(record, self.dir)
        self.assertTrue(path.exists())
        (self.dir / "game_corrupt.json").write_text("{not json", encoding="utf-8")
        (self.dir / "game_bad.json").write_text(json.dumps({"version": 99}), encoding="utf-8")
        loaded = records.load_game(path)
        self.assertEqual(loaded["moves"], record["moves"])
        self.assertEqual(loaded["final_grid"], record["final_grid"])
        listed = records.list_games(self.dir)
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0]["result"]["title"], "Draw!")
        self.assertEqual(listed[0]["_path"], str(path))
        with self.assertRaises(ValueError):
            records.load_game(self.dir / "game_bad.json")

    def test_saved_moves_replay_to_same_final_grid(self):
        rng = random.Random(2026)
        for _ in range(3):
            game = Game(self.surface)
            for _ in range(14):
                legal = game.board.legal_moves(game.turn)
                if not legal:
                    break
                self.assertTrue(game.ai_move(rng.choice(legal)))
                game.update_effects(1.0)
            result = {"title": "Draw!", "subtitle": "x", "detail": "x", "reason": "draw",
                      "side": None, "is_draw": True, "accent": (0, 0, 0)}
            path = records.save_game(records.build_record(game, "pvp", 3, PURPLE, result), self.dir)
            loaded = records.load_game(path)
            replay = Game(self.surface)
            for entry in loaded["moves"]:
                self.assertTrue(replay.ai_move(tuple(entry["move"])))
                replay.update_effects(1.0)
            self.assertEqual(replay.board.grid, loaded["final_grid"])
            self.assertEqual([e["text"] for e in replay.history], [e["text"] for e in loaded["moves"]])

    def test_result_screen_save_button(self):
        screen = ResultScreen()
        win = {"title": "Purple Wins!", "subtitle": "Checkmate!", "detail": "x",
               "accent": (190, 120, 255), "side": PURPLE, "is_draw": False, "reason": "checkmate"}
        screen.show(win, 12)
        self.assertTrue(screen.save_button.enabled)
        click = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=screen.save_button.rect.center)
        self.assertEqual(screen.handle_event(click), "save")
        self.assertEqual(screen.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_s, mod=0)), "save")
        screen.mark_saved("Saved: game_x.json")
        self.assertFalse(screen.save_button.enabled)
        self.assertEqual(screen.save_button.label, "Saved ✓")
        self.assertIsNone(screen.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_s, mod=0)))
        screen.show(win, 12)
        self.assertTrue(screen.save_button.enabled)
        self.assertEqual(screen.save_status, "")

    def test_application_save_browse_and_replay_flow(self):
        with patch.object(records, "SAVES_DIR", self.dir):
            app = Application()
            try:
                app.start_game("pvp", 3, PURPLE)
                play_moves(app.game, [(7, 1, 7, 4), (3, 4, 4, 4)])
                result = {"title": "Purple Wins!", "subtitle": "Checkmate!", "detail": "Test",
                          "accent": (190, 120, 255), "side": PURPLE, "is_draw": False,
                          "reason": "checkmate"}
                app._finish_game(result)
                self.assertEqual(app.state, "game_over")
                app._process_game_over([pygame.event.Event(
                    pygame.MOUSEBUTTONDOWN, button=1, pos=app.result_screen.save_button.rect.center)])
                self.assertEqual(len(list(self.dir.glob("game_*.json"))), 1)
                self.assertTrue(app.result_screen.save_status[0].startswith("Saved:"))
                self.assertFalse(app.result_screen.save_button.enabled)
                saved = records.list_games(self.dir)[0]
                self.assertEqual(len(saved["moves"]), 2)

                app._process_game_over([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0)])
                self.assertEqual(app.state, "menu")
                app._process_menu([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_g, mod=0)])
                self.assertEqual(app.state, "saved")
                self.assertEqual(len(app.saved_screen.records), 1)
                app._render((0, 0))
                app._process_saved([pygame.event.Event(
                    pygame.MOUSEBUTTONDOWN, button=1, pos=app.saved_screen.row_rect(0).center)])
                self.assertEqual(app.state, "replay")
                self.assertEqual(app.replay_step, 2)
                self.assertEqual(app.replay_game.board.grid, saved["final_grid"])
                app._render((0, 0))

                app._process_replay([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LEFT, mod=0)])
                self.assertEqual(app.replay_step, 1)
                app._process_replay([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_HOME, mod=0)])
                self.assertEqual(app.replay_step, 0)
                self.assertEqual(app.replay_game.board.grid, Game(self.surface).board.grid)
                app._render((0, 0))
                app._process_replay([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_END, mod=0)])
                self.assertEqual(app.replay_step, 2)
                app._process_replay([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0)])
                self.assertEqual(app.state, "saved")
                app._process_saved([pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0)])
                self.assertEqual(app.state, "menu")
                app.menu.update(0.01, (0, 0))
                app._process_menu([pygame.event.Event(
                    pygame.MOUSEBUTTONDOWN, button=1, pos=app.menu.saved_button.rect.center)])
                self.assertEqual(app.state, "saved")
            finally:
                app._cancel_ai()


if __name__ == "__main__":
    unittest.main()
