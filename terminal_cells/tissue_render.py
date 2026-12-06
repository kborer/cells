"""Canonical tissue silhouettes, sharing the model across all styles."""

import math

from .frame import Ink


def draw_tissue(frame, world, unicode=False):
    from .render import draw_ring

    tissue = world.tissue
    if tissue is None or not tissue.room:
        return
    roles = {"bcell": Ink.PLASMA, "mast": Ink.MAST, "nk": Ink.NK, "abnormal": Ink.ABNORMAL}
    for actor in tissue.actors:
        if actor.phase == "absent":
            continue
        x, y, radius = actor.x, actor.y, actor.radius
        ink = roles[actor.kind]
        draw_ring(frame, x, y, radius, radius, ink, unicode, bg=None)
        if actor.kind == "bcell":
            offset = -radius * 0.4 if actor.phase == "plasma" else 0
            nr = 2 if actor.phase == "plasma" else radius * 0.6
            draw_ring(frame, x + offset, y, nr, nr, ink, unicode, bg=None)
            frame.point(x + offset, y, "@", ink, True)
            if actor.phase in ("activating", "plasma"):
                for dy in (-3, 0, 3):
                    frame.line(x + 1, y + dy, x + 4, y + dy + 1, ink, unicode)
        elif actor.kind == "mast":
            frame.point(x - 1, y, "O", ink)
            load = (
                max(0, 1 - actor.age / 12)
                if actor.phase == "releasing"
                else min(1, actor.age / 60)
                if actor.phase == "recovering"
                else 1
            )
            for i in range(round(10 * load)):
                angle = i * 2.4
                r = 2 + i % 3
                frame.point(x + math.cos(angle) * r, y + math.sin(angle) * r, "o", ink)
            if tissue.signal_age < 24:
                for i in range(10):
                    angle = i * math.tau / 10
                    r = radius + 1 + tissue.signal_age * 0.8
                    frame.point(
                        x + math.cos(angle) * r,
                        y + math.sin(angle) * r,
                        ":" if tissue.signal_age < 12 else ".",
                        ink,
                    )
        elif actor.kind == "nk":
            draw_ring(frame, x - 1, y - 0.5, 2.3, 2.5, ink, unicode, bg=None)
            for dy in (-2, 0, 2):
                frame.point(x + 2, y + dy, ":", ink)
            if actor.phase == "contact":
                target = next((a for a in tissue.actors if a.kind == "abnormal"), None)
                if target is not None:
                    angle = math.atan2(target.y - y, target.x - x)
                    r = radius + 0.5
                    frame.point(
                        x + math.cos(angle) * r,
                        y + math.sin(angle) * r,
                        "*" if actor.age > 3 else ":",
                        ink,
                        True,
                    )
        else:
            frame.point(x, y, "#" if actor.phase in ("shrinking", "blebbing") else "X", ink, True)
            if actor.phase == "blebbing":
                for i in range(6):
                    angle = i * math.tau / 6 + actor.age * 0.07
                    draw_ring(
                        frame,
                        x + math.cos(angle) * radius,
                        y + math.sin(angle) * radius,
                        1.2,
                        1.2,
                        ink,
                        unicode,
                        bg=None,
                    )
    for obj in tissue.antibodies:
        # Paired short strokes distinguish antibodies from fork-shaped phages.
        frame.point(obj.x, obj.y, "⊣" if unicode else "+", Ink.ANTIBODY)
    for obj in world.bacteria.values():
        if obj.antibody > 0 and obj.owner is None:
            from .models import microbe_axes, bacterial_scale

            radius = max(microbe_axes(obj)) * bacterial_scale(obj) + 0.7
            frame.point(obj.x - radius, obj.y, "[", Ink.ANTIBODY)
            frame.point(obj.x + radius, obj.y, "]", Ink.ANTIBODY)
