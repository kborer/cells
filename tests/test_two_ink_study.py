import unittest

from terminal_cells.frame import Frame, Ink, PALETTES
from tools.two_ink_study import pack, specimens


class TwoInkStudyTests(unittest.TestCase):
    def test_top_and_bottom_ink_survive_in_order(self):
        frame = Frame(5, 3)
        for x in (0, 1, 2):
            frame.put(x, 0, ".", Ink.BACTERIA)
        for x in (1, 3):
            frame.put(x, 1, ".", Ink.MICROBIAL_DNA)
        frame.put(2, 1, ".", Ink.BACTERIA)
        frame.put(4, 2, ".", Ink.MICROBIAL_DNA)
        packed = pack(frame)
        self.assertEqual(packed.plain().splitlines()[0], "▀▀█▄ ")
        self.assertEqual(packed.pixels[1][4].char, "▀")
        colors = dict(zip(Ink, PALETTES["slide"]))
        mixed = packed.pixels[0][1]
        self.assertEqual(
            (mixed.color, mixed.background), (colors[Ink.BACTERIA][0], colors[Ink.MICROBIAL_DNA][0])
        )

    def test_staged_comparison_exercises_mixed_cell(self):
        (_, classic), (_, packed) = specimens()
        self.assertEqual((classic.width, classic.height), (packed.width, packed.height))
        self.assertTrue(
            any(
                p.background is not None and p.color != p.background
                for row in packed.pixels
                for p in row
            )
        )
