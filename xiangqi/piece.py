"""Candy-chip xiangqi pieces with cached surfaces and CJK glyph fonts."""

import math

import pygame

from .constants import GLYPHS, GREEN, INK, PANEL_CREAM, PIECE_RADIUS, PURPLE, SIDE_COLORS

_FONTS, _SURFACES, _SCALED = {}, {}, {}
_FONT_PATH, _FONT_READY = None, False
_SAMPLE = "".join(GLYPHS.values()) + "楚河漢界和"
_CANDIDATES = ("Hiragino Sans GB", "PingFang SC", "Heiti SC", "STHeiti", "Songti SC",
               "Arial Unicode MS", "Microsoft YaHei", "SimHei", "Noto Sans CJK SC",
               "Noto Sans SC", "WenQuanYi Zen Hei", "Droid Sans Fallback", "Apple SD Gothic Neo")


def _shift(color, amount):
    if amount >= 0:
        return tuple(min(255, int(c + (255 - c) * amount)) for c in color[:3])
    return tuple(max(0, int(c * (1.0 + amount))) for c in color[:3])


def _has_glyphs(path):
    try:
        return all(m is not None for m in pygame.font.Font(path, 20).metrics(_SAMPLE))
    except Exception:
        return False


def _find_font_path():
    global _FONT_PATH, _FONT_READY
    if not _FONT_READY:
        _FONT_READY = True
        if not pygame.font.get_init():
            pygame.font.init()
        names = list(_CANDIDATES)
        try:
            names += pygame.font.get_fonts()
        except Exception:
            pass
        _FONT_PATH = next((p for p in (pygame.font.match_font(n) for n in names)
                           if p and _has_glyphs(p)), None)
    return _FONT_PATH


def glyph_font(size, bold=True):
    font_obj = _FONTS.get((size, bold))
    if font_obj is None:
        path = _find_font_path()
        if path:
            font_obj = pygame.font.Font(path, size)
            if bold:
                font_obj.set_bold(True)
        else:
            if not pygame.font.get_init():
                pygame.font.init()
            font_obj = pygame.font.SysFont("Arial Unicode MS", size, bold=bold)
        _FONTS[(size, bold)] = font_obj
    return font_obj


def piece_glyph(code):
    return GLYPHS[code]


def _build_piece_surface(code):
    color = SIDE_COLORS[PURPLE if code > 0 else GREEN]
    radius, pad = PIECE_RADIUS, 14
    size = (radius + pad) * 2
    cx = cy = size // 2
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.circle(surf, (0, 0, 0, 100), (cx + 2, cy + 6), radius + 4)
    pygame.draw.circle(surf, INK, (cx, cy + 2), radius + 5)
    pygame.draw.circle(surf, PANEL_CREAM, (cx, cy), radius + 4)
    notch = _shift(color, -0.35)
    for i in range(12):
        a = i * math.tau / 12 + math.pi / 12
        pygame.draw.line(surf, notch,
                         (cx + math.cos(a) * (radius + 1), cy + math.sin(a) * (radius + 1)),
                         (cx + math.cos(a) * (radius + 3), cy + math.sin(a) * (radius + 3)), 2)
    pygame.draw.circle(surf, _shift(color, -0.62), (cx, cy), radius + 1)
    steps = max(6, radius // 2)
    for i in range(steps, 0, -1):
        t = i / steps
        offset = int(radius * 0.08 * (1.0 - t))
        pygame.draw.circle(surf, _shift(color, -0.30 + 0.55 * (1.0 - t)),
                           (cx - offset, cy - offset), max(1, int(radius * t)))
    gloss = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.ellipse(gloss, (255, 255, 255, 64),
                        (int(cx - radius * 0.68), int(cy - radius * 0.86),
                         int(radius * 1.05), int(radius * 0.45)))
    surf.blit(gloss, (0, 0))
    face = int(radius * 0.70)
    pygame.draw.circle(surf, _shift(color, -0.55), (cx, cy + 1), face + 3)
    pygame.draw.circle(surf, PANEL_CREAM, (cx, cy), face)
    pygame.draw.circle(surf, _shift(color, -0.35), (cx, cy), face, 2)
    pygame.draw.circle(surf, _shift(color, 0.5), (cx, cy), face - 3, 1)
    glyph = glyph_font(int(radius * 1.04)).render(GLYPHS[code], True, _shift(color, -0.52))
    surf.blit(glyph, glyph.get_rect(center=(cx, cy - 1)))
    return surf


def reset_caches():
    """Drop Font/Surface caches before pygame.quit() so a later re-init is safe."""
    global _FONT_PATH, _FONT_READY
    _FONTS.clear()
    _SURFACES.clear()
    _SCALED.clear()
    _FONT_PATH, _FONT_READY = None, False


def piece_surface(code):
    if code not in _SURFACES:
        _SURFACES[code] = _build_piece_surface(code)
    return _SURFACES[code]


def draw_piece(surface, center, code, scale=1.0):
    base = piece_surface(code)
    if abs(scale - 1.0) > 1e-6:
        bucket = max(1, round(scale * 48))
        key = (code, bucket)
        if key not in _SCALED:
            width, height = base.get_size()
            _SCALED[key] = pygame.transform.smoothscale(
                base, (max(1, width * bucket // 48), max(1, height * bucket // 48)))
        base = _SCALED[key]
    surface.blit(base, base.get_rect(center=(int(center[0]), int(center[1]))))
