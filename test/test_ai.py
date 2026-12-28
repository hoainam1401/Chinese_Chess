import unittest

from minimax.algorithm import MATE, find_best_move, minimax, order_moves
from xiangqi.board import Board
from xiangqi.constants import (
    CHARIOT, COLS, GENERAL, GREEN, PURPLE, ROWS, SOLDIER,
)


def empty_board():
    return Board([[0] * COLS for _ in range(ROWS)])


def position(pieces, turn=None):
    board = empty_board()
    for side, kind, row, col in pieces:
        board.place(row, col, side * kind)
    return board


class TestMinimaxAlgorithm(unittest.TestCase):
    def test_depth_zero_returns_static_evaluation(self):
        board = position([
            (PURPLE, GENERAL, 9, 4),
            (GREEN, GENERAL, 0, 3),
            (PURPLE, CHARIOT, 5, 0),
        ])
        score, move = minimax(board, 0, float("-inf"), float("inf"), PURPLE)
        self.assertEqual(score, board.evaluate())
        self.assertIsNone(move)

    def test_order_moves_captures_first(self):
        board = position([
            (PURPLE, GENERAL, 9, 4),
            (GREEN, GENERAL, 0, 3),
            (PURPLE, CHARIOT, 5, 0),
            (GREEN, SOLDIER, 5, 3),
        ])
        moves = order_moves(board, board.pseudo_moves(PURPLE))
        self.assertEqual(moves[0], (5, 0, 5, 3))

    def test_ai_captures_hanging_chariot(self):
        board = position([
            (PURPLE, GENERAL, 9, 3),
            (GREEN, GENERAL, 0, 5),
            (PURPLE, CHARIOT, 5, 0),
            (GREEN, CHARIOT, 5, 4),
        ])
        score, move = find_best_move(board, PURPLE, 2)
        self.assertEqual(move, (5, 0, 5, 4))
        self.assertGreater(score, 0)

    def test_ai_finds_mate_in_one(self):
        board = position([
            (PURPLE, GENERAL, 9, 4),
            (GREEN, GENERAL, 0, 4),
            (PURPLE, CHARIOT, 5, 4),
            (PURPLE, CHARIOT, 2, 3),
            (PURPLE, CHARIOT, 2, 5),
        ])
        score, move = find_best_move(board, PURPLE, 2)
        self.assertIsNotNone(move)
        self.assertGreater(score, 50_000)
        board.make_move(move)
        self.assertTrue(board.in_check(GREEN))
        self.assertFalse(board.has_legal_moves(GREEN))

    def test_ai_escapes_check_with_only_legal_move(self):
        # The general is checked by the chariot; (9, 3) is illegal because it
        # would face the Green general, so (9, 5) is the only escape.
        board = position([
            (PURPLE, GENERAL, 9, 4),
            (GREEN, GENERAL, 0, 3),
            (GREEN, CHARIOT, 5, 4),
        ])
        self.assertTrue(board.in_check(PURPLE))
        self.assertEqual(board.legal_moves(PURPLE), [(9, 4, 9, 5)])
        _, move = find_best_move(board, PURPLE, 2)
        self.assertEqual(move, (9, 4, 9, 5))

    def test_search_returns_legal_move_and_restores_board(self):
        board = Board()
        before = [row[:] for row in board.grid]
        legal = board.legal_moves(PURPLE)
        score, move = find_best_move(board, PURPLE, 2)
        self.assertIn(move, legal)
        self.assertIsInstance(score, (int, float))
        self.assertEqual(board.grid, before)

        green_move = find_best_move(board, GREEN, 2)[1]
        self.assertIn(green_move, board.legal_moves(GREEN))

    def test_checkmate_score_is_near_mate_value(self):
        board = position([
            (PURPLE, GENERAL, 9, 3),
            (GREEN, GENERAL, 0, 4),
            (PURPLE, CHARIOT, 1, 3),
            (PURPLE, CHARIOT, 1, 5),
        ])
        # Green to move has no legal moves (stalemate) -> Purple wins.
        score, move = minimax(board, 2, float("-inf"), float("inf"), GREEN)
        self.assertIsNone(move)
        self.assertEqual(score, MATE)


if __name__ == "__main__":
    unittest.main()
