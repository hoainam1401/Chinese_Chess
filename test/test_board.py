import unittest

from xiangqi.board import Board, PIECE_VALUES
from xiangqi.constants import (
    ADVISOR, CANNON, CHARIOT, COLS, ELEPHANT, GENERAL, GREEN, HORSE, PURPLE,
    ROWS, SOLDIER,
)


def empty_board():
    return Board([[0] * COLS for _ in range(ROWS)])


def board_with_generals(purple=(9, 4), green=(0, 3)):
    board = empty_board()
    if purple is not None:
        board.place(purple[0], purple[1], PURPLE * GENERAL)
    if green is not None:
        board.place(green[0], green[1], GREEN * GENERAL)
    return board


class TestBoard(unittest.TestCase):
    def test_initial_setup(self):
        board = Board()
        self.assertEqual(board.piece_count(PURPLE), 16)
        self.assertEqual(board.piece_count(GREEN), 16)
        self.assertEqual(board.general_pos(PURPLE), (9, 4))
        self.assertEqual(board.general_pos(GREEN), (0, 4))
        self.assertEqual(board.grid[9][4], PURPLE * GENERAL)
        self.assertEqual(board.grid[0][4], GREEN * GENERAL)
        self.assertEqual(board.grid[9][0], PURPLE * CHARIOT)
        self.assertEqual(board.grid[0][8], GREEN * CHARIOT)
        self.assertEqual(board.grid[7][1], PURPLE * CANNON)
        self.assertEqual(board.grid[2][7], GREEN * CANNON)
        self.assertEqual(board.grid[6][4], PURPLE * SOLDIER)
        self.assertEqual(board.grid[3][0], GREEN * SOLDIER)
        # The river rows start empty.
        for row in (4, 5):
            self.assertTrue(all(code == 0 for code in board.grid[row]))

    def test_initial_position_is_balanced(self):
        board = Board()
        self.assertEqual(board.evaluate(), 0)
        self.assertFalse(board.in_check(PURPLE))
        self.assertFalse(board.in_check(GREEN))
        self.assertEqual(len(board.legal_moves(PURPLE)), len(board.legal_moves(GREEN)))
        self.assertTrue(board.has_legal_moves(PURPLE))
        self.assertTrue(board.has_legal_moves(GREEN))

    def test_chariot_slides_and_captures(self):
        board = empty_board()
        board.place(5, 4, PURPLE * CHARIOT)
        board.place(5, 7, GREEN * SOLDIER)
        board.place(2, 4, PURPLE * SOLDIER)
        dests = set(board.pseudo_destinations(5, 4))
        expected = {
            (5, 3), (5, 2), (5, 1), (5, 0),
            (5, 5), (5, 6), (5, 7),
            (6, 4), (7, 4), (8, 4), (9, 4),
            (4, 4), (3, 4),
        }
        self.assertEqual(dests, expected)

    def test_horse_moves_and_leg_blocking(self):
        board = empty_board()
        board.place(5, 4, PURPLE * HORSE)
        dests = set(board.pseudo_destinations(5, 4))
        self.assertEqual(
            dests,
            {
                (3, 3), (3, 5), (4, 2), (4, 6),
                (6, 2), (6, 6), (7, 3), (7, 5),
            },
        )
        # Blocking the leg (4, 4) removes the two upward jumps.
        board.place(4, 4, PURPLE * SOLDIER)
        # An enemy piece on a destination is still captureable.
        board.place(7, 5, GREEN * SOLDIER)
        dests = set(board.pseudo_destinations(5, 4))
        self.assertEqual(
            dests,
            {(4, 2), (4, 6), (6, 2), (6, 6), (7, 3), (7, 5)},
        )

    def test_elephant_moves_eye_blocking_and_river(self):
        board = empty_board()
        board.place(9, 2, PURPLE * ELEPHANT)
        self.assertEqual(set(board.pseudo_destinations(9, 2)), {(7, 0), (7, 4)})
        board.place(8, 1, PURPLE * SOLDIER)  # blocks the eye to (7, 0)
        self.assertEqual(set(board.pseudo_destinations(9, 2)), {(7, 4)})

        # Elephants may not cross the river.
        board = empty_board()
        board.place(5, 2, PURPLE * ELEPHANT)
        self.assertEqual(set(board.pseudo_destinations(5, 2)), {(7, 0), (7, 4)})
        board = empty_board()
        board.place(4, 2, GREEN * ELEPHANT)
        self.assertEqual(set(board.pseudo_destinations(4, 2)), {(2, 0), (2, 4)})

    def test_advisor_and_general_stay_in_palace(self):
        board = empty_board()
        board.place(8, 4, PURPLE * ADVISOR)
        self.assertEqual(
            set(board.pseudo_destinations(8, 4)),
            {(9, 3), (9, 5), (7, 3), (7, 5)},
        )
        board = empty_board()
        board.place(9, 4, PURPLE * GENERAL)
        self.assertEqual(
            set(board.pseudo_destinations(9, 4)), {(8, 4), (9, 3), (9, 5)}
        )
        # A general in the middle of the palace cannot leave it.
        board = empty_board()
        board.place(7, 4, PURPLE * GENERAL)
        self.assertEqual(
            set(board.pseudo_destinations(7, 4)), {(8, 4), (7, 3), (7, 5)}
        )

    def test_flying_general(self):
        board = board_with_generals(purple=(9, 4), green=(0, 4))
        self.assertTrue(board.in_check(PURPLE))
        self.assertTrue(board.in_check(GREEN))
        self.assertIn((0, 4), board.pseudo_destinations(9, 4))
        # Any piece blocks the flying-general line; use a soldier so it does
        # not itself give check to the Green general.
        board.place(5, 4, PURPLE * SOLDIER)
        self.assertFalse(board.in_check(PURPLE))
        self.assertFalse(board.in_check(GREEN))
        self.assertNotIn((0, 4), board.pseudo_destinations(9, 4))

    def test_cannon_moves_and_screens(self):
        board = empty_board()
        board.place(7, 4, PURPLE * CANNON)
        board.place(4, 4, GREEN * SOLDIER)  # screen
        board.place(1, 4, GREEN * CHARIOT)  # target behind screen
        dests = set(board.pseudo_destinations(7, 4))
        horizontal = {(7, c) for c in range(COLS) if c != 4}
        self.assertEqual(
            dests,
            {(6, 4), (5, 4), (1, 4), (8, 4), (9, 4)} | horizontal,
        )
        self.assertNotIn((4, 4), dests)
        self.assertNotIn((3, 4), dests)

        # Without a screen the cannon cannot capture the first piece.
        no_screen = empty_board()
        no_screen.place(7, 4, PURPLE * CANNON)
        no_screen.place(1, 4, GREEN * CHARIOT)
        dests = set(no_screen.pseudo_destinations(7, 4))
        self.assertEqual(
            dests,
            {(6, 4), (5, 4), (4, 4), (3, 4), (2, 4), (8, 4), (9, 4)}
            | horizontal,
        )

        # Two screens also block the capture.
        board.place(3, 4, GREEN * SOLDIER)
        self.assertNotIn((1, 4), set(board.pseudo_destinations(7, 4)))

    def test_soldier_movement_and_river(self):
        board = empty_board()
        board.place(6, 4, PURPLE * SOLDIER)
        self.assertEqual(set(board.pseudo_destinations(6, 4)), {(5, 4)})
        board = empty_board()
        board.place(4, 4, PURPLE * SOLDIER)
        self.assertEqual(
            set(board.pseudo_destinations(4, 4)), {(3, 4), (4, 3), (4, 5)}
        )
        board = empty_board()
        board.place(0, 4, PURPLE * SOLDIER)  # last rank: sideways only
        self.assertEqual(set(board.pseudo_destinations(0, 4)), {(0, 3), (0, 5)})

        board = empty_board()
        board.place(3, 4, GREEN * SOLDIER)
        self.assertEqual(set(board.pseudo_destinations(3, 4)), {(4, 4)})
        board = empty_board()
        board.place(5, 4, GREEN * SOLDIER)
        self.assertEqual(
            set(board.pseudo_destinations(5, 4)), {(6, 4), (5, 3), (5, 5)}
        )

    def test_legal_moves_filter_self_check(self):
        # A pinned chariot may only move along the pin line (or capture the
        # attacker); stepping sideways would expose the general.
        board = board_with_generals(purple=(9, 4), green=(0, 3))
        board.place(8, 4, PURPLE * CHARIOT)
        board.place(4, 4, GREEN * CHARIOT)
        legal = set(board.legal_destinations(8, 4))
        self.assertEqual(legal, {(7, 4), (6, 4), (5, 4), (4, 4)})
        self.assertFalse(board.in_check(PURPLE))

        # The general cannot step onto an attacked square.
        board = board_with_generals(purple=(9, 4), green=(0, 3))
        board.place(5, 3, GREEN * CHARIOT)
        legal = set(board.legal_destinations(9, 4))
        self.assertEqual(legal, {(8, 4), (9, 5)})

    def test_check_detection_by_piece_type(self):
        # Chariot on the general's file and rank.
        board = board_with_generals()
        board.place(5, 4, GREEN * CHARIOT)
        self.assertTrue(board.in_check(PURPLE))
        board.place(5, 4, 0)
        board.place(9, 0, GREEN * CHARIOT)
        self.assertTrue(board.in_check(PURPLE))

        # Cannon needs exactly one screen.
        board = board_with_generals()
        board.place(6, 4, GREEN * CANNON)
        self.assertFalse(board.in_check(PURPLE))
        board.place(7, 4, PURPLE * SOLDIER)
        self.assertTrue(board.in_check(PURPLE))
        board.place(8, 4, PURPLE * SOLDIER)
        self.assertFalse(board.in_check(PURPLE))

        # Horse attack can be blocked at the leg.
        board = board_with_generals()
        board.place(7, 3, GREEN * HORSE)
        self.assertTrue(board.in_check(PURPLE))
        board.place(8, 3, PURPLE * SOLDIER)
        self.assertFalse(board.in_check(PURPLE))

        # Soldier attacks forward, and sideways after crossing the river.
        board = board_with_generals()
        board.place(8, 4, GREEN * SOLDIER)
        self.assertTrue(board.in_check(PURPLE))
        board.place(8, 4, 0)
        board.place(9, 3, GREEN * SOLDIER)
        self.assertTrue(board.in_check(PURPLE))
        board.place(9, 3, 0)
        board.place(8, 3, GREEN * SOLDIER)
        self.assertFalse(board.in_check(PURPLE))

    def test_checkmate_position(self):
        board = board_with_generals(purple=(9, 4), green=(0, 4))
        board.place(1, 4, PURPLE * CHARIOT)
        board.place(2, 3, PURPLE * CHARIOT)
        board.place(2, 5, PURPLE * CHARIOT)
        self.assertTrue(board.in_check(GREEN))
        self.assertFalse(board.has_legal_moves(GREEN))
        self.assertEqual(board.legal_moves(GREEN), [])

    def test_stalemate_position(self):
        board = board_with_generals(purple=(9, 3), green=(0, 4))
        board.place(1, 3, PURPLE * CHARIOT)
        board.place(1, 5, PURPLE * CHARIOT)
        self.assertFalse(board.in_check(GREEN))
        self.assertFalse(board.has_legal_moves(GREEN))

    def test_evaluation(self):
        board = board_with_generals()
        self.assertEqual(board.evaluate(), 0)
        board.place(5, 4, PURPLE * CHARIOT)
        purple_score = board.evaluate()
        self.assertGreater(purple_score, 0)
        self.assertGreaterEqual(purple_score, PIECE_VALUES[CHARIOT])
        board.place(5, 4, 0)
        board.place(4, 4, GREEN * CHARIOT)
        self.assertLess(board.evaluate(), 0)

    def test_push_pop_and_clone_restore_state(self):
        board = Board()
        before = [row[:] for row in board.grid]
        generals_before = dict(board._generals)
        move = board.legal_moves(PURPLE)[0]
        captured = board.push(move, PURPLE)
        self.assertIsNotNone(captured)
        self.assertEqual(board.grid[move[0]][move[1]], 0)
        board.pop(move, captured)
        self.assertEqual(board.grid, before)
        self.assertEqual(board._generals, generals_before)

        clone = board.clone()
        clone.place(5, 5, PURPLE * CHARIOT)
        self.assertEqual(clone.grid[5][5], PURPLE * CHARIOT)
        self.assertEqual(board.grid[5][5], 0)

    def test_push_returns_none_for_illegal_move(self):
        board = board_with_generals(purple=(9, 4), green=(0, 3))
        board.place(8, 4, PURPLE * CHARIOT)
        board.place(4, 4, GREEN * CHARIOT)
        before = [row[:] for row in board.grid]
        self.assertIsNone(board.push((8, 4, 8, 3), PURPLE))
        self.assertEqual(board.grid, before)


if __name__ == "__main__":
    unittest.main()
