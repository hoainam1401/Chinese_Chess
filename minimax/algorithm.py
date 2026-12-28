"""Minimax with alpha-beta pruning for Chinese Chess."""

import time

from xiangqi.board import PIECE_VALUES
from xiangqi.constants import GENERAL, PURPLE

MATE, INF = 100_000, float("inf")


def order_moves(board, moves):
    """Capture-first (MVV-LVA) ordering for better alpha-beta cutoffs."""
    g, values = board.grid, PIECE_VALUES
    return sorted(moves, key=lambda m: (
        (values[abs(g[m[2]][m[3]])] << 4) - values[abs(g[m[0]][m[1]])]
        if g[m[2]][m[3]] else 0), reverse=True)


def minimax(board, depth, alpha, beta, color, ply=0, first_move=None):
    """Alpha-beta search from Purple's viewpoint; returns (score, best_move).

    `color` is the side to move. The board is restored before returning.
    best_move is None at the depth limit or when the side to move has no legal
    move (checkmate/stalemate loses in xiangqi). first_move (if given at the
    root) is searched first for better pruning.
    """
    if depth <= 0:
        return board.evaluate(), None
    moves = order_moves(board, board.pseudo_moves(color))
    if first_move is not None and ply == 0:
        moves.sort(key=lambda move: move != first_move)
    maximizing, best, best_move = color == PURPLE, None, None
    best = -INF if maximizing else INF
    for move in moves:
        captured = board.push(move, color)
        if captured is None:
            continue
        if captured and abs(captured) == GENERAL:
            score = MATE - ply - 1
            if not maximizing:
                score = -score
        else:
            score, _ = minimax(board, depth - 1, alpha, beta, -color, ply + 1)
        board.pop(move, captured)
        if maximizing:
            if score > best:
                best, best_move = score, move
            alpha = max(alpha, best)
        else:
            if score < best:
                best, best_move = score, move
            beta = min(beta, best)
        if alpha >= beta:
            break
    if best_move is None:
        loss = MATE - ply
        return (-loss if maximizing else loss), None
    return best, best_move


def find_best_move(board, color, depth, time_limit=None):
    """Iterative-deepening search with an optional wall-clock budget."""
    depth = max(1, int(depth))
    deadline = None if time_limit is None else time.monotonic() + time_limit
    best_score, best_move = 0, None
    for current in range(1, depth + 1):
        if deadline is not None and current > 1 and time.monotonic() >= deadline:
            break
        best_score, best_move = minimax(board, current, -INF, INF, color, 0, best_move)
        if best_move is None:
            break
    return best_score, best_move
