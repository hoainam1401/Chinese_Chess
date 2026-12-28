"""Layout, palette, and piece definitions for Chinese Chess (Xiangqi)."""

BOARD_WIDTH, SIDEBAR_WIDTH = 800, 260
WIDTH, HEIGHT = BOARD_WIDTH + SIDEBAR_WIDTH, 900
ROWS, COLS, HEADER_HEIGHT, SIDEBAR_X = 10, 9, 100, BOARD_WIDTH

# Pieces sit on intersections of a 9x10 grid.
CELL = 78
BOARD_LEFT = (BOARD_WIDTH - (COLS - 1) * CELL) // 2
BOARD_TOP = HEADER_HEIGHT + (HEIGHT - HEADER_HEIGHT - (ROWS - 1) * CELL) // 2
BOARD_RIGHT, BOARD_BOTTOM = BOARD_LEFT + (COLS - 1) * CELL, BOARD_TOP + (ROWS - 1) * CELL
PIECE_RADIUS, CLICK_RADIUS = 30, int(CELL * 0.58)

# Sides: PURPLE is the traditional Red side (bottom, moves first); GREEN is
# the traditional Black side (top). Piece code = side * kind: +1..+7 Purple.
PURPLE, GREEN = 1, -1
SIDE_NAMES = {PURPLE: "Purple", GREEN: "Green"}
GENERAL, ADVISOR, ELEPHANT, HORSE, CHARIOT, CANNON, SOLDIER = range(1, 8)
GLYPHS = {
    PURPLE * GENERAL: "帥", PURPLE * ADVISOR: "仕", PURPLE * ELEPHANT: "相",
    PURPLE * HORSE: "傌", PURPLE * CHARIOT: "俥", PURPLE * CANNON: "炮",
    PURPLE * SOLDIER: "兵", GREEN * GENERAL: "將", GREEN * ADVISOR: "士",
    GREEN * ELEPHANT: "象", GREEN * HORSE: "馬", GREEN * CHARIOT: "車",
    GREEN * CANNON: "砲", GREEN * SOLDIER: "卒",
}

# Balatro-inspired deep navy palette with candy accents.
BACKGROUND, SIDEBAR_BG = (15, 19, 36), (14, 19, 39)
SIDEBAR_CARD, SIDEBAR_CARD_HOVER, SIDEBAR_BORDER = (28, 37, 70), (43, 56, 104), (78, 98, 160)
HEADER_BG, TEXT_COLOR, MUTED_TEXT = (24, 31, 62), (255, 246, 222), (154, 169, 214)
ACCENT, ACCENT_BLUE, ACCENT_YELLOW, ACCENT_GREEN = (255, 94, 86), (62, 166, 255), (255, 210, 63), (74, 222, 128)
INK, PANEL_CREAM = (10, 14, 28), (247, 238, 215)

BOARD_BG, BOARD_FRAME, BOARD_LINE, RIVER_TEXT = (24, 31, 62), (246, 235, 205), (206, 189, 148), (250, 205, 105)
LAST_MOVE, SELECTED_HIGHLIGHT, VALID_MOVE, CAPTURE_HINT = (255, 210, 63), (255, 210, 63), (74, 222, 128), (255, 94, 86)
CHECK_COLOR, HOVER_TINT, WARNING_COLOR = (255, 94, 86), (255, 255, 255), (255, 160, 72)

PURPLE_COLOR, GREEN_COLOR = (190, 120, 255), (74, 222, 128)
SIDE_COLORS = {PURPLE: PURPLE_COLOR, GREEN: GREEN_COLOR}
DIFFICULTIES = {2: "Easy", 3: "Medium", 4: "Hard"}


def board_point(row, col):
    return BOARD_LEFT + col * CELL, BOARD_TOP + row * CELL


def pixel_to_board(x, y):
    """Nearest intersection within the click radius, or None."""
    if not (0 <= x < BOARD_WIDTH and HEADER_HEIGHT <= y < HEIGHT):
        return None
    col, row = round((x - BOARD_LEFT) / CELL), round((y - BOARD_TOP) / CELL)
    if not (0 <= row < ROWS and 0 <= col < COLS):
        return None
    px, py = board_point(row, col)
    return (row, col) if (x - px) ** 2 + (y - py) ** 2 <= CLICK_RADIUS ** 2 else None
