import unittest

import pygame

from xiangqi.board import Board
from xiangqi.constants import (
    CHARIOT, COLS, GENERAL, GREEN, PURPLE, ROWS, SOLDIER, WIDTH, HEIGHT,
)
from xiangqi.game import DRAW_HALFMOVE_LIMIT, Game, square_name


def empty_grid():
    return [[0] * COLS for _ in range(ROWS)]


class TestGame(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.font.init()

    def setUp(self):
        self.surface = pygame.Surface((WIDTH, HEIGHT))
        self.game = Game(self.surface)

    def _setup(self, pieces, turn=PURPLE):
        grid = empty_grid()
        for side, kind, row, col in pieces:
            grid[row][col] = side * kind
        self.game.board = Board(grid)
        self.game.turn = turn
        self.game.selected = None
        self.game.valid_moves = {}
        self.game.history = []
        self.game.snapshots = []
        self.game.last_move = None
        self.game.halfmove_clock = 0
        self.game.move_anim = None
        self.game.particles.clear()
        self.game.shockwaves.clear()
        self.game.floating_texts.clear()

    def test_move_switches_turn_records_history_and_undo_restores(self):
        piece = self.game.board.grid[9][0]
        self.assertEqual(piece, PURPLE * CHARIOT)
        self.assertTrue(self.game.select(9, 0))
        self.assertEqual(self.game.selected, (9, 0))
        self.assertIn((8, 0), self.game.valid_moves)
        self.assertTrue(self.game.select(8, 0))
        self.assertEqual(self.game.turn, GREEN)
        self.assertEqual(self.game.board.grid[8][0], piece)
        self.assertEqual(self.game.board.grid[9][0], 0)
        self.assertEqual(len(self.game.history), 1)
        entry = self.game.history[0]
        self.assertEqual(entry["text"], "a0–a1")
        self.assertEqual(entry["side"], PURPLE)
        self.assertFalse(entry["capture"])
        self.assertEqual(self.game.halfmove_clock, 1)
        # Board input is locked until the slide animation finishes.
        self.assertFalse(self.game.select(3, 0))
        self.game.update_effects(0.5)
        self.assertFalse(self.game.is_animating())
        self.assertTrue(self.game.undo())
        self.assertEqual(self.game.turn, PURPLE)
        self.assertEqual(self.game.history, [])
        self.assertEqual(self.game.board.grid[9][0], piece)
        self.assertEqual(self.game.board.grid[8][0], 0)
        self.assertEqual(self.game.halfmove_clock, 0)

    def test_selection_rules(self):
        # Opponent pieces cannot be selected on Purple's turn.
        self.assertFalse(self.game.select(0, 0))
        self.assertIsNone(self.game.selected)
        self.assertTrue(self.game.select(9, 0))
        self.assertFalse(self.game.select(5, 5))  # not a legal destination
        self.assertIsNone(self.game.selected)
        self.assertEqual(self.game.turn, PURPLE)
        self.assertEqual(self.game.history, [])
        # Clicking another own piece switches the selection.
        self.assertTrue(self.game.select(9, 0))
        self.assertTrue(self.game.select(9, 1))
        self.assertEqual(self.game.selected, (9, 1))

    def test_check_is_recorded_in_history(self):
        self._setup([
            (PURPLE, GENERAL, 9, 4),
            (GREEN, GENERAL, 0, 3),
            (PURPLE, CHARIOT, 5, 7),
        ])
        self.assertTrue(self.game.select(5, 7))
        self.assertIn((0, 7), self.game.valid_moves)
        self.assertTrue(self.game.select(0, 7))
        self.assertEqual(self.game.turn, GREEN)
        self.assertTrue(self.game.history[0]["check"])
        self.assertEqual(self.game.history[0]["text"], "h4–h9+")
        self.assertTrue(self.game.board.in_check(GREEN))
        self.assertIsNone(self.game.result())  # Green can still escape

    def test_checkmate_move_ends_game(self):
        self._setup([
            (PURPLE, GENERAL, 9, 4),
            (GREEN, GENERAL, 0, 4),
            (PURPLE, CHARIOT, 5, 4),
            (PURPLE, CHARIOT, 2, 3),
            (PURPLE, CHARIOT, 2, 5),
        ])
        self.assertIsNone(self.game.result())
        self.assertTrue(self.game.select(5, 4))
        self.assertIn((1, 4), self.game.valid_moves)
        self.assertTrue(self.game.select(1, 4))
        self.assertEqual(self.game.turn, GREEN)
        self.assertEqual(self.game.history[0]["text"], "e4–e8+")
        result = self.game.result()
        self.assertIsNotNone(result)
        self.assertEqual(result["title"], "Purple Wins!")
        self.assertEqual(result["subtitle"], "Checkmate!")
        self.assertEqual(result["reason"], "checkmate")
        self.assertEqual(result["side"], PURPLE)
        self.assertFalse(result["is_draw"])

    def test_stalemate_is_a_loss(self):
        self._setup(
            [
                (PURPLE, GENERAL, 9, 3),
                (GREEN, GENERAL, 0, 4),
                (PURPLE, CHARIOT, 1, 3),
                (PURPLE, CHARIOT, 1, 5),
            ],
            turn=GREEN,
        )
        self.assertFalse(self.game.board.in_check(GREEN))
        result = self.game.result()
        self.assertIsNotNone(result)
        self.assertEqual(result["title"], "Purple Wins!")
        self.assertEqual(result["subtitle"], "Stalemate — no legal moves.")
        self.assertEqual(result["reason"], "stalemate")
        self.assertFalse(result["is_draw"])

    def test_missing_general_ends_game(self):
        self._setup([
            (PURPLE, GENERAL, 9, 4),
            (GREEN, GENERAL, 0, 3),
        ])
        self.game.board.place(0, 3, 0)
        result = self.game.result()
        self.assertIsNotNone(result)
        self.assertEqual(result["title"], "Purple Wins!")
        self.assertEqual(result["subtitle"], "General captured!")
        self.assertEqual(result["reason"], "capture")

    def test_halfmove_clock_draw(self):
        self.game.halfmove_clock = DRAW_HALFMOVE_LIMIT
        result = self.game.result()
        self.assertIsNotNone(result)
        self.assertTrue(result["is_draw"])
        self.assertEqual(result["title"], "Draw!")
        self.assertEqual(result["reason"], "draw")
        self.assertIsNone(result["side"])

    def test_soldier_move_resets_halfmove_clock(self):
        self.game.halfmove_clock = 9
        self.assertTrue(self.game.select(6, 0))
        self.assertTrue(self.game.select(5, 0))
        self.assertEqual(self.game.halfmove_clock, 0)
        self.assertEqual(self.game.history[0]["text"], "a3–a4")

    def test_capture_updates_board_history_counts_clock_and_undo(self):
        self._setup([
            (PURPLE, GENERAL, 9, 4),
            (GREEN, GENERAL, 0, 5),
            (PURPLE, CHARIOT, 5, 0),
            (GREEN, SOLDIER, 5, 3),
        ])
        self.game.halfmove_clock = 5
        self.assertTrue(self.game.select(5, 0))
        self.assertIn((5, 3), self.game.valid_moves)
        self.assertNotEqual(self.game.valid_moves[(5, 3)], 0)
        self.assertTrue(self.game.select(5, 3))
        self.assertEqual(self.game.board.grid[5][3], PURPLE * CHARIOT)
        self.assertEqual(self.game.board.grid[5][0], 0)
        self.assertEqual(self.game.board.piece_count(GREEN), 1)
        self.assertEqual(self.game.board.piece_count(PURPLE), 2)
        self.assertEqual(self.game.halfmove_clock, 0)
        entry = self.game.history[0]
        self.assertTrue(entry["capture"])
        self.assertEqual(entry["text"], "a4×d4")
        self.assertFalse(entry["check"])
        self.assertEqual(len(self.game.snapshots), 1)
        # Let the capture animation finish, then rewind everything.
        self.game.update_effects(0.5)
        self.assertTrue(self.game.undo())
        self.assertEqual(self.game.halfmove_clock, 5)
        self.assertEqual(self.game.board.grid[5][3], GREEN * SOLDIER)
        self.assertEqual(self.game.board.grid[5][0], PURPLE * CHARIOT)
        self.assertEqual(self.game.board.piece_count(GREEN), 2)
        self.assertEqual(self.game.history, [])

    def test_ai_move_applies_legal_move_and_rejects_illegal(self):
        piece = self.game.board.grid[9][0]
        self.assertFalse(self.game.ai_move((9, 0, 8, 1)))
        self.assertEqual(self.game.turn, PURPLE)
        self.assertEqual(len(self.game.history), 0)
        self.assertTrue(self.game.ai_move((9, 0, 8, 0)))
        self.assertEqual(self.game.board.grid[8][0], piece)
        self.assertEqual(self.game.board.grid[9][0], 0)
        self.assertEqual(self.game.turn, GREEN)
        self.assertEqual(self.game.history[0]["text"], "a0–a1")
        self.assertIsNotNone(self.game.move_anim)

    def test_reset_starts_fresh_with_purple_to_move(self):
        self.game.select(9, 0)
        self.game.select(8, 0)
        self.game.update_effects(0.5)
        self.game.reset()
        self.assertEqual(self.game.turn, PURPLE)
        self.assertEqual(self.game.history, [])
        self.assertEqual(self.game.snapshots, [])
        self.assertEqual(self.game.board.grid[9][0], PURPLE * CHARIOT)
        self.assertEqual(self.game.board.piece_count(PURPLE), 16)
        self.assertEqual(self.game.board.piece_count(GREEN), 16)

    def test_coordinate_helpers(self):
        self.assertEqual(square_name(9, 4), "e0")
        self.assertEqual(square_name(0, 4), "e9")
        self.assertEqual(square_name(6, 0), "a3")
        from xiangqi.constants import board_point, pixel_to_board
        self.assertEqual(pixel_to_board(*board_point(4, 6)), (4, 6))
        self.assertEqual(pixel_to_board(*board_point(9, 0)), (9, 0))
        self.assertIsNone(pixel_to_board(0, 0))  # header

    def test_draw_smoke(self):
        self.game.draw(self.surface, (100, 100))
        self.game.select(7, 1)
        self.game.draw(self.surface, (100, 100))
        result = self.game.result()
        self.assertIsNone(result)

    def test_green_bottom_orientation_rotates_board_and_input(self):
        from xiangqi.constants import board_point
        game = Game(self.surface, bottom_side=GREEN)
        # Green's home rank is logical row 0; it should appear on screen at the bottom.
        self.assertEqual(game.screen_point(0, 0), board_point(ROWS - 1, COLS - 1))
        self.assertEqual(game.screen_point(9, 4), board_point(0, 4))
        for row in range(ROWS):
            for col in range(COLS):
                x, y = game.screen_point(row, col)
                self.assertEqual(game.cell_at(x, y), (row, col))
        self.assertIsNone(game.cell_at(0, 0))
        # Logical game logic is unchanged by the display orientation.
        self.assertTrue(game.select(9, 0))
        self.assertTrue(game.select(8, 0))
        game.update_effects(1.0)
        game.draw(self.surface, game.screen_point(0, 0))
        self.assertEqual(game.board.grid[8][0], PURPLE * CHARIOT)


if __name__ == "__main__":
    unittest.main()
