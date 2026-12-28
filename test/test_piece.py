import unittest

import pygame

from xiangqi.constants import GENERAL, GLYPHS, GREEN, PURPLE
from xiangqi.piece import draw_piece, glyph_font, piece_glyph, piece_surface


class TestPiece(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.font.init()

    def test_glyphs_for_both_sides(self):
        self.assertEqual(piece_glyph(PURPLE * GENERAL), "帥")
        self.assertEqual(piece_glyph(GREEN * GENERAL), "將")
        self.assertEqual(piece_glyph(PURPLE * 4), "傌")
        self.assertEqual(piece_glyph(GREEN * 5), "車")
        self.assertEqual(len(set(GLYPHS.values())), 14)

    def test_glyph_font_covers_every_symbol(self):
        text = "".join(GLYPHS.values()) + "楚河漢界和"
        metrics = glyph_font(30).metrics(text)
        self.assertTrue(all(metric is not None for metric in metrics))

    def test_piece_surface_is_cached_and_draws(self):
        surface = pygame.Surface((140, 140), pygame.SRCALPHA)
        for code in GLYPHS:
            draw_piece(surface, (70, 70), code)
            draw_piece(surface, (70, 70), code, scale=0.6)
        self.assertIs(
            piece_surface(PURPLE * GENERAL),
            piece_surface(PURPLE * GENERAL),
        )
        drawn = pygame.Surface((140, 140), pygame.SRCALPHA)
        draw_piece(drawn, (70, 70), GREEN * GENERAL)
        opaque = any(
            drawn.get_at((x, 70)).a > 0 for x in range(20, 120)
        )
        self.assertTrue(opaque)


if __name__ == "__main__":
    unittest.main()
