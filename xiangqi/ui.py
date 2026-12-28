"""Menu, sidebar HUD, buttons, and result screen."""

import math
from functools import lru_cache

import pygame

from .constants import (
    ACCENT, ACCENT_BLUE, ACCENT_GREEN, ACCENT_YELLOW, ADVISOR, CANNON, CHARIOT,
    CHECK_COLOR, DIFFICULTIES, GENERAL, GREEN, HEIGHT, HORSE, INK, MUTED_TEXT,
    PANEL_CREAM, PIECE_RADIUS, PURPLE, SIDEBAR_BG, SIDEBAR_BORDER, SIDEBAR_CARD,
    SIDEBAR_CARD_HOVER, SIDEBAR_WIDTH, SIDEBAR_X, SIDE_COLORS, SIDE_NAMES,
    SOLDIER, TEXT_COLOR, WARNING_COLOR, WIDTH,
)
from .effects import Confetti, lerp_color, vertical_gradient
from .piece import draw_piece, glyph_font

_FONTS, _FONT_NAME = {}, None


def _font_name():
    global _FONT_NAME
    if _FONT_NAME is None:
        _FONT_NAME = next((n for n in ("Menlo", "Courier New", "Consolas", "DejaVu Sans Mono",
                                       "monospace", "Arial") if pygame.font.match_font(n)), "Arial")
    return _FONT_NAME


def font(size, bold=False):
    key = (size, bold)
    if key not in _FONTS:
        if not pygame.font.get_init():
            pygame.font.init()
        _FONTS[key] = pygame.font.SysFont(_font_name(), size, bold=bold)
    return _FONTS[key]


@lru_cache(maxsize=1024)
def _text_surface(text, size, color, bold):
    return font(size, bold).render(text, True, color)


_text = _text_surface


def draw_text(surface, text, size, pos, color=TEXT_COLOR, bold=False, outline=None,
              shadow=None, anchor="topleft", shadow_offset=(2, 3), outline_width=2):
    main = _text(text, size, color, bold)
    rect = main.get_rect()
    if anchor == "center":
        rect.center = pos
    elif anchor.startswith("mid"):
        setattr(rect, anchor, pos)
    else:
        rect.topleft = pos
    if shadow is not None:
        surface.blit(_text(text, size, shadow, bold), (rect.x + shadow_offset[0], rect.y + shadow_offset[1]))
    if outline is not None and outline_width > 0:
        edge = _text(text, size, outline, bold)
        for dx in range(-outline_width, outline_width + 1):
            for dy in range(-outline_width, outline_width + 1):
                if (dx or dy) and dx * dx + dy * dy <= outline_width ** 2 + 1:
                    surface.blit(edge, (rect.x + dx, rect.y + dy))
    surface.blit(main, rect.topleft)
    return rect


def draw_panel(surface, rect, color=SIDEBAR_CARD, border=SIDEBAR_BORDER, radius=16,
               border_width=1, shadow=True):
    rect = pygame.Rect(rect)
    if shadow:
        pygame.draw.rect(surface, (7, 10, 22), rect.move(0, 6), border_radius=radius)
    pygame.draw.rect(surface, color, rect, border_radius=radius)
    if border and border_width > 0:
        pygame.draw.rect(surface, border, rect, border_width, border_radius=radius)
    if rect.h >= 24 and radius >= 8:
        pygame.draw.line(surface, tuple(min(255, c + 38) for c in color[:3]),
                         (rect.x + radius, rect.y + 3), (rect.right - radius, rect.y + 3), 1)


def draw_piece_icon(surface, center, side, radius=13, kind=GENERAL):
    draw_piece(surface, center, side * kind, radius / PIECE_RADIUS)


def color_name(side):
    return SIDE_NAMES[side]


@lru_cache(maxsize=8)
def make_scanlines(size=(WIDTH, HEIGHT), spacing=3, alpha=20):
    surface = pygame.Surface(size, pygame.SRCALPHA)
    for y in range(0, size[1], spacing):
        pygame.draw.line(surface, (4, 7, 16, alpha), (0, y), (size[0], y), 1)
    return surface


def _centered(surface, text, size, center, color, shadow=True, bold=True):
    label = _text(text, size, color, bold)
    rect = label.get_rect(center=center)
    if shadow:
        surface.blit(_text(text, size, INK, bold), rect.move(2, 3))
    surface.blit(label, rect)


def _check(surface, center, radius=9, width=2):
    pygame.draw.circle(surface, ACCENT_YELLOW, center, radius)
    x, y = center
    k = radius / 9
    pygame.draw.lines(surface, INK, False, [(int(x - 4 * k), y), (int(x - k), int(y + 3 * k)),
                                            (int(x + 5 * k), int(y - 3 * k))], width)


class Button:
    def __init__(self, rect, label, action=None, kind="secondary", subtitle=None, shortcut=None,
                 selected=False, accent=ACCENT, icon_code=None):
        self.rect = pygame.Rect(rect)
        self.label, self.action, self.kind, self.subtitle, self.shortcut = label, action, kind, subtitle, shortcut
        self.selected, self.icon_code = selected, icon_code if icon_code is not None else PURPLE * GENERAL
        self.hover, self.enabled = 0.0, True

    def update(self, dt, mouse_pos):
        target = 1.0 if self.enabled and self.rect.collidepoint(mouse_pos) else 0.0
        self.hover += (target - self.hover) * min(1.0, dt * 14.0)

    def hit(self, pos):
        return self.enabled and self.rect.collidepoint(pos)

    def draw(self, surface, mouse_pos=None):
        r, kind, on = self.rect, self.kind, self.enabled
        if kind == "primary":
            draw_panel(surface, r, lerp_color(ACCENT, (255, 126, 116), self.hover) if on else (74, 78, 102),
                       PANEL_CREAM if on else SIDEBAR_BORDER, 14, 2)
            _centered(surface, self.label, 20, r.center, PANEL_CREAM if on else MUTED_TEXT)
        elif kind == "pill":
            base = ACCENT_YELLOW if self.selected else lerp_color((23, 31, 61), SIDEBAR_CARD_HOVER, self.hover)
            border = PANEL_CREAM if self.selected else SIDEBAR_BORDER
            if not on:
                base, border = (22, 28, 52), (44, 54, 88)
            draw_panel(surface, r, base, border, r.h // 2, 2 if self.selected else 1, False)
            color = (92, 102, 138) if not on else (INK if self.selected else TEXT_COLOR)
            label = _text(self.label, 16, color, self.selected)
            surface.blit(label, label.get_rect(center=r.center))
        elif kind == "color":
            chip = SIDE_COLORS[PURPLE if self.icon_code > 0 else GREEN]
            if self.selected:
                base, border, width = lerp_color((25, 33, 64), chip, 0.18), chip, 3
            else:
                base, border, width = lerp_color((23, 31, 61), SIDEBAR_CARD_HOVER, self.hover), SIDEBAR_BORDER, 1
            if not on:
                base = lerp_color((22, 28, 54), chip, 0.12) if self.selected else (20, 26, 50)
                border = lerp_color(chip, (60, 70, 110), 0.35) if self.selected else (44, 54, 88)
            draw_panel(surface, r, base, border, 12, width, False)
            draw_piece(surface, (r.x + 28, r.centery), self.icon_code, 0.42)
            color = (TEXT_COLOR if self.selected else (110, 122, 158)) if not on else (
                TEXT_COLOR if self.selected else MUTED_TEXT)
            label = _text(self.label, 17, color, True)
            surface.blit(label, (r.x + 50, r.centery - label.get_height() // 2))
            if self.selected and on:
                _check(surface, (r.right - 24, r.centery), 9, 2)
        elif kind == "mode":
            base = lerp_color(SIDEBAR_CARD, SIDEBAR_CARD_HOVER, max(self.hover, 0.55 if self.selected else 0.0))
            draw_panel(surface, r, base, ACCENT_YELLOW if self.selected else SIDEBAR_BORDER, 16,
                       3 if self.selected else 2)
            badge = pygame.Rect(r.x + 14, r.y + 14, 52, r.h - 28)
            color = SIDE_COLORS[PURPLE if self.icon_code > 0 else GREEN]
            pygame.draw.rect(surface, INK, badge.move(0, 2), border_radius=10)
            pygame.draw.rect(surface, tuple(int(c * 0.32) for c in color), badge, border_radius=10)
            pygame.draw.rect(surface, color, badge, 2, border_radius=10)
            draw_piece(surface, badge.center, self.icon_code, 0.5)
            surface.blit(_text(self.label, 20, TEXT_COLOR, True), (r.x + 84, r.y + 14))
            if self.subtitle:
                surface.blit(_text(self.subtitle, 13, MUTED_TEXT, False), (r.x + 84, r.y + 42))
            if self.selected:
                _check(surface, (r.right - 28, r.centery), 11, 3)
        elif kind == "outline":
            draw_panel(surface, r, lerp_color(SIDEBAR_CARD, SIDEBAR_CARD_HOVER, self.hover), PANEL_CREAM, 14, 2, False)
            _centered(surface, self.label, 18, r.center, TEXT_COLOR)
        else:
            draw_panel(surface, r, (19, 25, 48) if not on else lerp_color(SIDEBAR_CARD, SIDEBAR_CARD_HOVER, self.hover),
                       SIDEBAR_BORDER, 10, 2, False)
            label = _text(self.label, 15, TEXT_COLOR if on else (88, 98, 134), True)
            surface.blit(label, (r.x + 16, r.centery - label.get_height() // 2))
            if self.shortcut:
                key = _text(self.shortcut, 12, PANEL_CREAM if on else (70, 78, 108), True)
                bg = pygame.Rect(r.right - 26 - key.get_width(), r.centery - 11, key.get_width() + 12, 22)
                pygame.draw.rect(surface, INK, bg, border_radius=6)
                pygame.draw.rect(surface, SIDEBAR_BORDER if on else (40, 48, 78), bg, 1, border_radius=6)
                surface.blit(key, (bg.x + 6, bg.centery - key.get_height() // 2))


class Menu:
    def __init__(self, sounds=None):
        self.sounds, self.mode, self.depth, self.side, self.time = sounds, "pvp", 3, PURPLE, 0.0
        self.background = vertical_gradient((WIDTH, HEIGHT), (29, 38, 82), (12, 16, 34))
        self.background.blit(make_scanlines((WIDTH, HEIGHT)), (0, 0))
        self._fx = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        x, y, w = 270, 190, 520
        self.card_rect = pygame.Rect(x, y, w, 600)
        self.mode_buttons = [
            Button((x + 40, y + 60, w - 80, 76), "Player vs Player", "mode:pvp", "mode",
                   "Two players · hot-seat", selected=True, icon_code=PURPLE * GENERAL),
            Button((x + 40, y + 146, w - 80, 76), "Player vs AI", "mode:cpu", "mode",
                   "Beat the minimax general", icon_code=GREEN * GENERAL),
        ]
        start = x + (w - 420) // 2
        self.difficulty_buttons = [
            Button((start + i * 144, y + 262, 132, 40), DIFFICULTIES[d], f"depth:{d}", "pill",
                   selected=d == self.depth) for i, d in enumerate((2, 3, 4))
        ]
        side_w = (w - 92) // 2
        self.side_buttons = [
            Button((x + 40, y + 342, side_w, 46), "Purple", "side:purple", "color",
                   selected=True, icon_code=PURPLE * GENERAL),
            Button((x + 52 + side_w, y + 342, side_w, 46), "Green", "side:green", "color",
                   icon_code=GREEN * GENERAL),
        ]
        self.start_button = Button((x + 40, y + 410, w - 80, 62), "Start Game", "start", "primary")
        self.saved_button = Button((x + 40, y + 478, w - 80, 46), "Saved Games", "saved", "outline", shortcut="G")
        self.buttons = [*self.mode_buttons, *self.difficulty_buttons, *self.side_buttons,
                        self.start_button, self.saved_button]

    def _sync(self):
        for b in self.mode_buttons:
            b.selected = b.action == f"mode:{self.mode}"
        for b in self.difficulty_buttons:
            b.selected, b.enabled = int(b.action[6:]) == self.depth, self.mode == "cpu"
        side = self.side if self.mode == "cpu" else PURPLE
        for b in self.side_buttons:
            b.selected, b.enabled = b.action == ("side:purple" if side == PURPLE else "side:green"), self.mode == "cpu"
        self.start_button.label = ("Start Match · PvP" if self.mode == "pvp"
                                   else f"Play vs AI · {DIFFICULTIES[self.depth]}")

    def _start_action(self):
        return ("start", self.mode, self.depth, self.side if self.mode == "cpu" else PURPLE)

    def update(self, dt, mouse_pos):
        self.time += dt
        self._sync()
        for b in self.buttons:
            b.update(dt, mouse_pos)

    def handle_event(self, event):
        self._sync()
        click = self.sounds.play if self.sounds else (lambda _name: None)
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_1:
                self.mode = "pvp"
            elif event.key == pygame.K_2:
                self.mode = "cpu"
            elif event.key in (pygame.K_3, pygame.K_4, pygame.K_5):
                self.depth = event.key - pygame.K_1
            elif event.key == pygame.K_c and self.mode == "cpu":
                self.side = -self.side
                click("click")
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self._sync()
                return self._start_action()
            elif event.key == pygame.K_g:
                click("click")
                return ("saved",)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            if self.mode_buttons[0].hit(pos) or self.mode_buttons[1].hit(pos):
                self.mode = "pvp" if self.mode_buttons[0].hit(pos) else "cpu"
                click("click")
            else:
                if self.mode == "cpu":
                    for b in self.difficulty_buttons + self.side_buttons:
                        if b.hit(pos):
                            if b.kind == "pill":
                                self.depth = int(b.action[6:])
                            else:
                                self.side = PURPLE if b.action == "side:purple" else GREEN
                            click("click")
                if self.saved_button.hit(pos):
                    click("click")
                    return ("saved",)
                if self.start_button.hit(pos):
                    click("click")
                    self._sync()
                    return self._start_action()
        self._sync()
        return None

    def draw(self, surface, mouse_pos):
        surface.blit(self.background, (0, 0))
        self._fx.fill((0, 0, 0, 0))
        t = self.time
        for cx, cy, color, radius, width, phase, inner_r in (
            (150, 835, ACCENT, 340, 48, 0.0, 210), (915, 850, ACCENT_BLUE, 370, 52, 2.0, 225),
        ):
            x = int(cx + math.sin(t * 0.5 + phase) * 18)
            for r, alpha, stroke in ((radius, 26, 0), (radius - 35, 74, width), (inner_r, 46, 20)):
                pygame.draw.circle(self._fx, (*color, alpha), (x, cy), r, stroke)
        for x, y, color, phase in ((80, 190, ACCENT_YELLOW, 0.0), (980, 170, ACCENT, 1.1),
                                   (120, 520, ACCENT_BLUE, 2.0), (950, 540, ACCENT_YELLOW, 0.6),
                                   (960, 80, ACCENT_GREEN, 2.7), (70, 700, ACCENT_YELLOW, 3.4)):
            cy = int(y + math.sin(t * 1.4 + phase) * 12)
            pygame.draw.polygon(self._fx, (*color, 200), [(x, cy - 7), (x + 7, cy), (x, cy + 7), (x - 7, cy)])
        surface.blit(self._fx, (0, 0))
        for code, x, y, scale, phase in (
            (PURPLE * GENERAL, 112, 300, 1.0, 0.0), (GREEN * HORSE, 938, 310, 0.92, 1.4),
            (GREEN * CANNON, 140, 635, 0.8, 2.4), (PURPLE * CHARIOT, 925, 650, 1.05, 0.8),
            (GREEN * SOLDIER, 955, 105, 0.62, 3.0), (PURPLE * ADVISOR, 75, 470, 0.62, 1.9),
        ):
            draw_piece(surface, (x, int(y + math.sin(t * 1.1 + phase) * 13)), code, scale)
        draw_text(surface, "CHINESE CHESS", 76, (WIDTH // 2, 88), PANEL_CREAM, True, INK, ACCENT,
                  "center", (6, 7), 3)
        for i, color in enumerate((ACCENT, ACCENT_YELLOW, ACCENT_BLUE, ACCENT_GREEN)):
            block = pygame.Rect(WIDTH // 2 - 128 + i * 66, 140, 56, 8)
            pygame.draw.rect(surface, INK, block.move(0, 3), border_radius=4)
            pygame.draw.rect(surface, color, block, border_radius=4)
        draw_text(surface, "HIGH-STAKES ARCADE XIANGQI", 15, (WIDTH // 2, 170), MUTED_TEXT, True, anchor="center")
        draw_panel(surface, self.card_rect, (24, 32, 62), PANEL_CREAM, 20, 3)
        pygame.draw.rect(surface, ACCENT_YELLOW, (self.card_rect.x + 28, self.card_rect.y + 14, 68, 5), border_radius=3)
        draw_text(surface, "CHOOSE GAME MODE", 20, (self.card_rect.x + 40, self.card_rect.y + 27),
                  ACCENT_YELLOW, True, INK, anchor="midleft", outline_width=1)
        for button in self.mode_buttons + self.difficulty_buttons + self.side_buttons:
            button.draw(surface, mouse_pos)
        diff = _text("AI DIFFICULTY", 13, ACCENT_YELLOW, True).copy()
        diff.set_alpha(255 if self.mode == "cpu" else 130)
        surface.blit(diff, (self.card_rect.x + 40, self.card_rect.y + 238))
        draw_text(surface, "YOUR SIDE" if self.mode == "cpu" else "PURPLE MOVES FIRST", 13,
                  (self.card_rect.x + 40, self.card_rect.y + 318), ACCENT_YELLOW, True)
        self.start_button.draw(surface, mouse_pos)
        self.saved_button.draw(surface, mouse_pos)
        draw_text(surface, "Purple moves first. Checkmate or stalemate wins." if self.mode == "pvp"
                  else "Your chosen side sits at the bottom; Purple always moves first.", 12,
                  (self.card_rect.centerx, self.card_rect.y + 556), MUTED_TEXT, anchor="center")
        draw_text(surface, "1 PvP  ·  2 vs AI  ·  3/4/5 Difficulty  ·  C Side  ·  Enter Start  ·  "
                  "G Saved  ·  M Mute",
                  13, (WIDTH // 2, HEIGHT - 30), (133, 148, 190), True, anchor="center")


class HUD:
    def __init__(self, sounds=None):
        self.sounds, self.time = sounds, 0.0
        x, width = SIDEBAR_X + 18, SIDEBAR_WIDTH - 36
        self.mode_rect, self.army_rect = pygame.Rect(x, 16, width, 64), pygame.Rect(x, 90, width, 176)
        self.status_rect, self.history_rect = pygame.Rect(x, 274, width, 94), pygame.Rect(x, 584, width, 238)
        self.undo_button = Button((x, 376, width, 44), "Undo Move", "undo", shortcut="U")
        self.restart_button = Button((x, 426, width, 44), "Restart", "restart", shortcut="R")
        self.menu_button = Button((x, 476, width, 44), "Main Menu", "menu", shortcut="Esc")
        self.sound_button = Button((x, 526, width, 44), "Sound: On", "mute", shortcut="M")
        self.buttons = [self.undo_button, self.restart_button, self.menu_button, self.sound_button]
        self._sidebar = pygame.Surface((SIDEBAR_WIDTH, HEIGHT), pygame.SRCALPHA)
        self._sidebar.fill((*SIDEBAR_BG, 255))
        self._sidebar.blit(make_scanlines((SIDEBAR_WIDTH, HEIGHT)), (0, 0))

    def update(self, dt, mouse_pos, game):
        self.time += dt
        self.undo_button.enabled = bool(game.snapshots)
        self.sound_button.label = self.sounds.label if self.sounds else "Sound: Off"
        for b in self.buttons:
            b.update(dt, mouse_pos)

    def button_action(self, pos, game):
        self.undo_button.enabled = bool(game.snapshots)
        return next((b.action for b in self.buttons if b.hit(pos)), None)

    def draw(self, surface, game, mode, depth, mouse_pos, ai_thinking=False, ai_depth=3,
             human_side=PURPLE):
        surface.blit(self._sidebar, (SIDEBAR_X, 0))
        pygame.draw.line(surface, PANEL_CREAM, (SIDEBAR_X, 0), (SIDEBAR_X, HEIGHT), 3)
        for rect, title in ((self.mode_rect, "MODE"), (self.army_rect, "ARMY"),
                            (self.status_rect, "STATUS"), (self.history_rect, "MOVE HISTORY")):
            draw_panel(surface, rect, SIDEBAR_CARD, SIDEBAR_BORDER, 12, 2, False)
            draw_text(surface, title, 11, (rect.x + 14, rect.y + 10), ACCENT_YELLOW, True)
        draw_text(surface, "Local · PvP" if mode == "pvp" else
                  f"vs AI · {DIFFICULTIES.get(depth, 'Custom')} · {color_name(human_side)}",
                  14, (self.mode_rect.x + 14, self.mode_rect.y + 30), TEXT_COLOR, True)
        for i, side in enumerate((PURPLE, GREEN)):
            y, left = self.army_rect.y + 34 + i * 68, game.board.piece_count(side)
            draw_piece_icon(surface, (self.army_rect.x + 28, y + 18), side, 13)
            tag = (("(You)" if side == human_side else "(AI)") if mode == "cpu" else "")
            draw_text(surface, f"{color_name(side)} {tag}".strip(), 14, (self.army_rect.x + 50, y), TEXT_COLOR, True)
            draw_text(surface, f"{left} left · {16 - left} captured", 11, (self.army_rect.x + 50, y + 21), MUTED_TEXT)
            bar = pygame.Rect(self.army_rect.x + 14, y + 46, self.army_rect.width - 28, 10)
            pygame.draw.rect(surface, INK, bar, border_radius=5)
            pygame.draw.rect(surface, SIDEBAR_BORDER, bar, 1, border_radius=5)
            fill = int((bar.w - 2) * max(0, left) / 16)
            if fill > 0:
                pygame.draw.rect(surface, SIDE_COLORS[side], (bar.x + 1, bar.y + 1, fill, 8), border_radius=4)
        in_check = game.board.in_check(game.turn)
        if ai_thinking:
            status, status_color = f"AI thinking{'.' * (1 + int(self.time * 3) % 3)}", SIDE_COLORS[-human_side]
            sub = f"Searching depth {ai_depth}"
        elif in_check:
            status, status_color = "CHECK!", CHECK_COLOR
            sub = "AI is in check" if mode == "cpu" and game.turn != human_side else "Escape the check!"
        else:
            status, status_color = f"{color_name(game.turn)} to move", SIDE_COLORS[game.turn]
            sub = (("Your move" if game.turn == human_side else "AI to move") if mode == "cpu" else "Local match")
        draw_text(surface, status, 19, (self.status_rect.x + 14, self.status_rect.y + 34),
                  status_color, True, INK, outline_width=1)
        draw_text(surface, sub, 12, (self.status_rect.x + 14, self.status_rect.y + 65), MUTED_TEXT)
        for b in self.buttons:
            b.draw(surface, mouse_pos)
        if not game.history:
            draw_text(surface, "No moves yet — ante up!", 12, (self.history_rect.x + 14, self.history_rect.y + 38), MUTED_TEXT)
        else:
            entries, first = game.history[-9:], max(1, len(game.history) - 8)
            for i, entry in enumerate(entries):
                y = self.history_rect.y + 36 + i * 21
                if i % 2 == 0:
                    pygame.draw.rect(surface, (23, 31, 58), (self.history_rect.x + 8, y - 1,
                                                             self.history_rect.width - 16, 20), border_radius=4)
                draw_text(surface, f"{first + i}.", 11, (self.history_rect.x + 12, y), (110, 126, 170))
                pygame.draw.circle(surface, INK, (self.history_rect.x + 44, y + 9), 7)
                pygame.draw.circle(surface, SIDE_COLORS[entry["side"]], (self.history_rect.x + 44, y + 9), 5)
                color = ACCENT_YELLOW if entry.get("capture") else (CHECK_COLOR if entry.get("check") else TEXT_COLOR)
                draw_text(surface, entry["text"], 13, (self.history_rect.x + 56, y), color,
                          bool(entry.get("capture") or entry.get("check")))
        for i, line in enumerate(("Click a piece, then a point.", "Checkmate or stalemate wins.",
                                  "Undo rewinds your turn.")):
            draw_text(surface, line, 10, (SIDEBAR_X + 18, 838 + i * 16), MUTED_TEXT if i == 0 else (128, 143, 186))


def _draw_draw_emblem(surface, center, radius):
    cx, cy = center
    for r, dy, color, width in ((radius + 5, 2, INK, 0), (radius + 4, 0, PANEL_CREAM, 0),
                                (radius, 0, WARNING_COLOR, 0), (radius, 0, INK, 2)):
        pygame.draw.circle(surface, color, (cx, cy + dy), r, width)
    text = glyph_font(int(radius * 1.15)).render("和", True, INK)
    surface.blit(text, text.get_rect(center=(cx, cy - 1)))


class ResultScreen:
    def __init__(self):
        self.visible, self.time, self.result, self.move_count, self.save_status = False, 0.0, None, 0, ""
        self.confetti = Confetti(WIDTH, HEIGHT)
        card = self.card_rect = pygame.Rect(250, 150, 560, 560)
        self.play_again_button = Button((card.x + 50, card.y + 296, card.w - 100, 54), "Play Again", "play_again", "primary")
        self.save_button = Button((card.x + 50, card.y + 356, card.w - 100, 44), "Save Game", "save", "outline")
        self.menu_button = Button((card.x + 50, card.y + 408, card.w - 100, 44), "Main Menu", "menu", "outline")
        self.buttons = [self.play_again_button, self.save_button, self.menu_button]
        self._overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self._overlay.fill((6, 9, 22, 196))
        self._overlay.blit(make_scanlines((WIDTH, HEIGHT)), (0, 0))

    def show(self, result, move_count):
        self.result, self.move_count, self.visible, self.time = result, move_count, True, 0.0
        self.save_status = ""
        self.save_button.enabled, self.save_button.label = True, "Save Game"
        self.confetti = Confetti(WIDTH, HEIGHT)
        if not result.get("is_draw"):
            self.confetti.burst(110)
        for b in self.buttons:
            b.hover = 0.0

    def mark_saved(self, text, ok=True):
        self.save_status = (text, ok)
        self.save_button.enabled, self.save_button.label = False, "Saved ✓"

    def hide(self):
        self.visible = False

    def update(self, dt, mouse_pos):
        if self.visible:
            self.time += dt
            self.confetti.update(dt)
            for b in self.buttons:
                b.update(dt, mouse_pos)

    def handle_event(self, event):
        if not self.visible:
            return None
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                return "play_again"
            if event.key == pygame.K_ESCAPE:
                return "menu"
            if event.key == pygame.K_s and self.save_button.enabled:
                return "save"
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            return next((b.action for b in self.buttons if b.hit(event.pos)), None)
        return None

    def draw(self, surface, mouse_pos=None):
        if not self.visible or self.result is None:
            return
        mouse_pos = mouse_pos or pygame.mouse.get_pos()
        surface.blit(self._overlay, (0, 0))
        self.confetti.draw(surface)
        accent, card, res = self.result["accent"], self.card_rect, self.result
        draw_panel(surface, card, (25, 33, 64), accent, 22, 4)
        pygame.draw.rect(surface, ACCENT_YELLOW, (card.x + 28, card.y + 14, 76, 6), border_radius=3)
        pulse = 1.0 + 0.04 * math.sin(self.time * 3.0)
        if res.get("is_draw"):
            _draw_draw_emblem(surface, (card.centerx, card.y + 74), int(30 * pulse))
        else:
            draw_piece(surface, (card.centerx, card.y + 74), res["side"] * GENERAL, 1.05 * pulse)
        draw_text(surface, res["title"], 46, (card.centerx, card.y + 142), PANEL_CREAM, True, INK, accent,
                  "center", (4, 5), 2)
        draw_text(surface, res["subtitle"], 20, (card.centerx, card.y + 192), TEXT_COLOR, True, anchor="center")
        draw_text(surface, res["detail"], 14, (card.centerx, card.y + 224), MUTED_TEXT, anchor="center")
        draw_text(surface, f"TOTAL MOVES: {self.move_count}", 13, (card.centerx, card.y + 260),
                  ACCENT_YELLOW, True, anchor="center")
        for b in self.buttons:
            b.draw(surface, mouse_pos)
        if self.save_status:
            text, ok = self.save_status
            draw_text(surface, text, 11, (card.centerx, card.y + 468),
                      ACCENT_GREEN if ok else WARNING_COLOR, anchor="center")
        draw_text(surface, "S: save game  ·  Enter: play again  ·  Esc: main menu", 12,
                  (card.centerx, card.bottom - 16), (133, 148, 190), anchor="center")


def reset_caches():
    """Drop Font/Surface caches before pygame.quit() so a later re-init is safe."""
    global _FONT_NAME
    _FONTS.clear()
    _FONT_NAME = None
    _text_surface.cache_clear()
    make_scanlines.cache_clear()


def _record_mode_label(record):
    if record.get("mode") == "pvp":
        return "Local · PvP"
    side = record.get("human_side")
    side_name = SIDE_NAMES.get(side, "Purple")
    return f"vs AI · {DIFFICULTIES.get(record.get('depth'), 'Custom')} · {side_name}"


def _record_date(record):
    return str(record.get("saved_at", "")).replace("T", " ")[:16]


class SavedGamesScreen:
    VISIBLE_ROWS = 6

    def __init__(self):
        self.records, self.selected, self.time = [], 0, 0.0
        self._bg = None
        card = self.card_rect = pygame.Rect(170, 150, 720, 590)
        self.back_button = Button((card.centerx - 140, card.bottom - 66, 280, 46), "Back", "back", "outline")

    def _background(self):
        if self._bg is None:
            self._bg = vertical_gradient((WIDTH, HEIGHT), (29, 38, 82), (12, 16, 34))
            self._bg.blit(make_scanlines((WIDTH, HEIGHT)), (0, 0))
        return self._bg

    def show(self, records, mouse_pos=(0, 0)):
        self.records, self.selected, self.time = list(records), 0, 0.0
        self.back_button.hover = 0.0

    def _window_start(self):
        n = len(self.records)
        if n <= self.VISIBLE_ROWS:
            return 0, n
        start = max(0, min(self.selected - self.VISIBLE_ROWS // 2, n - self.VISIBLE_ROWS))
        return start, start + self.VISIBLE_ROWS

    def row_rect(self, position):
        return pygame.Rect(self.card_rect.x + 28, self.card_rect.y + 34 + position * 78,
                           self.card_rect.width - 56, 68)

    def update(self, dt, mouse_pos):
        self.time += dt
        self.back_button.update(dt, mouse_pos)

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return "back"
            if self.records and event.key in (pygame.K_UP, pygame.K_DOWN):
                delta = -1 if event.key == pygame.K_UP else 1
                self.selected = max(0, min(len(self.records) - 1, self.selected + delta))
            elif self.records and event.key in (pygame.K_RETURN, pygame.K_SPACE):
                return ("open", self.records[self.selected])
        elif event.type == pygame.MOUSEWHEEL and self.records:
            self.selected = max(0, min(len(self.records) - 1, self.selected - event.y))
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.back_button.hit(event.pos):
                return "back"
            start, end = self._window_start()
            for position, index in enumerate(range(start, end)):
                if self.row_rect(position).collidepoint(event.pos):
                    self.selected = index
                    return ("open", self.records[index])
        return None

    def draw(self, surface, mouse_pos):
        surface.blit(self._background(), (0, 0))
        draw_text(surface, "SAVED GAMES", 52, (WIDTH // 2, 68), PANEL_CREAM, True, INK, ACCENT,
                  "center", (4, 5), 3)
        draw_text(surface, "Review finished games and step through their moves", 14,
                  (WIDTH // 2, 114), MUTED_TEXT, True, anchor="center")
        draw_panel(surface, self.card_rect, (24, 32, 62), PANEL_CREAM, 20, 3)
        pygame.draw.rect(surface, ACCENT_YELLOW,
                         (self.card_rect.x + 28, self.card_rect.y + 16, 68, 5), border_radius=3)
        if not self.records:
            draw_text(surface, "No saved games yet.", 24, (self.card_rect.centerx, self.card_rect.y + 190),
                      TEXT_COLOR, True, anchor="center")
            draw_text(surface, "Finish a game and press Save Game on the result screen.", 13,
                      (self.card_rect.centerx, self.card_rect.y + 232), MUTED_TEXT, anchor="center")
        else:
            start, end = self._window_start()
            for position, index in enumerate(range(start, end)):
                record, rect = self.records[index], self.row_rect(position)
                result = record.get("result", {})
                side, is_draw = result.get("side"), bool(result.get("is_draw")) or result.get("side") is None
                accent = WARNING_COLOR if is_draw else SIDE_COLORS.get(side, ACCENT)
                selected = index == self.selected
                draw_panel(surface, rect, SIDEBAR_CARD_HOVER if selected else (24, 32, 62),
                           accent if selected else SIDEBAR_BORDER, 12, 3 if selected else 1, False)
                if is_draw:
                    _draw_draw_emblem(surface, (rect.x + 38, rect.centery), 16)
                else:
                    draw_piece_icon(surface, (rect.x + 38, rect.centery), side, 17)
                draw_text(surface, result.get("title", "Finished game"), 17, (rect.x + 74, rect.y + 9),
                          TEXT_COLOR, True)
                draw_text(surface, str(result.get("subtitle", "")), 12, (rect.x + 74, rect.y + 33), MUTED_TEXT)
                meta = f"{_record_date(record)} · {_record_mode_label(record)} · {len(record.get('moves', []))} moves"
                draw_text(surface, meta, 10, (rect.x + 74, rect.y + 51), (128, 143, 186))
        self.back_button.draw(surface, mouse_pos)
        if len(self.records) > self.VISIBLE_ROWS:
            draw_text(surface, "↑/↓ select  ·  Enter open  ·  Esc back", 12,
                      (WIDTH // 2, HEIGHT - 24), (133, 148, 190), True, anchor="center")
        else:
            draw_text(surface, "Click or press Enter to open  ·  Esc back", 12,
                      (WIDTH // 2, HEIGHT - 24), (133, 148, 190), True, anchor="center")


class ReplayScreen:
    def __init__(self):
        self.time = 0.0
        x, width = SIDEBAR_X + 18, SIDEBAR_WIDTH - 36
        self.info_rect = pygame.Rect(x, 16, width, 118)
        self.step_rect = pygame.Rect(x, 144, width, 74)
        self.history_rect = pygame.Rect(x, 392, width, 420)
        half = (width - 12) // 2
        self.first_button = Button((x, 230, half, 42), "First", "first")
        self.prev_button = Button((x + half + 12, 230, half, 42), "Prev", "prev")
        self.next_button = Button((x, 280, half, 42), "Next", "next")
        self.last_button = Button((x + half + 12, 280, half, 42), "Last", "last")
        self.back_button = Button((x, 330, width, 42), "Back", "back")
        self.buttons = [self.first_button, self.prev_button, self.next_button, self.last_button, self.back_button]
        self._sidebar = pygame.Surface((SIDEBAR_WIDTH, HEIGHT), pygame.SRCALPHA)
        self._sidebar.fill((*SIDEBAR_BG, 255))
        self._sidebar.blit(make_scanlines((SIDEBAR_WIDTH, HEIGHT)), (0, 0))

    def _sync_buttons(self, step, total):
        self.first_button.enabled = self.prev_button.enabled = step > 0
        self.next_button.enabled = self.last_button.enabled = step < total

    def show(self):
        self.time = 0.0
        for button in self.buttons:
            button.hover = 0.0

    def update(self, dt, mouse_pos, step, total):
        self.time += dt
        self._sync_buttons(step, total)
        for button in self.buttons:
            button.update(dt, mouse_pos)

    def button_action(self, pos, step, total):
        self._sync_buttons(step, total)
        return next((b.action for b in self.buttons if b.hit(pos)), None)

    def handle_event(self, event, step, total):
        if event.type == pygame.KEYDOWN:
            return {pygame.K_LEFT: "prev", pygame.K_RIGHT: "next", pygame.K_HOME: "first",
                    pygame.K_END: "last", pygame.K_ESCAPE: "back"}.get(event.key)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            return self.button_action(event.pos, step, total)
        return None

    def draw(self, surface, record, step, total, mouse_pos):
        surface.blit(self._sidebar, (SIDEBAR_X, 0))
        pygame.draw.line(surface, PANEL_CREAM, (SIDEBAR_X, 0), (SIDEBAR_X, HEIGHT), 3)
        result = record.get("result", {})
        side, is_draw = result.get("side"), bool(result.get("is_draw")) or result.get("side") is None
        accent = WARNING_COLOR if is_draw else SIDE_COLORS.get(side, ACCENT)

        draw_panel(surface, self.info_rect, SIDEBAR_CARD, SIDEBAR_BORDER, 12, 2, False)
        draw_text(surface, "REPLAY", 11, (self.info_rect.x + 14, self.info_rect.y + 10), ACCENT_YELLOW, True)
        draw_text(surface, result.get("title", "Finished game"), 16, (self.info_rect.x + 14, self.info_rect.y + 30),
                  accent, True, INK, outline_width=1)
        draw_text(surface, str(result.get("subtitle", ""))[:28], 11,
                  (self.info_rect.x + 14, self.info_rect.y + 54), MUTED_TEXT)
        meta = f"{_record_date(record)} · {_record_mode_label(record)}"
        draw_text(surface, meta[:32], 10, (self.info_rect.x + 14, self.info_rect.y + 78), (128, 143, 186))
        draw_text(surface, str(result.get("detail", ""))[:32], 10,
                  (self.info_rect.x + 14, self.info_rect.y + 94), (128, 143, 186))

        draw_panel(surface, self.step_rect, SIDEBAR_CARD, SIDEBAR_BORDER, 12, 2, False)
        draw_text(surface, "STEP", 11, (self.step_rect.x + 14, self.step_rect.y + 10), ACCENT_YELLOW, True)
        draw_text(surface, f"{step} / {total}", 24, (self.step_rect.x + 14, self.step_rect.y + 28),
                  TEXT_COLOR, True)
        draw_text(surface, "moves played" if step != total else "final position", 10,
                  (self.step_rect.x + 14, self.step_rect.y + 56), MUTED_TEXT)

        for button in self.buttons:
            button.draw(surface, mouse_pos)

        draw_panel(surface, self.history_rect, SIDEBAR_CARD, SIDEBAR_BORDER, 12, 2, False)
        draw_text(surface, "MOVES", 11, (self.history_rect.x + 14, self.history_rect.y + 10), ACCENT_YELLOW, True)
        moves = record.get("moves", [])
        if not moves:
            draw_text(surface, "No moves recorded.", 12,
                      (self.history_rect.x + 14, self.history_rect.y + 38), MUTED_TEXT)
        else:
            rows = 17
            start = 0 if total <= rows else max(0, min(step - rows // 2, total - rows))
            for offset, index in enumerate(range(start, min(start + rows, total))):
                entry, y = moves[index], self.history_rect.y + 36 + offset * 21
                if index % 2 == 0:
                    pygame.draw.rect(surface, (23, 31, 58), (self.history_rect.x + 8, y - 1,
                                                             self.history_rect.width - 16, 20), border_radius=4)
                applied = index < step
                draw_text(surface, f"{index + 1}.", 11, (self.history_rect.x + 10, y),
                          (110, 126, 170) if applied else (80, 92, 132))
                pygame.draw.circle(surface, INK, (self.history_rect.x + 40, y + 9), 7)
                pygame.draw.circle(surface, SIDE_COLORS[entry.get("side", PURPLE)],
                                   (self.history_rect.x + 40, y + 9), 5)
                if applied:
                    color = ACCENT_YELLOW if entry.get("capture") else (
                        CHECK_COLOR if entry.get("check") else TEXT_COLOR)
                else:
                    color = (104, 116, 158)
                draw_text(surface, entry.get("text", ""), 13, (self.history_rect.x + 52, y), color,
                          applied and bool(entry.get("capture") or entry.get("check")))
        for i, line in enumerate(("←/→ step  ·  Home/End jump.", "Moves after this step are dimmed.",
                                  "Esc: back to saved games.")):
            draw_text(surface, line, 10, (SIDEBAR_X + 18, 838 + i * 16), MUTED_TEXT if i == 0 else (128, 143, 186))
