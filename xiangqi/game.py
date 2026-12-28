import math
import random

import pygame

from .board import Board
from .constants import (
    ACCENT, ACCENT_YELLOW, BACKGROUND, BOARD_BG, BOARD_FRAME, BOARD_LEFT, BOARD_LINE,
    BOARD_RIGHT, BOARD_TOP, BOARD_WIDTH, CAPTURE_HINT, CELL, CHECK_COLOR, COLS, GENERAL,
    GLYPHS, GREEN, HEADER_HEIGHT, HEIGHT, HOVER_TINT, INK, LAST_MOVE, MUTED_TEXT,
    PANEL_CREAM, PIECE_RADIUS, PURPLE, RIVER_TEXT, ROWS, SELECTED_HIGHLIGHT,
    SIDEBAR_CARD, SIDE_COLORS, SOLDIER, TEXT_COLOR, VALID_MOVE, WARNING_COLOR,
    board_point, pixel_to_board,
)
from .effects import (
    FloatingText, Particle, Shockwave, ease_in_out_quad, spawn_burst, vertical_gradient,
)
from .piece import draw_piece, glyph_font
from .ui import color_name, draw_panel, draw_text, font, make_scanlines

DRAW_HALFMOVE_LIMIT, REPETITION_LIMIT = 120, 3  # 60 full moves; threefold repetition
POSITION_MARKS = tuple([(r, c) for r in (3, 6) for c in (0, 2, 4, 6, 8)]
                       + [(r, c) for r in (2, 7) for c in (1, 7)])
_FRAME = None


def square_name(row, col):
    return f"{'abcdefghi'[col]}{9 - row}"


def _static_surfaces():
    """Board, header, and scanlines never change, so render them once."""
    global _FRAME
    if _FRAME is None:
        # SRCALPHA is required: on macOS/Cocoa displays a plain Surface loses
        # alpha=255 after scanlines are composited, and later translucent FX
        # blits then erase the board to black.
        f = _FRAME = pygame.Surface((BOARD_WIDTH, HEIGHT), pygame.SRCALPHA)
        f.fill((*BACKGROUND, 255))
        draw_panel(f, (BOARD_LEFT - 40, BOARD_TOP - 40, (COLS - 1) * CELL + 80, (ROWS - 1) * CELL + 80),
                   BOARD_BG, BOARD_FRAME, 18, 3)
        pygame.draw.rect(f, BOARD_LINE, (BOARD_LEFT - 10, BOARD_TOP - 10,
                                         (COLS - 1) * CELL + 20, (ROWS - 1) * CELL + 20), 2, border_radius=8)
        for row in range(ROWS):
            y = BOARD_TOP + row * CELL
            pygame.draw.line(f, BOARD_LINE, (BOARD_LEFT, y), (BOARD_RIGHT, y),
                             3 if row in (0, ROWS - 1) else 2)
        for col in range(COLS):
            x = BOARD_LEFT + col * CELL
            if col in (0, COLS - 1):
                pygame.draw.line(f, BOARD_LINE, (x, BOARD_TOP), (x, BOARD_TOP + 9 * CELL), 3)
            else:
                for y0, y1 in ((BOARD_TOP, BOARD_TOP + 4 * CELL), (BOARD_TOP + 5 * CELL, BOARD_TOP + 9 * CELL)):
                    pygame.draw.line(f, BOARD_LINE, (x, y0), (x, y1), 2)
        for top, bottom in ((0, 2), (7, 9)):
            pygame.draw.line(f, BOARD_LINE, board_point(top, 3), board_point(bottom, 5), 2)
            pygame.draw.line(f, BOARD_LINE, board_point(top, 5), board_point(bottom, 3), 2)
        river_font, river_y = glyph_font(30), BOARD_TOP + int(4.5 * CELL)
        for text, cx in (("楚 河", BOARD_LEFT + 2 * CELL), ("漢 界", BOARD_LEFT + 6 * CELL)):
            for color, shift in ((INK, 2), (RIVER_TEXT, 0)):
                label = river_font.render(text, True, color)
                f.blit(label, label.get_rect(center=(cx + shift, river_y + shift)))
        for row, col in POSITION_MARKS:
            px, py = board_point(row, col)
            for sx, sy in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
                if (sx < 0 and col == 0) or (sx > 0 and col == COLS - 1) or (sy < 0 and row == 0) or (sy > 0 and row == ROWS - 1):
                    continue
                pygame.draw.line(f, BOARD_LINE, (px + sx * 6, py + sy * 6), (px + sx * 14, py + sy * 6), 2)
                pygame.draw.line(f, BOARD_LINE, (px + sx * 6, py + sy * 6), (px + sx * 6, py + sy * 14), 2)
        f.blit(vertical_gradient((BOARD_WIDTH, HEADER_HEIGHT), (32, 42, 88), (17, 22, 44)), (0, 0))
        pygame.draw.rect(f, INK, (0, HEADER_HEIGHT - 6, BOARD_WIDTH, 6))
        pygame.draw.line(f, ACCENT_YELLOW, (0, HEADER_HEIGHT - 2), (BOARD_WIDTH, HEADER_HEIGHT - 2), 2)
        draw_text(f, "CHINESE CHESS", 36, (26, 7), PANEL_CREAM, True, INK, ACCENT, shadow_offset=(3, 4))
        draw_text(f, "PURPLE VS GREEN · CAPTURE THE GENERAL", 11, (28, 64), ACCENT_YELLOW, True)
        draw_text(f, "HIGH-STAKES ARCADE XIANGQI", 10, (28, 80), MUTED_TEXT, True)
        f.blit(make_scanlines((BOARD_WIDTH, HEIGHT)), (0, 0))
    return _FRAME


def reset_caches():
    """Drop the cached static frame before pygame.quit()."""
    global _FRAME
    _FRAME = None


class Game:
    def __init__(self, win, sounds=None, bottom_side=PURPLE):
        self.win, self.sounds = win, sounds
        self.bottom_side = bottom_side
        self._fx = pygame.Surface((BOARD_WIDTH, HEIGHT), pygame.SRCALPHA)
        self._init()

    def screen_point(self, row, col):
        """Map a logical board square to its on-screen pixel position."""
        if self.bottom_side == GREEN:
            return board_point(ROWS - 1 - row, COLS - 1 - col)
        return board_point(row, col)

    def cell_at(self, x, y):
        """Map a screen position to a logical board square."""
        cell = pixel_to_board(x, y)
        if cell is None or self.bottom_side != GREEN:
            return cell
        return ROWS - 1 - cell[0], COLS - 1 - cell[1]

    def _init(self):
        self.board, self.turn, self.selected = Board(), PURPLE, None
        self.valid_moves, self.history, self.snapshots = {}, [], []
        self.last_move = self.hover = None
        self.time = self.halfmove_clock = self.message_time = self._trail_timer = 0.0
        self.particles, self.shockwaves, self.floating_texts = [], [], []
        self.move_anim, self.message = None, ""
        self.position_counts = {self.board.position_key(PURPLE): 1}

    def reset(self):
        self._init()

    def _snapshot(self):
        return {"board": self.board.clone(), "turn": self.turn, "last_move": self.last_move,
                "halfmove_clock": self.halfmove_clock, "position_counts": dict(self.position_counts)}

    def undo(self):
        if not self.snapshots:
            return False
        snap = self.snapshots.pop()
        self.board, self.turn = snap["board"], snap["turn"]
        self.history.pop()
        self.last_move, self.halfmove_clock = snap["last_move"], snap["halfmove_clock"]
        self.position_counts = snap["position_counts"]
        self.selected, self.valid_moves, self.move_anim = None, {}, None
        self.particles.clear(), self.shockwaves.clear(), self.floating_texts.clear()
        self.message, self.message_time = "", 0.0
        if self.sounds:
            self.sounds.play("undo")
        return True

    def change_turn(self):
        self.valid_moves, self.selected, self.turn = {}, None, -self.turn

    def is_animating(self):
        return self.move_anim is not None

    def select(self, row, col):
        if self.move_anim is not None or not (0 <= row < ROWS and 0 <= col < COLS):
            return False
        if self.selected is not None:
            if self._move(row, col):
                return True
            self.selected, self.valid_moves = None, {}
        if self.board.grid[row][col] * self.turn > 0:
            destinations = self.board.legal_destinations(row, col)
            if destinations:
                self.selected = (row, col)
                self.valid_moves = {(r, c): self.board.grid[r][c] for r, c in destinations}
                if self.sounds:
                    self.sounds.play("select")
                return True
            self.message = "Your general is in check!" if self.board.in_check(self.turn) else "That piece cannot move."
            self.message_time = 1.7
            if self.sounds:
                self.sounds.play("error")
        return False

    def _move(self, row, col):
        return self.selected is not None and (row, col) in self.valid_moves and self._play_move((*self.selected, row, col))

    def _play_move(self, move):
        fr, fc, tr, tc = move
        g = self.board.grid
        moving = g[fr][fc]
        if moving == 0 or moving * self.turn <= 0 or g[tr][tc] * self.turn > 0:
            return False
        self.snapshots.append(self._snapshot())
        if len(self.snapshots) > 200:
            self.snapshots.pop(0)
        start, end = self.screen_point(fr, fc), self.screen_point(tr, tc)
        captured = self.board.make_move(move)
        self.selected, self.valid_moves = None, {}
        next_turn = -self.turn
        gives_check = self.board.in_check(next_turn)
        key = self.board.position_key(next_turn)
        self.position_counts[key] = self.position_counts.get(key, 0) + 1
        if captured:
            color = SIDE_COLORS[PURPLE if captured > 0 else GREEN]
            spawn_burst(self.particles, end[0], end[1], color, 24)
            spawn_burst(self.particles, end[0], end[1], (255, 255, 255), 8, (40, 160))
            self.shockwaves += [Shockwave(*end, color, 88), Shockwave(*end, SIDE_COLORS[self.turn], 60, 0.34)]
            self.floating_texts.append(FloatingText(f"×{GLYPHS.get(captured, '')}", end[0], end[1] - 24,
                                                    color, glyph_font(28)))
        if gives_check:
            general = self.board.general_pos(next_turn)
            if general is not None:
                gx, gy = self.screen_point(*general)
                self.floating_texts.append(FloatingText("CHECK!", gx, gy - 42, CHECK_COLOR, font(22, True), life=1.05))
                self.shockwaves.append(Shockwave(gx, gy, CHECK_COLOR, 96, 0.5))
        if self.sounds:
            self.sounds.play("check" if gives_check else ("capture" if captured else "move"))
        self.move_anim = {"code": moving, "start": start, "end": end, "to_square": (tr, tc),
                          "elapsed": 0.0, "duration": 0.32 if captured or gives_check else 0.24}
        self._trail_timer = 0.0
        self.halfmove_clock = 0 if captured or abs(moving) == SOLDIER else self.halfmove_clock + 1
        self.last_move = move
        text = f"{square_name(fr, fc)}{'×' if captured else '–'}{square_name(tr, tc)}"
        self.history.append({"side": self.turn, "text": text + ("+" if gives_check else ""),
                             "move": (fr, fc, tr, tc),
                             "capture": bool(captured), "check": gives_check})
        self.change_turn()
        return True

    def ai_move(self, move):
        return move is not None and tuple(move) in self.board.legal_moves(self.turn) and self._play_move(tuple(move))

    @staticmethod
    def _win(side, subtitle, detail, reason):
        return {"title": f"{color_name(side)} Wins!", "subtitle": subtitle, "detail": detail,
                "accent": SIDE_COLORS[side], "side": side, "is_draw": False, "reason": reason}

    def result(self):
        if self.board.general_pos(GREEN) is None:
            return self._win(PURPLE, "General captured!", "Green's general was captured.", "capture")
        if self.board.general_pos(PURPLE) is None:
            return self._win(GREEN, "General captured!", "Purple's general was captured.", "capture")
        if not self.board.has_legal_moves(self.turn):
            other = -self.turn
            if self.board.in_check(self.turn):
                return self._win(other, "Checkmate!", f"{color_name(self.turn)}'s general has no escape.", "checkmate")
            return self._win(other, "Stalemate — no legal moves.",
                             f"{color_name(self.turn)} cannot move; in xiangqi that is a loss.", "stalemate")
        if self.position_counts.get(self.board.position_key(self.turn), 0) >= REPETITION_LIMIT:
            return {"title": "Draw!", "subtitle": "Threefold repetition.",
                    "detail": "The same position occurred three times.", "accent": WARNING_COLOR,
                    "side": None, "is_draw": True, "reason": "repetition"}
        if self.halfmove_clock >= DRAW_HALFMOVE_LIMIT:
            return {"title": "Draw!", "subtitle": "An evenly matched battle.",
                    "detail": "60 full moves passed without a capture or soldier move.", "accent": WARNING_COLOR,
                    "side": None, "is_draw": True, "reason": "draw"}
        return None

    def update_effects(self, dt):
        self.time += dt
        if self.message_time > 0:
            self.message_time = max(0.0, self.message_time - dt)
            if self.message_time == 0:
                self.message = ""
        if self.move_anim is not None:
            anim = self.move_anim
            anim["elapsed"] += dt
            self._trail_timer += dt
            if self._trail_timer >= 0.035:
                self._trail_timer = 0.0
                p = min(1.0, anim["elapsed"] / anim["duration"])
                self.particles.append(Particle(
                    anim["start"][0] + (anim["end"][0] - anim["start"][0]) * p,
                    anim["start"][1] + (anim["end"][1] - anim["start"][1]) * p,
                    SIDE_COLORS[PURPLE if anim["code"] > 0 else GREEN],
                    vx=random.uniform(-20, 20), vy=random.uniform(-20, 20), life=0.24, radius=2.5, gravity=0.0))
            if anim["elapsed"] >= anim["duration"]:
                self.move_anim = None
        self.particles = [p for p in self.particles if p.update(dt)]
        self.shockwaves = [s for s in self.shockwaves if s.update(dt)]
        self.floating_texts = [f for f in self.floating_texts if f.update(dt)]

    def update(self, dt=1.0 / 60.0, mouse_pos=None):
        self.update_effects(dt)
        self.draw(self.win, mouse_pos)

    @staticmethod
    def _blend(color, tint, amount):
        return tuple(int(c + (t - c) * amount) for c, t in zip(color[:3], tint[:3]))

    def draw(self, surface, mouse_pos=None, ai_thinking=False, ai_depth=3, ai_color=GREEN):
        surface.blit(_static_surfaces(), (0, 0))
        self.hover = None if mouse_pos is None else self.cell_at(*mouse_pos)
        pulse = 0.5 + 0.5 * math.sin(self.time * 4.5)
        if self.last_move is not None:
            fr, fc, tr, tc = self.last_move
            tx, ty = self.screen_point(tr, tc)
            pygame.draw.circle(surface, self._blend(BOARD_BG, LAST_MOVE, 0.26), (tx, ty), PIECE_RADIUS + 9)
            fx, fy = self.screen_point(fr, fc)
            for radius, width, color in ((11, 4, INK), (11, 2, LAST_MOVE), (4, 0, LAST_MOVE)):
                pygame.draw.circle(surface, color, (fx, fy + (2 if width == 4 else 0)), radius, width)
        if self.hover is not None and self.selected is None:
            hx, hy = self.screen_point(*self.hover)
            pygame.draw.circle(surface, self._blend(BOARD_BG, HOVER_TINT, 0.20), (hx, hy), PIECE_RADIUS + 7, 2)
        anim = self.move_anim
        for r, row in enumerate(self.board.grid):
            for c, code in enumerate(row):
                if code and (anim is None or (r, c) != anim["to_square"]):
                    draw_piece(surface, self.screen_point(r, c), code)
        if anim is not None:
            p = min(1.0, anim["elapsed"] / anim["duration"])
            eased = ease_in_out_quad(p)
            x = anim["start"][0] + (anim["end"][0] - anim["start"][0]) * eased
            y = anim["start"][1] + (anim["end"][1] - anim["start"][1]) * eased
            draw_piece(surface, (x, y - math.sin(p * math.pi) * 10.0), anim["code"],
                       1.0 + 0.07 * math.sin(p * math.pi))
        if self.selected is not None:
            sx, sy = self.screen_point(*self.selected)
            width = 4 + int(pulse * 2)
            pygame.draw.circle(surface, INK, (sx, sy + 2), PIECE_RADIUS + 9, width + 2)
            pygame.draw.circle(surface, SELECTED_HIGHLIGHT, (sx, sy), PIECE_RADIUS + 9, width)
        if self.board.in_check(self.turn):
            general = self.board.general_pos(self.turn)
            if general is not None:
                gx, gy = self.screen_point(*general)
                width = 3 + int(pulse * 2)
                pygame.draw.circle(surface, INK, (gx, gy + 2), PIECE_RADIUS + 13 + int(pulse * 3), width + 2)
                pygame.draw.circle(surface, CHECK_COLOR, (gx, gy), PIECE_RADIUS + 12 + int(pulse * 3), width)
        for (mr, mc), captured in self.valid_moves.items():
            cx, cy = self.screen_point(mr, mc)
            if captured:
                radius = PIECE_RADIUS + 8 + int(pulse * 2)
                pygame.draw.circle(surface, INK, (cx, cy + 2), radius + 1, 7)
                pygame.draw.circle(surface, CAPTURE_HINT, (cx, cy), radius, 4)
            else:
                ring = int(13 + 4 * pulse)
                pygame.draw.circle(surface, INK, (cx + 1, cy + 2), ring + 3, 5)
                pygame.draw.circle(surface, INK, (cx, cy), 10)
                pygame.draw.circle(surface, VALID_MOVE, (cx, cy), ring, 4)
                pygame.draw.circle(surface, VALID_MOVE, (cx, cy), 6)
        if self.shockwaves or self.particles or self.floating_texts:
            self._fx.fill((0, 0, 0, 0))
            for fx in (*self.shockwaves, *self.particles, *self.floating_texts):
                fx.draw(self._fx)
            surface.blit(self._fx, (0, 0))
        pill = pygame.Rect(BOARD_WIDTH - 300, 18, 274, 62)
        accent = SIDE_COLORS[ai_color if ai_thinking else self.turn]
        draw_panel(surface, pill, SIDEBAR_CARD, accent, 14, 3)
        draw_piece(surface, (pill.x + 34, pill.centery), (ai_color if ai_thinking else self.turn) * GENERAL, 0.52)
        if ai_thinking:
            turn_text, sub_text = f"AI thinking{'.' * (1 + int(self.time * 3) % 3)}", f"Searching depth {ai_depth}"
        else:
            turn_text = f"{color_name(self.turn)}'s turn"
            sub_text = f"Last move: {self.history[-1]['text']}" if self.last_move else "Click a piece to begin"
        draw_text(surface, turn_text, 18, (pill.x + 58, pill.y + 10), accent, True, INK, outline_width=1)
        draw_text(surface, sub_text, 11, (pill.x + 58, pill.y + 36), MUTED_TEXT)
        if self.message and self.message_time > 0:
            msg_font = font(18, True)
            rendered = msg_font.render(self.message, True, TEXT_COLOR)
            toast = pygame.Rect(BOARD_WIDTH // 2 - (rendered.get_width() + 56) // 2,
                                HEADER_HEIGHT + 16, rendered.get_width() + 56, 46)
            draw_panel(surface, toast, (30, 38, 72), ACCENT_YELLOW, 14, 3)
            shadow = msg_font.render(self.message, True, INK)
            surface.blit(shadow, shadow.get_rect(center=(toast.centerx + 2, toast.centery + 3)))
            surface.blit(rendered, rendered.get_rect(center=toast.center))
