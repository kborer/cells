"""Render the same staged rod as classic line art and two-color half blocks."""

from pathlib import Path

from terminal_cells.frame import EMPTY, Frame, Ink, PALETTES
from terminal_cells.models import Bacterium
from terminal_cells.render import draw_bacterium
from terminal_cells.viewport import Grid, projection
from tools.gallery import svg


def pack(frame):
    colors = dict(zip(Ink, PALETTES["slide"]))
    result = Frame(frame.width, (frame.height + 1) // 2, fill=True)
    for y, top in enumerate(frame.pixels[::2]):
        bottom = frame.pixels[2 * y + 1] if 2 * y + 1 < frame.height else [EMPTY] * frame.width
        for x, (a, b) in enumerate(zip(top, bottom)):
            if a.char != " " and b.char != " ":
                if a.ink == b.ink:
                    result.put(x, y, "█", a.ink)
                else:
                    result.indexed(x, y, "▀", colors[a.ink][0], colors[b.ink][0], a.ink)
            elif a.char != " ":
                result.put(x, y, "▀", a.ink)
            elif b.char != " ":
                result.put(x, y, "▄", b.ink)
    return result


def specimens():
    rod = Bacterium(0, 20.2, 16.3, 0, 0, "rod", 999, 999)

    def sample(aspect):
        with projection(Grid(aspect=aspect, scale=0.8)):
            frame = Frame(27, 24 // aspect)
            draw_bacterium(frame, rod, True, 0.5)
            return frame

    return [("Classic / isolated rod", sample(2)), ("Two inks / same rod", pack(sample(1)))]


if __name__ == "__main__":
    Path("docs/two-ink-rod.svg").write_text(svg(specimens(), "slide"))
