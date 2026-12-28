"""Property tests, an independent rules oracle, and invariant checks.

No external property-testing library is required: cases are generated from
fixed seeds so failures are reproducible.
"""

import random
import re
import unittest

import pygame

from minimax.algorithm import INF, MATE, find_best_move, minimax
from xiangqi.board import Board
from xiangqi.constants import (
    ADVISOR, CANNON, CHARIOT, COLS, ELEPHANT, GENERAL, GREEN, HEADER_HEIGHT,
    HORSE, INK, PURPLE, ROWS, SOLDIER, WIDTH, HEIGHT, board_point,
    pixel_to_board,
)
from xiangqi.game import (
    DRAW_HALFMOVE_LIMIT, Game, _static_surfaces, square_name,
)
from xiangqi.ui import HUD, Menu, ResultScreen, _text_surface, font

ORTHO = ((-1, 0), (1, 0), (0, -1), (0, 1))
DIAG = ((-1, -1), (-1, 1), (1, -1), (1, 1))
HORSE_STEPS = ((-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1))
MOVE_RE = re.compile(r"^[a-i][0-9][–×][a-i][0-9]\+?$")


# ----------------------------------------------------------- oracle rules
def _inside(row, col):
    return 0 <= row < ROWS and 0 <= col < COLS


def _palace(row, col, side):
    return 3 <= col <= 5 and ((7 <= row <= 9) if side > 0 else (0 <= row <= 2))


def oracle_pseudo(grid, row, col):
    """Independent, unoptimized rule implementation for pseudo-legal moves."""
    code = grid[row][col]
    if code == 0:
        return set()
    side, kind = (1 if code > 0 else -1), abs(code)
    out = set()

    def can_land(r, c):
        target = grid[r][c]
        return target == 0 or (target > 0) != (side > 0)

    if kind == GENERAL:
        for dr, dc in ORTHO:
            r, c = row + dr, col + dc
            if _inside(r, c) and _palace(r, c, side) and can_land(r, c):
                out.add((r, c))
        for rr in range(ROWS):  # flying-general capture
            if grid[rr][col] == -side * GENERAL:
                lo, hi = sorted((row, rr))
                if all(grid[x][col] == 0 for x in range(lo + 1, hi)):
                    out.add((rr, col))
    elif kind == ADVISOR:
        for dr, dc in DIAG:
            r, c = row + dr, col + dc
            if _inside(r, c) and _palace(r, c, side) and can_land(r, c):
                out.add((r, c))
    elif kind == ELEPHANT:
        for dr, dc in DIAG:
            r, c = row + 2 * dr, col + 2 * dc
            if (_inside(r, c) and (r >= 5 if side > 0 else r <= 4)
                    and grid[row + dr][col + dc] == 0 and can_land(r, c)):
                out.add((r, c))
    elif kind == HORSE:
        for dr, dc in HORSE_STEPS:
            r, c = row + dr, col + dc
            if not _inside(r, c):
                continue
            leg = (row + dr // 2, col) if abs(dr) == 2 else (row, col + dc // 2)
            if grid[leg[0]][leg[1]] == 0 and can_land(r, c):
                out.add((r, c))
    elif kind == CHARIOT:
        for dr, dc in ORTHO:
            r, c = row + dr, col + dc
            while _inside(r, c):
                if grid[r][c] == 0:
                    out.add((r, c))
                else:
                    if (grid[r][c] > 0) != (side > 0):
                        out.add((r, c))
                    break
                r, c = r + dr, c + dc
    elif kind == CANNON:
        for dr, dc in ORTHO:
            r, c = row + dr, col + dc
            screen = False
            while _inside(r, c):
                if grid[r][c] == 0:
                    if not screen:
                        out.add((r, c))
                elif not screen:
                    screen = True
                else:
                    if (grid[r][c] > 0) != (side > 0):
                        out.add((r, c))
                    break
                r, c = r + dr, c + dc
    elif kind == SOLDIER:
        r = row + (-1 if side > 0 else 1)
        if _inside(r, col) and can_land(r, col):
            out.add((r, col))
        if (row <= 4) if side > 0 else (row >= 5):
            for c in (col - 1, col + 1):
                if _inside(row, c) and can_land(row, c):
                    out.add((row, c))
    return out


def oracle_all_moves(grid, side):
    moves = set()
    for r in range(ROWS):
        for c in range(COLS):
            if grid[r][c] * side > 0:
                for tr, tc in oracle_pseudo(grid, r, c):
                    moves.add((r, c, tr, tc))
    return moves


def oracle_attacked(grid, row, col, by_side):
    return any(
        (row, col) in oracle_pseudo(grid, r, c)
        for r in range(ROWS) for c in range(COLS)
        if grid[r][c] * by_side > 0
    )


def oracle_legal_moves(grid, side):
    legal = set()
    for fr, fc, tr, tc in oracle_all_moves(grid, side):
        g = [row[:] for row in grid]
        g[fr][fc], g[tr][tc] = 0, g[fr][fc]
        general = next(
            ((r, c) for r in range(ROWS) for c in range(COLS)
             if g[r][c] == side * GENERAL), None
        )
        if general is not None and not oracle_attacked(g, general[0], general[1], -side):
            legal.add((fr, fc, tr, tc))
    return legal


# ------------------------------------------------------------ generators
def random_position(rng, max_extra=12):
    """Random domain-valid position: generals in palaces, advisors in palace,
    elephants on their own side (all legal Xiangqi piece domains)."""
    grid = [[0] * COLS for _ in range(ROWS)]
    purple_palace = [(r, c) for r in range(7, 10) for c in range(3, 6)]
    green_palace = [(r, c) for r in range(0, 3) for c in range(3, 6)]
    pr, pc = rng.choice(purple_palace)
    gr, gc = rng.choice(green_palace)
    grid[pr][pc], grid[gr][gc] = PURPLE * GENERAL, GREEN * GENERAL

    def free_squares():
        return [(r, c) for r in range(ROWS) for c in range(COLS) if grid[r][c] == 0]

    for _ in range(rng.randint(0, max_extra)):
        kind = rng.choice((ADVISOR, ELEPHANT, HORSE, CHARIOT, CANNON, SOLDIER, SOLDIER))
        side = rng.choice((PURPLE, GREEN))
        if kind == ADVISOR:
            choices = [sq for sq in (purple_palace if side > 0 else green_palace) if grid[sq[0]][sq[1]] == 0]
        elif kind == ELEPHANT:
            choices = [(r, c) for r, c in free_squares() if (r >= 5 if side > 0 else r <= 4)]
        else:
            choices = free_squares()
        if choices:
            r, c = rng.choice(choices)
            grid[r][c] = side * kind
    return grid


def snapshot_state(game):
    return (
        [row[:] for row in game.board.grid],
        game.board.evaluate(),
        dict(game.board._generals),
        game.turn,
        [dict(e) for e in game.history],
        game.last_move,
        game.halfmove_clock,
        dict(game.position_counts),
    )


class TestRulesProperties(unittest.TestCase):
    def test_pseudo_moves_match_independent_oracle(self):
        rng = random.Random(20261228)
        for case in range(25):
            grid = random_position(rng)
            board = Board(grid)
            for side in (PURPLE, GREEN):
                self.assertEqual(set(board.pseudo_moves(side)), oracle_all_moves(grid, side),
                                 f"case {case} side {side}")
            for r in range(ROWS):
                for c in range(COLS):
                    if grid[r][c]:
                        self.assertEqual(set(board.pseudo_destinations(r, c)),
                                         oracle_pseudo(grid, r, c), f"case {case} {(r, c)}")

    def test_legal_moves_match_independent_oracle(self):
        rng = random.Random(4242)
        for case in range(10):
            grid = random_position(rng)
            board = Board(grid)
            for side in (PURPLE, GREEN):
                expected = oracle_legal_moves(grid, side)
                self.assertEqual(set(board.legal_moves(side)), expected,
                                 f"case {case} side {side}")
                self.assertEqual(board.has_legal_moves(side), bool(expected))
                by_piece = {}
                for fr, fc, tr, tc in expected:
                    by_piece.setdefault((fr, fc), set()).add((tr, tc))
                for r in range(ROWS):
                    for c in range(COLS):
                        if grid[r][c] * side > 0:
                            self.assertEqual(set(board.legal_destinations(r, c)),
                                             by_piece.get((r, c), set()))

    def test_is_attacked_counts_defended_palace_and_general_squares(self):
        rng = random.Random(99)
        for case in range(15):
            grid = random_position(rng)
            board = Board(grid)
            for side in (PURPLE, GREEN):
                gen = board.general_pos(side)
                expected = oracle_attacked(grid, gen[0], gen[1], -side)
                self.assertEqual(board.is_attacked(gen[0], gen[1], -side), expected,
                                 f"case {case} side {side}")
                self.assertEqual(board.in_check(side), expected)
            # Advisor/elephant/soldier defenses still count on other squares
            # when they are genuine capture threats (not quiet cannon moves).
            for side in (PURPLE, GREEN):
                for r in range(ROWS):
                    for c in range(COLS):
                        if grid[r][c] * side > 0:
                            continue
                        for dr, dc in DIAG:
                            r2, c2 = r + dr, c + dc
                            if (0 <= r2 < ROWS and 0 <= c2 < COLS
                                    and grid[r2][c2] == side * ADVISOR
                                    and 3 <= c2 <= 5
                                    and (7 <= r2 <= 9 if side > 0 else 0 <= r2 <= 2)
                                    and 3 <= c <= 5
                                    and (7 <= r <= 9 if side > 0 else 0 <= r <= 2)):
                                self.assertTrue(board.is_attacked(r, c, side))
        # A flying general never "attacks" a non-general square.
        grid = [[0] * COLS for _ in range(ROWS)]
        grid[0][4], grid[9][4] = GREEN * GENERAL, PURPLE * GENERAL
        board = Board(grid)
        self.assertTrue(board.is_attacked(9, 4, GREEN))
        self.assertFalse(board.is_attacked(5, 4, GREEN))
        self.assertFalse(board.is_attacked(4, 4, GREEN))

    def test_rotation_and_side_swap_symmetry(self):
        rng = random.Random(777)
        for case in range(15):
            grid = random_position(rng)
            board = Board(grid)
            rotated_grid = [[-grid[ROWS - 1 - r][COLS - 1 - c] for c in range(COLS)]
                            for r in range(ROWS)]
            rotated = Board(rotated_grid)
            self.assertEqual(board.evaluate(), -rotated.evaluate(), f"case {case}")
            for side in (PURPLE, GREEN):
                self.assertEqual(board.in_check(side), rotated.in_check(-side))
                mapped = {
                    (ROWS - 1 - fr, COLS - 1 - fc, ROWS - 1 - tr, COLS - 1 - tc)
                    for fr, fc, tr, tc in board.legal_moves(side)
                }
                self.assertEqual(mapped, set(rotated.legal_moves(-side)), f"case {case}")

    def test_push_pop_roundtrip_and_incremental_eval(self):
        rng = random.Random(1234)
        for case in range(25):
            board = Board(random_position(rng))
            for _ in range(8):
                side = rng.choice((PURPLE, GREEN))
                moves = board.pseudo_moves(side)
                if not moves:
                    break
                before_grid = [row[:] for row in board.grid]
                before_score = board.evaluate()
                before_generals = dict(board._generals)
                move = rng.choice(moves)
                captured = board.push(move, side)
                if captured is None:
                    self.assertEqual(board.grid, before_grid)
                    self.assertEqual(board.evaluate(), before_score)
                    self.assertEqual(board._generals, before_generals)
                else:
                    fresh = Board(board.grid)
                    self.assertEqual(board.evaluate(), fresh.evaluate(), f"case {case}")
                    self.assertEqual(board._generals, fresh._generals)
                    self.assertEqual(board.position_key(side), fresh.position_key(side))
                    board.pop(move, captured)
                    self.assertEqual(board.grid, before_grid)
                    self.assertEqual(board.evaluate(), before_score)
                    self.assertEqual(board._generals, before_generals)

    def test_place_keeps_one_general_and_eval_consistent(self):
        board = Board()
        board.place(8, 4, PURPLE * GENERAL)
        self.assertEqual(board.general_pos(PURPLE), (8, 4))
        self.assertEqual(board.grid[9][4], 0)
        self.assertEqual(sum(row.count(PURPLE * GENERAL) for row in board.grid), 1)
        self.assertEqual(board.evaluate(), Board(board.grid).evaluate())

    def test_duplicate_generals_rejected_by_constructor(self):
        grid = [[0] * COLS for _ in range(ROWS)]
        grid[9][4] = grid[9][3] = PURPLE * GENERAL
        with self.assertRaises(ValueError):
            Board(grid)
        with self.assertRaises(ValueError):
            Board([[0] * COLS])

    def test_random_playouts_never_reach_illegal_states(self):
        rng = random.Random(31415)
        for game_index in range(18):
            board = Board()
            turn = PURPLE
            for ply in range(160):
                fresh = Board(board.grid)
                self.assertEqual(board.evaluate(), fresh.evaluate())
                self.assertEqual(board._generals, fresh._generals)
                p_gen, g_gen = board.general_pos(PURPLE), board.general_pos(GREEN)
                self.assertIsNotNone(p_gen)
                self.assertIsNotNone(g_gen)
                if p_gen[1] == g_gen[1]:
                    between = range(min(p_gen[0], g_gen[0]) + 1, max(p_gen[0], g_gen[0]))
                    self.assertTrue(any(board.grid[r][p_gen[1]] for r in between),
                                    f"generals face in game {game_index} ply {ply}")
                moves = board.legal_moves(turn)
                if not moves:
                    break
                move = rng.choice(moves)
                captured = board.make_move(move)
                self.assertNotIn(abs(captured), (GENERAL,))
                self.assertFalse(board.in_check(turn), "mover left own general in check")
                # Every legal move must leave the mover's general safe.
                turn = -turn

    def test_generals_never_face_and_pinned_moves_are_illegal(self):
        grid = [[0] * COLS for _ in range(ROWS)]
        grid[9][4], grid[0][4] = PURPLE * GENERAL, GREEN * GENERAL
        board = Board(grid)
        self.assertTrue(board.in_check(PURPLE))
        self.assertTrue(board.in_check(GREEN))
        self.assertIn((0, 4), board.pseudo_destinations(9, 4))
        # With a blocker both are safe and moving it off the file is illegal.
        board.place(5, 4, PURPLE * SOLDIER)
        self.assertFalse(board.in_check(PURPLE))
        self.assertFalse(board.in_check(GREEN))
        dests = set(board.legal_destinations(5, 4))
        self.assertTrue(dests)
        for r, c in dests:
            self.assertEqual(c, 4, "soldier left the generals' shared file")

    def test_flying_general_capture_into_defended_palace_is_illegal(self):
        # Property-test counterexample turned regression: a Green flying
        # general capture on (7, 5) lands on a square defended by Purple's
        # advisor on (8, 4), so it must be rejected as self-check.
        grid = [[0] * COLS for _ in range(ROWS)]
        grid[0][5], grid[7][5] = GREEN * GENERAL, PURPLE * GENERAL
        grid[8][4] = PURPLE * ADVISOR
        board = Board(grid)
        self.assertNotIn((0, 5, 7, 5), board.legal_moves(GREEN))
        self.assertIn((7, 5), board.pseudo_destinations(0, 5))
        self.assertTrue(board.is_attacked(7, 5, PURPLE))
        self.assertNotIn((0, 5, 7, 5), oracle_legal_moves(grid, GREEN))


class TestGameProperties(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.font.init()
        cls.surface = pygame.Surface((WIDTH, HEIGHT))

    def _assert_result_contract(self, game, result):
        board, turn = game.board, game.turn
        p_gen, g_gen = board.general_pos(PURPLE), board.general_pos(GREEN)
        if result is None:
            self.assertIsNotNone(p_gen)
            self.assertIsNotNone(g_gen)
            self.assertTrue(board.has_legal_moves(turn))
            self.assertLess(game.halfmove_clock, DRAW_HALFMOVE_LIMIT)
            self.assertLess(game.position_counts.get(board.position_key(turn), 0), 3)
            return
        self.assertIn(result["reason"], ("capture", "checkmate", "stalemate", "draw", "repetition"))
        if result["is_draw"]:
            self.assertIsNone(result["side"])
            self.assertIsNotNone(p_gen)
            self.assertIsNotNone(g_gen)
            self.assertTrue(board.has_legal_moves(turn))
            if result["reason"] == "draw":
                self.assertGreaterEqual(game.halfmove_clock, DRAW_HALFMOVE_LIMIT)
            else:
                self.assertGreaterEqual(game.position_counts.get(board.position_key(turn), 0), 3)
        else:
            winner = result["side"]
            self.assertEqual(result["title"], f"{'Purple' if winner == PURPLE else 'Green'} Wins!")
            if result["reason"] == "capture":
                self.assertIsNone(board.general_pos(-winner))
            elif result["reason"] == "checkmate":
                self.assertEqual(winner, -turn)
                self.assertFalse(board.has_legal_moves(turn))
                self.assertTrue(board.in_check(turn))
            else:
                self.assertEqual(result["reason"], "stalemate")
                self.assertEqual(winner, -turn)
                self.assertFalse(board.has_legal_moves(turn))
                self.assertFalse(board.in_check(turn))

    def test_random_games_undo_history_notation_and_termination(self):
        rng = random.Random(2718)
        saw_result = 0
        for trial in range(3):
            game = Game(self.surface)
            moves_played = 0
            for ply in range(1500):
                result = game.result()
                self._assert_result_contract(game, result)
                if result is not None:
                    saw_result += 1
                    break
                legal = game.board.legal_moves(game.turn)
                self.assertTrue(legal)
                move = rng.choice(legal)
                before = snapshot_state(game)
                total_before = sum(game.board.piece_count(s) for s in (PURPLE, GREEN))
                if rng.random() < 0.5:
                    self.assertTrue(game.select(move[0], move[1]))
                    self.assertTrue(game.select(move[2], move[3]))
                else:
                    self.assertTrue(game.ai_move(move))
                # Input lock while the animation is active.
                self.assertFalse(game.select(0, 8))
                game.update_effects(1.0)

                self.assertEqual(len(game.snapshots), min(len(game.history), 200))
                entry = game.history[-1]
                self.assertRegex(entry["text"], MOVE_RE)
                self.assertEqual(entry["check"], game.board.in_check(game.turn))
                self.assertEqual(entry["text"].endswith("+"), entry["check"])
                total_after = sum(game.board.piece_count(s) for s in (PURPLE, GREEN))
                self.assertEqual(entry["capture"], total_after == total_before - 1)
                self.assertEqual(entry["side"], before[3])
                if entry["capture"]:
                    self.assertEqual(game.halfmove_clock, 0)
                elif abs(before[0][move[0]][move[1]]) == SOLDIER:
                    self.assertEqual(game.halfmove_clock, 0)
                else:
                    self.assertEqual(game.halfmove_clock, before[6] + 1)

                # Undo must restore the exact pre-move state, then replay works.
                self.assertTrue(game.undo())
                self.assertEqual(snapshot_state(game), before)
                self.assertTrue(game.ai_move(move))
                game.update_effects(1.0)
                moves_played += 1
            self.assertGreater(moves_played, 0)
            self._assert_result_contract(game, game.result())
        self.assertGreater(saw_result, 0)

    def test_soldier_oscillation_counterexample_is_now_a_draw(self):
        # Without threefold repetition, alternating sideways soldier moves
        # reset the halfmove clock forever and the game never ends.
        game = Game(self.surface)
        grid = [[0] * COLS for _ in range(ROWS)]
        grid[9][4], grid[0][3] = PURPLE * GENERAL, GREEN * GENERAL
        grid[4][0], grid[5][8] = PURPLE * SOLDIER, GREEN * SOLDIER
        game.board = Board(grid)
        game.turn = PURPLE
        game.position_counts = {game.board.position_key(PURPLE): 1}
        cycle = [((4, 0), (4, 1)), ((5, 8), (5, 7)), ((4, 1), (4, 0)), ((5, 7), (5, 8))]
        result = None
        for _ in range(3):
            for (fr, fc), (tr, tc) in cycle:
                result = game.result()
                if result is not None:
                    break
                self.assertTrue(game.ai_move((fr, fc, tr, tc)))
                game.update_effects(1.0)
            if result is not None:
                break
        result = game.result()
        self.assertIsNotNone(result)
        self.assertEqual(result["reason"], "repetition")
        self.assertTrue(result["is_draw"])
        self.assertEqual(game.halfmove_clock, 0)

    def test_halfmove_limit_draw_contract(self):
        game = Game(self.surface)
        game.halfmove_clock = DRAW_HALFMOVE_LIMIT
        result = game.result()
        self.assertEqual(result["reason"], "draw")
        self.assertIsNone(result["side"])

    def test_coordinate_roundtrip_for_every_intersection(self):
        for r in range(ROWS):
            for c in range(COLS):
                x, y = board_point(r, c)
                self.assertEqual(pixel_to_board(x, y), (r, c))
                self.assertEqual(pixel_to_board(x + 10, y - 10), (r, c))
        self.assertIsNone(pixel_to_board(0, 0))
        self.assertIsNone(pixel_to_board(0, HEADER_HEIGHT))
        self.assertEqual(square_name(9, 4), "e0")


class TestMinimaxProperties(unittest.TestCase):
    @staticmethod
    def _reference_minimax(board, depth, color, ply=0):
        """Plain full-width minimax with no pruning/ordering (test oracle)."""
        if depth <= 0:
            return board.evaluate(), None
        best_score, best_move = None, None
        for move in board.legal_moves(color):
            captured = board.push(move, color)
            if captured and abs(captured) == GENERAL:
                score = (MATE - ply - 1) * (1 if color == PURPLE else -1)
            else:
                score, _ = TestMinimaxProperties._reference_minimax(
                    board, depth - 1, -color, ply + 1)
            board.pop(move, captured)
            if best_score is None or (score > best_score if color == PURPLE else score < best_score):
                best_score, best_move = score, move
        if best_move is None:
            loss = MATE - ply
            return (-loss if color == PURPLE else loss), None
        return best_score, best_move

    def test_alpha_beta_equals_full_width_minimax(self):
        rng = random.Random(555)
        cases = 0
        attempts = 0
        while cases < 8 and attempts < 200:
            attempts += 1
            grid = random_position(rng, max_extra=3)
            pieces = sum(1 for row in grid for code in row if code)
            if pieces > 7:
                continue
            board = Board(grid)
            for color in (PURPLE, GREEN):
                for depth in (1, 2):
                    before = [row[:] for row in board.grid]
                    expected, _ = self._reference_minimax(board, depth, color)
                    actual, move = minimax(board, depth, -INF, INF, color)
                    self.assertEqual(actual, expected, f"case {cases} {color} depth {depth}")
                    if move is not None:
                        self.assertIn(move, set(board.legal_moves(color)))
                    self.assertEqual(board.grid, before)
            cases += 1

    def test_find_best_move_returns_legal_move_and_respects_time_limit(self):
        rng = random.Random(808)
        for case in range(10):
            board = Board(random_position(rng, max_extra=8))
            before = [row[:] for row in board.grid]
            for color in (PURPLE, GREEN):
                depth = 1 + case % 3
                legal = set(board.legal_moves(color))
                score, move = find_best_move(board, color, depth)
                self.assertEqual(board.grid, before)
                if legal:
                    self.assertIn(move, legal)
                    self.assertIsInstance(score, (int, float))
                else:
                    self.assertIsNone(move)
                limited_score, limited_move = find_best_move(board, color, depth, time_limit=0.0)
                self.assertEqual(board.grid, before)
                if legal:
                    self.assertIn(limited_move, legal)
                    self.assertIsInstance(limited_score, (int, float))

    def test_mate_scores_are_preferred_and_bounded(self):
        grid = [[0] * COLS for _ in range(ROWS)]
        grid[9][4], grid[0][4] = PURPLE * GENERAL, GREEN * GENERAL
        grid[5][4] = grid[2][3] = grid[2][5] = PURPLE * CHARIOT
        board = Board(grid)
        score, move = find_best_move(board, PURPLE, 2)
        self.assertGreater(score, 50_000)
        self.assertLessEqual(score, MATE)
        self.assertLessEqual(abs(score), MATE)
        board.make_move(move)
        self.assertTrue(board.in_check(GREEN))
        self.assertFalse(board.has_legal_moves(GREEN))


class TestRenderingProperties(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.font.init()

    def test_ui_surfaces_render_for_random_states(self):
        rng = random.Random(606)
        surface = pygame.Surface((WIDTH, HEIGHT))
        _static_surfaces()
        menu, hud, results = Menu(), HUD(), ResultScreen()
        menu.mode = "cpu"
        for mouse in ((0, 0), (540, 420)):
            menu.update(0.05, mouse)
            menu.draw(surface, mouse)
        game = Game(surface)
        for ply in range(8):
            legal = game.board.legal_moves(game.turn)
            if not legal:
                break
            move = rng.choice(legal)
            game.select(move[0], move[1])
            game.select(move[2], move[3])
            game.update_effects(1.0)
            game.draw(surface, board_point(move[2], move[3]), ai_thinking=(ply % 2 == 0),
                      ai_depth=3, ai_color=GREEN)
            hud.update(0.05, (0, 0), game)
            hud.draw(surface, game, "cpu", 3, (0, 0), ai_thinking=(ply % 2 == 0),
                     human_side=PURPLE)
        for result in (
            {"title": "Purple Wins!", "subtitle": "Checkmate!",
             "detail": "Green's general has no escape.", "accent": (190, 120, 255),
             "side": PURPLE, "is_draw": False, "reason": "checkmate"},
            {"title": "Draw!", "subtitle": "Threefold repetition.",
             "detail": "The same position occurred three times.",
             "accent": (255, 160, 72), "side": None, "is_draw": True,
             "reason": "repetition"},
        ):
            results.show(result, 42)
            results.update(0.05, (0, 0))
            results.draw(surface, (0, 0))

    def test_cached_surfaces_stay_opaque_on_alpha_aware_display(self):
        # Regression for the macOS/Cocoa black-board bug: cached backgrounds
        # must keep alpha=255 after scanline compositing, otherwise a later
        # translucent FX blit erases the board on alpha-aware displays.
        self.assertEqual(_static_surfaces().get_at((400, 450)).a, 255)
        self.assertEqual(HUD()._sidebar.get_at((5, 5)).a, 255)
        self.assertEqual(Menu().background.get_at((50, 850)).a, 255)
        dest = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        dest.fill((0, 0, 0, 255))
        game, hud = Game(dest), HUD(None)
        game.select(7, 1)
        game.select(7, 4)
        for _ in range(5):
            game.update_effects(0.04)
            dest.fill((0, 0, 0, 255))
            game.draw(dest, (10, 790))
            hud.update(0.016, (0, 0), game)
            hud.draw(dest, game, "cpu", 3, (0, 0), human_side=PURPLE)
            self.assertTrue(game.particles)
            board_pixel = dest.get_at((400, 450))
            self.assertEqual(board_pixel.a, 255)
            self.assertGreater(sum(board_pixel[:3]), 40)
            sidebar_pixel = dest.get_at((WIDTH - 2, HEIGHT - 2))
            self.assertEqual(sidebar_pixel.a, 255)
            self.assertGreater(sum(sidebar_pixel[:3]), 20)

    def test_cached_text_surface_matches_fresh_render(self):
        cached = _text_surface("Chinese Chess 帥", 22, INK, True)
        fresh = font(22, True).render("Chinese Chess 帥", True, INK)
        self.assertEqual(cached.get_size(), fresh.get_size())
        self.assertEqual(pygame.image.tobytes(cached, "RGBA"),
                         pygame.image.tobytes(fresh, "RGBA"))


if __name__ == "__main__":
    unittest.main()
