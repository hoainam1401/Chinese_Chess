"""Chinese Chess rules and board state.

Grid cells are piece codes: 0 empty, side * kind otherwise (+Purple/-Green).
Mutate ``grid`` only through Board methods so cached general squares and the
incremental evaluation stay in sync.
"""

from .constants import (
    ADVISOR, CANNON, CHARIOT, COLS, ELEPHANT, GENERAL, GREEN, HORSE, PURPLE,
    ROWS, SOLDIER,
)

PIECE_VALUES = {GENERAL: 100000, ADVISOR: 20, ELEPHANT: 20, HORSE: 45,
                CHARIOT: 90, CANNON: 45, SOLDIER: 10}

# Piece-square tables for Purple (row 0 = enemy back rank, row 9 = home);
# Green mirrors rows. Every table is left-right symmetric.
_Z = (0,) * COLS
PST = {
    GENERAL: (_Z,) * ROWS, ADVISOR: (_Z,) * ROWS, ELEPHANT: (_Z,) * ROWS,
    SOLDIER: (
        (0, 0, 0, 6, 8, 6, 0, 0, 0), (4, 8, 12, 16, 20, 16, 12, 8, 4),
        (6, 10, 14, 18, 22, 18, 14, 10, 6), (6, 10, 14, 18, 22, 18, 14, 10, 6),
        (0, 4, 8, 12, 16, 12, 8, 4, 0), (0, 0, 2, 4, 6, 4, 2, 0, 0),
        _Z, _Z, _Z, _Z,
    ),
    HORSE: (
        (0, 2, 4, 4, 4, 4, 4, 2, 0), (2, 4, 6, 8, 8, 8, 6, 4, 2),
        (4, 6, 10, 12, 12, 12, 10, 6, 4), (4, 8, 12, 14, 14, 14, 12, 8, 4),
        (4, 8, 12, 14, 14, 14, 12, 8, 4), (4, 8, 10, 12, 12, 12, 10, 8, 4),
        (2, 4, 8, 10, 10, 10, 8, 4, 2), (0, 2, 4, 6, 6, 6, 4, 2, 0),
        (-2, 0, 2, 4, 4, 4, 2, 0, -2), (-4, -2, 0, 0, 0, 0, 0, -2, -4),
    ),
    CHARIOT: (
        (6, 8, 8, 10, 10, 10, 8, 8, 6), (6, 8, 8, 10, 10, 10, 8, 8, 6),
        (4, 6, 8, 8, 10, 8, 8, 6, 4), (4, 6, 8, 8, 10, 8, 8, 6, 4),
        (4, 6, 8, 8, 10, 8, 8, 6, 4), (4, 6, 8, 8, 10, 8, 8, 6, 4),
        (2, 4, 6, 8, 8, 8, 6, 4, 2), (2, 4, 6, 8, 8, 8, 6, 4, 2),
        (0, 2, 4, 6, 6, 6, 4, 2, 0), (0, 2, 4, 6, 6, 6, 4, 2, 0),
    ),
    CANNON: (
        (2, 2, 0, 0, 0, 0, 0, 2, 2), (0, 4, 4, 4, 4, 4, 4, 4, 0),
        (2, 4, 6, 6, 6, 6, 6, 4, 2), (2, 4, 6, 8, 8, 8, 6, 4, 2),
        (2, 4, 6, 8, 8, 8, 6, 4, 2), (0, 4, 6, 6, 6, 6, 6, 4, 0),
        (0, 2, 4, 4, 4, 4, 4, 2, 0), (0, 2, 4, 4, 4, 4, 4, 2, 0),
        (0, 0, 2, 2, 2, 2, 2, 0, 0), (0, 4, 0, 2, 2, 2, 0, 4, 0),
    ),
}

# PIECE_TABLE[code + 7][row][col] is the signed value of `code` on a square,
# so make_move/_revert update evaluation in O(1).
PIECE_TABLE = tuple(
    None if code == 0 else tuple(
        tuple(
            (1 if code > 0 else -1) * (
                PIECE_VALUES[abs(code)]
                + PST[abs(code)][r if code > 0 else ROWS - 1 - r][c]
            )
            for c in range(COLS)
        )
        for r in range(ROWS)
    )
    for code in range(-7, 8)
)

STARTING_GRID = (
    (-5, -4, -3, -2, -1, -2, -3, -4, -5), (0,) * COLS,
    (0, -6, 0, 0, 0, 0, 0, -6, 0), (-7, 0, -7, 0, -7, 0, -7, 0, -7),
    (0,) * COLS, (0,) * COLS,
    (7, 0, 7, 0, 7, 0, 7, 0, 7), (0, 6, 0, 0, 0, 0, 0, 6, 0),
    (0,) * COLS, (5, 4, 3, 2, 1, 2, 3, 4, 5),
)
ORTHOGONAL = ((-1, 0), (1, 0), (0, -1), (0, 1))
DIAGONAL = ((-1, -1), (-1, 1), (1, -1), (1, 1))
HORSE_OFFSETS = ((-2, -1), (-2, 1), (-1, -2), (-1, 2),
                 (1, -2), (1, 2), (2, -1), (2, 1))


class Board:
    def __init__(self, grid=None):
        source = STARTING_GRID if grid is None else grid
        if len(source) != ROWS or any(len(row) != COLS for row in source):
            raise ValueError("a xiangqi board must be 10 rows of 9 columns")
        self.grid = [list(row) for row in source]
        self._generals = {PURPLE: None, GREEN: None}
        self.score = 0
        table = PIECE_TABLE
        for r, row in enumerate(self.grid):
            for c, code in enumerate(row):
                if code:
                    self.score += table[code + 7][r][c]
                    if abs(code) == GENERAL:
                        side = PURPLE if code > 0 else GREEN
                        if self._generals[side] is not None:
                            raise ValueError("more than one general per side")
                        self._generals[side] = (r, c)

    def clone(self):
        return Board(self.grid)

    def general_pos(self, side):
        return self._generals[side]

    def piece_count(self, side):
        return sum(1 for row in self.grid for code in row if code * side > 0)

    def place(self, row, col, code):
        """Set a square, keeping one general per side and evaluation in sync."""
        g, table = self.grid, PIECE_TABLE
        old = g[row][col]
        if old:
            self.score -= table[old + 7][row][col]
            if old == GENERAL:
                self._generals[PURPLE] = None
            elif old == -GENERAL:
                self._generals[GREEN] = None
        if code:
            if code == GENERAL or code == -GENERAL:
                side = PURPLE if code > 0 else GREEN
                prev = self._generals[side]
                if prev is not None and prev != (row, col):
                    g[prev[0]][prev[1]] = 0
                    self.score -= table[code + 7][prev[0]][prev[1]]
                self._generals[side] = (row, col)
            self.score += table[code + 7][row][col]
        g[row][col] = code

    def make_move(self, move):
        """Apply a move unconditionally; return captured code (0 if quiet)."""
        fr, fc, tr, tc = move
        g, table = self.grid, PIECE_TABLE
        code, captured = g[fr][fc], g[tr][tc]
        g[tr][tc], g[fr][fc] = code, 0
        self.score += table[code + 7][tr][tc] - table[code + 7][fr][fc]
        if captured:
            self.score -= table[captured + 7][tr][tc]
            if captured == GENERAL:
                self._generals[PURPLE] = None
            elif captured == -GENERAL:
                self._generals[GREEN] = None
        if code == GENERAL:
            self._generals[PURPLE] = (tr, tc)
        elif code == -GENERAL:
            self._generals[GREEN] = (tr, tc)
        return captured

    def _revert(self, move, captured):
        fr, fc, tr, tc = move
        g, table = self.grid, PIECE_TABLE
        code = g[tr][tc]
        g[fr][fc], g[tr][tc] = code, captured
        self.score += table[code + 7][fr][fc] - table[code + 7][tr][tc]
        if captured:
            self.score += table[captured + 7][tr][tc]
            if captured == GENERAL:
                self._generals[PURPLE] = (tr, tc)
            elif captured == -GENERAL:
                self._generals[GREEN] = (tr, tc)
        if code == GENERAL:
            self._generals[PURPLE] = (fr, fc)
        elif code == -GENERAL:
            self._generals[GREEN] = (fr, fc)

    def push(self, move, side):
        """Apply move if it leaves `side`'s general safe, else undo and return None."""
        captured = self.make_move(move)
        general = self._generals[side]
        if general is None or self.is_attacked(general[0], general[1], -side):
            self._revert(move, captured)
            return None
        return captured

    def pop(self, move, captured):
        self._revert(move, captured)

    # ------------------------------------------------------- move generation
    def pseudo_destinations(self, row, col):
        """Destinations ignoring self-check."""
        g = self.grid
        code = g[row][col]
        if not code:
            return []
        side = PURPLE if code > 0 else GREEN
        kind = code if code > 0 else -code
        dests = []
        if kind == GENERAL:
            for dr, dc in ORTHOGONAL:
                r, c = row + dr, col + dc
                if 3 <= c <= 5 and (7 <= r <= 9 if side > 0 else 0 <= r <= 2):
                    t = g[r][c]
                    if t == 0 or t * side < 0:
                        dests.append((r, c))
            enemy = self._generals[-side]
            if enemy is not None and enemy[1] == col:
                step = 1 if enemy[0] > row else -1
                if all(g[r][col] == 0 for r in range(row + step, enemy[0], step)):
                    dests.append(enemy)
            return dests
        if kind == ADVISOR:
            for dr, dc in DIAGONAL:
                r, c = row + dr, col + dc
                if 3 <= c <= 5 and (7 <= r <= 9 if side > 0 else 0 <= r <= 2):
                    t = g[r][c]
                    if t == 0 or t * side < 0:
                        dests.append((r, c))
            return dests
        if kind == ELEPHANT:
            for dr, dc in DIAGONAL:
                r, c = row + 2 * dr, col + 2 * dc
                if (0 <= r < ROWS and 0 <= c < COLS and (r >= 5 if side > 0 else r <= 4)
                        and g[row + dr][col + dc] == 0):
                    t = g[r][c]
                    if t == 0 or t * side < 0:
                        dests.append((r, c))
            return dests
        if kind == HORSE:
            for dr, dc in HORSE_OFFSETS:
                r, c = row + dr, col + dc
                if 0 <= r < ROWS and 0 <= c < COLS and g[
                    row + dr // 2 if abs(dr) == 2 else row
                ][col if abs(dr) == 2 else col + dc // 2] == 0:
                    t = g[r][c]
                    if t == 0 or t * side < 0:
                        dests.append((r, c))
            return dests
        if kind == CHARIOT or kind == CANNON:
            for dr, dc in ORTHOGONAL:
                r, c = row + dr, col + dc
                jumped = False
                while 0 <= r < ROWS and 0 <= c < COLS:
                    t = g[r][c]
                    if kind == CHARIOT:
                        if t == 0:
                            dests.append((r, c))
                        else:
                            if t * side < 0:
                                dests.append((r, c))
                            break
                    elif not jumped:
                        if t == 0:
                            dests.append((r, c))
                        else:
                            jumped = True
                    elif t != 0:
                        if t * side < 0:
                            dests.append((r, c))
                        break
                    r += dr
                    c += dc
            return dests
        forward = -1 if side > 0 else 1
        r = row + forward
        if 0 <= r < ROWS:
            t = g[r][col]
            if t == 0 or t * side < 0:
                dests.append((r, col))
        if row <= 4 if side > 0 else row >= 5:
            for c in (col - 1, col + 1):
                if 0 <= c < COLS:
                    t = g[row][c]
                    if t == 0 or t * side < 0:
                        dests.append((row, c))
        return dests

    def pseudo_moves(self, side):
        moves = []
        for r, row in enumerate(self.grid):
            for c, code in enumerate(row):
                if code * side > 0:
                    moves.extend((r, c, tr, tc) for tr, tc in self.pseudo_destinations(r, c))
        return moves

    def is_attacked(self, row, col, by_side):
        """Whether by_side attacks the square (row, col)."""
        g = self.grid
        in_palace_cols = 3 <= col <= 5
        in_palace_row = 7 <= row <= 9 if by_side == PURPLE else 0 <= row <= 2
        if in_palace_cols and in_palace_row:
            for dr, dc in DIAGONAL:  # advisors
                r, c = row + dr, col + dc
                if (0 <= r < ROWS and 3 <= c <= 5 and (r >= 7 if by_side == PURPLE else r <= 2)
                        and g[r][c] == by_side * ADVISOR):
                    return True
            for dr, dc in ORTHOGONAL:  # adjacent general
                r, c = row + dr, col + dc
                if (0 <= r < ROWS and 3 <= c <= 5 and (r >= 7 if by_side == PURPLE else r <= 2)
                        and g[r][c] == by_side * GENERAL):
                    return True
        if (row >= 5 if by_side == PURPLE else row <= 4):
            for dr, dc in DIAGONAL:  # elephants (blocked eye)
                er, ec = row + 2 * dr, col + 2 * dc
                if (0 <= er < ROWS and 0 <= ec < COLS
                        and (er >= 5 if by_side == PURPLE else er <= 4)
                        and g[er][ec] == by_side * ELEPHANT and g[row + dr][col + dc] == 0):
                    return True
        soldier = by_side * SOLDIER
        sr = row + 1 if by_side == PURPLE else row - 1
        if 0 <= sr < ROWS and g[sr][col] == soldier:
            return True
        if row <= 4 if by_side == PURPLE else row >= 5:
            if ((col > 0 and g[row][col - 1] == soldier)
                    or (col < COLS - 1 and g[row][col + 1] == soldier)):
                return True
        horse = by_side * HORSE
        for dr, dc in HORSE_OFFSETS:
            hr, hc = row + dr, col + dc
            if 0 <= hr < ROWS and 0 <= hc < COLS and g[hr][hc] == horse:
                leg_r = hr - dr // 2 if abs(dr) == 2 else hr
                leg_c = hc if abs(dr) == 2 else hc - dc // 2
                if g[leg_r][leg_c] == 0:
                    return True
        chariot, cannon, general = by_side * CHARIOT, by_side * CANNON, by_side * GENERAL
        rival_general = g[row][col] == -general
        for dr, dc in ORTHOGONAL:
            r, c = row + dr, col + dc
            seen = False
            while 0 <= r < ROWS and 0 <= c < COLS:
                code = g[r][c]
                if code:
                    if not seen:
                        if code == chariot or (dc == 0 and code == general and rival_general):
                            return True
                        seen = True
                    elif code == cannon:
                        return True
                    else:
                        break
                r += dr
                c += dc
        return False

    def in_check(self, side):
        general = self._generals[side]
        return True if general is None else self.is_attacked(general[0], general[1], -side)

    # --------------------------------------------------------- legality
    def legal_destinations(self, row, col):
        code = self.grid[row][col]
        if not code:
            return []
        side = PURPLE if code > 0 else GREEN
        result = []
        for tr, tc in self.pseudo_destinations(row, col):
            move = (row, col, tr, tc)
            captured = self.push(move, side)
            if captured is not None:
                self._revert(move, captured)
                result.append((tr, tc))
        return result

    def legal_moves(self, side):
        result = []
        for move in self.pseudo_moves(side):
            captured = self.push(move, side)
            if captured is not None:
                self._revert(move, captured)
                result.append(move)
        return result

    def has_legal_moves(self, side):
        for move in self.pseudo_moves(side):
            captured = self.push(move, side)
            if captured is not None:
                self._revert(move, captured)
                return True
        return False

    def evaluate(self):
        """Static evaluation from Purple's point of view (incremental)."""
        return self.score

    def position_key(self, side):
        return bytes(code + 7 for row in self.grid for code in row), side
