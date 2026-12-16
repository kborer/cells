"""Deterministic specimen fixtures for comparing presentations.

These deliberately stage encounters; they are developer demonstrations, not new
population presets for ordinary runs. Time advances through the real simulator.
"""

import math
from dataclasses import dataclass
from types import MappingProxyType

from .models import (
    CELL_RADIUS,
    NEUTROPHIL_RADIUS,
    Drifter,
    BACTERIUM_PADDING,
    STEP,
    Cell,
    Bacterium,
    Infection,
    State,
    Hypha,
)
from .world import World
from .vessel import Fiber


@dataclass(frozen=True)
class SceneSpec:
    description: str
    times: tuple[float, ...]


SCENES = MappingProxyType(
    {
        "blood-smear": SceneSpec(
            "Reference-like blood smear with a neutrophil and red cells", (0, 12)
        ),
        "complement": SceneSpec("Coating, selective pores, and decay", (0, 6, 12, 17, 19, 32)),
        "division": SceneSpec(
            "Nuclear organization through daughter separation", (0, 9, 22, 30, 37, 46, 51)
        ),
        "ingestion": SceneSpec(
            "Contact, enclosure, sealing, and inward transport", (0, 3, 6.9, 9, 12)
        ),
        "infection": SceneSpec(
            "Phage attachment, replication, assembly, and lysis", (0, 5, 10, 18, 22.5, 24.3)
        ),
        "overlap": SceneSpec("Captured cargo beneath its owner's nucleus", (0,)),
        "vessel-rolling": SceneSpec(
            "Neutrophil rolling, adhesion, and junction crossing", (0, 8, 14, 24, 34, 41)
        ),
        "platelet-plug": SceneSpec(
            "Resting platelets activate, spread, and form a fibrin plug", (0, 5, 14, 25)
        ),
        "wound-repair": SceneSpec(
            "Tissue fibroblasts deposit matrix as a local wound closes", (0, 20, 40, 60)
        ),
        "plasma-cell": SceneSpec(
            "B-cell activation, eccentric nucleus, and antibody secretion", (0, 10, 22, 40, 60)
        ),
        "mast-release": SceneSpec(
            "Intact mast-cell degranulation and a fading local signal", (0, 4, 10, 20)
        ),
        "nk-contact": SceneSpec(
            "NK contact, detachment, apoptosis, and engulfment", (0, 6, 14, 26, 36, 56)
        ),
        "crowding": SceneSpec("A dense seeded community", (0, 12)),
        "fungal-attack": SceneSpec("Local extracellular neutrophil attack", (0, 5, 12, 24)),
        "fungal-bacteria": SceneSpec("Rod attachment and local hyphal damage", (0, 15, 38, 55)),
        "fungal-turnover": SceneSpec(
            "Old starved compartments break down and release food", (0, 12, 22, 30)
        ),
    }
)


def still_current(x, y):
    return 0, 0


def make_scene(name: str, *, seed: int = 42, at: float = 0) -> World:
    """Return an independent 100x40 specimen, advanced to simulated seconds.

    A fresh world is built for every call, so styles compare exactly the same
    state. This is a fixture API; staged initial layouts may evolve with artwork.
    """
    if name not in SCENES:
        raise ValueError(f"Unknown comparison scene: {name}")
    if not math.isfinite(at) or not 0 <= at <= 60:
        raise ValueError("Scene time must be finite and between 0 and 60 seconds")
    world = World(
        100,
        40,
        seed,
        density=3 if name in ("crowding", "blood-smear") else 1,
        scene="tissue"
        if name in ("plasma-cell", "mast-release", "nk-contact")
        else "vessel"
        if name in ("vessel-rolling", "platelet-plug", "wound-repair")
        else "blood"
        if name == "blood-smear"
        else "mixed",
        rare_events=False,
        microscope_events=False,
        complement=False,
    )
    if name == "blood-smear":
        world.cells = [
            Cell(0, 50, 40, NEUTROPHIL_RADIUS, 0, 0, kind="neutrophil", divide_at=math.inf)
        ]
        world.bacteria.clear()
        world.hyphae.clear()
        world.phages.clear()
        world.nutrients.clear()
        points = (
            (12, 10),
            (36, 7),
            (65, 10),
            (89, 8),
            (3, 35),
            (22, 27),
            (78, 30),
            (96, 42),
            (12, 61),
            (31, 70),
            (65, 71),
            (85, 62),
            (47, -1),
            (98, 73),
        )
        world.red_cells = [
            Drifter(x, y, i * 0.6, 5 + (i % 3) * 0.3) for i, (x, y) in enumerate(points)
        ]
        world.replenish_at = world.phage_replenish_at = math.inf
        world.nutrient_at = world.fungal_arrival_at = world.large_arrival_at = math.inf
    if name not in ("crowding", "blood-smear"):
        for pool in (
            world.cells,
            world.bacteria,
            world.phages,
            world.red_cells,
            world.debris,
            world.hyphae,
            world.nutrients,
            world.spent_capsids,
            world.bursts,
        ):
            pool.clear()
        world.replenish_at = world.phage_replenish_at = math.inf
        world.nutrient_at = world.fungal_arrival_at = world.large_arrival_at = math.inf
        if world.tissue is not None:
            world.current = still_current
            actors = world.tissue.actors
            if name == "plasma-cell":
                world.tissue.actors = [a for a in actors if a.kind == "bcell"]
                cell = world.tissue.actors[0]
                cell.x, cell.y, cell.next_at = 45, 40, 0
                world.bacteria = {0: Bacterium(0, 55, 40, 0, 0, "rod", math.inf, math.inf)}
                world.next_id = 1
            elif name == "mast-release":
                world.tissue.actors = [a for a in actors if a.kind == "mast"]
                cell = world.tissue.actors[0]
                cell.x, cell.y, cell.next_at = 50, 40, 0
            else:
                world.tissue.actors = [a for a in actors if a.kind in ("nk", "abnormal")]
                for actor in world.tissue.actors:
                    actor.x, actor.y = (33 if actor.kind == "nk" else 50), 40
                world.cells = [Cell(0, 78, 40, 10, 0, 0, divide_at=math.inf)]
                world.next_cell_id = 1
        elif world.vessel is not None:
            world.vessel.next_at = math.inf
            world.vessel.injure(50, 1)
            if name == "vessel-rolling":
                world.cells = [Cell(0, 40, 40, 11, 0, 0, kind="neutrophil")]
                world.next_cell_id = 1
                world.vessel.platelets.clear()
            elif name == "platelet-plug":
                for index, obj in enumerate(world.vessel.platelets):
                    obj.x = 44 + index % 4 * 4
                    obj.y = world.vessel.wall(obj.x, 1) - 8 - index // 4 * 5
            elif name == "wound-repair":
                wound = world.vessel.wound
                wound.age, wound.repair = 40, 0.2
                y = world.vessel.wall(50, 1) + 2.5
                world.vessel.fibers = [
                    Fiber((43, y + i * 0.2), (57, y - i * 0.2)) for i in range(3)
                ]
                for obj in world.vessel.fibroblasts:
                    obj.x = 45
        elif name.startswith("fungal-"):
            from .fungi import sync

            world.current = still_current
            nodes = [(40 + i * 3, 40) for i in range(11)]
            hypha = Hypha(nodes, [(i, i + 1) for i in range(10)], [(10, 0)], math.inf)
            world.hyphae = [hypha]
            if name == "fungal-attack":
                world.cells = [Cell(0, 24, 40, 10, 0, 0, kind="neutrophil", divide_at=math.inf)]
                world.next_cell_id = 1
            elif name == "fungal-bacteria":
                world.bacteria = {
                    4: Bacterium(
                        4,
                        53,
                        41.6,
                        0,
                        1,
                        "rod",
                        math.inf,
                        math.inf,
                        rail=0,
                        rail_from=4,
                        rail_to=5,
                        rail_until=999,
                    )
                }
                world.next_id = 5
            else:
                sync(hypha)
                hypha.ages = [170 + i % 3 for i in range(11)]
                hypha.hunger = [100] * 11
        elif name == "complement":
            world.current = still_current
            world.complement.enabled = True
            world.complement.next_at = math.inf
            for ident, y in enumerate((26, 54)):
                obj = Bacterium(
                    ident, 45, y, 0, 0, "rod", math.inf, math.inf, complement_sensitive=ident == 0
                )
                world.bacteria[ident] = obj
                world.complement.bind(world, obj)
            world.next_id = 2
        elif name == "division":
            world.cells = [
                Cell(0, 50, 40, CELL_RADIUS, 0, 0, state=State.DIVIDE, divide_at=math.inf)
            ]
            world.next_cell_id = 1
        elif name == "ingestion":
            world.cells = [Cell(0, 42, 40, CELL_RADIUS, 0, 0, divide_at=math.inf)]
            world.bacteria = {
                0: Bacterium(
                    0, 42 + CELL_RADIUS + BACTERIUM_PADDING, 40, 0, 0, "coccus", math.inf, math.inf
                )
            }
            world.next_id, world.next_cell_id = 1, 1
        elif name == "infection":
            world.bacteria = {
                0: Bacterium(0, 50, 40, 0, 0, "rod", math.inf, math.inf, infection=Infection())
            }
            world.infections, world.next_id = 1, 1
        elif name == "overlap":
            world.cells = [
                Cell(
                    0,
                    50,
                    40,
                    12,
                    0,
                    0,
                    state=State.ENCLOSE,
                    elapsed=9,
                    target=0,
                    divide_at=math.inf,
                )
            ]
            world.bacteria = {0: Bacterium(0, 47, 40, 0, 0, "rod", math.inf, math.inf, owner=0)}
            world.next_id, world.next_cell_id = 1, 1
    for _ in range(round(at / STEP)):
        world.update()
    return world
