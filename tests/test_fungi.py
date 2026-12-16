"""Fungal turnover, reciprocal interactions, and graph-reference safety."""

import math
import pickle
import unittest

from terminal_cells import World, render
from terminal_cells import fungi
from terminal_cells.geometry import Target
from terminal_cells.models import Bacterium, Cell, Hypha, Nutrient, State, STEP
from terminal_cells.styles import RenderOptions, get_style
from terminal_cells.capabilities import RenderCapabilities
from terminal_cells.style_checks import check_style
from terminal_cells.scenes import still_current


class FungalEcologyTests(unittest.TestCase):
    def world(self):
        world = World(120, 40, 42, rare_events=False, microscope_events=False)
        world.cells.clear()
        world.bacteria.clear()
        world.nutrients.clear()
        world.hyphae = [Hypha([(40, 40), (43, 40), (46, 40)], [(0, 1), (1, 2)], [(2, 0)], math.inf)]
        world.current = still_current
        world.complement.enabled = False
        world.phages.clear()
        world.replenish_at = world.phage_replenish_at = math.inf
        world.nutrient_at = world.fungal_arrival_at = world.large_arrival_at = math.inf
        return world

    def age(self, world, seconds):
        for _ in range(round(seconds / STEP)):
            world.time += STEP
            fungi.update(world, STEP)

    def test_old_starved_compartments_fade_then_reclaim_network_slot(self):
        world = self.world()
        self.age(world, fungi.OLD_AGE + 1)
        self.assertTrue(world.hyphae[0].decay)
        self.age(world, fungi.DECAY_TIME + 1)
        self.assertFalse(world.hyphae)
        self.assertTrue(world.nutrients)
        world._add_hypha((20, 20))
        self.assertEqual(len(world.hyphae), 1)

    def test_connected_food_sustains_old_network_but_cut_does_not_transmit_food(self):
        world = self.world()
        hypha = world.hyphae[0]
        fungi.sync(hypha)
        hypha.ages = [500] * 3
        hypha.hunger = [70, 70, 70]
        world.nutrients = [Nutrient(46, 40, 4)]
        fungi.update(world, STEP)
        self.assertFalse(hypha.decay)
        self.assertEqual(hypha.hunger, [0, 0, 0])
        hypha.edges.remove((1, 2))
        hypha.hunger = [70, 70, 70]
        fungi.update(world, STEP)
        self.assertIn(1, hypha.decay)
        self.assertNotIn(2, hypha.decay)

    def test_compaction_detaches_riders_and_invalidates_old_selection(self):
        world = self.world()
        hypha = world.hyphae[0]
        selected = Target("hypha", hypha, (0, 1))
        rider = Bacterium(
            1, 44, 41, 0, 1, "rod", 999, 999, rail=0, rail_from=1, rail_to=2, rail_until=999
        )
        world.bacteria = {1: rider}
        fungi.remove_segments(world, hypha, {1})
        self.assertIsNone(rider.rail)
        self.assertFalse(selected.alive(world))
        remaining = world.hyphae[0]
        self.assertEqual(len(remaining.nodes), 2)
        self.assertEqual(remaining.edges, [(0, 1)])
        self.assertEqual(len(remaining.ages), len(remaining.nodes))

    def test_neutrophil_approaches_and_damages_only_contacted_compartment(self):
        world = self.world()
        cell = Cell(0, 27, 40, 10, 0, 0, kind="neutrophil", divide_at=math.inf)
        world.cells = [cell]
        start = cell.x
        for _ in range(600):
            world.time += STEP
            world._update_cell(cell, STEP)
            fungi.update(world, STEP)
        self.assertGreater(cell.x, start)
        self.assertTrue(any(h.decay for h in world.hyphae))
        self.assertEqual(cell.state, State.WANDER)
        self.assertEqual(world.engulfed, 0)
        self.assertLessEqual(sum(len(h.decay) for h in world.hyphae), 1)

    def test_macrophage_and_dividing_neutrophil_do_not_attack_long_filaments(self):
        world = self.world()
        cell = Cell(0, 27, 40, 10, 0, 0)
        self.assertIsNone(fungi.immune_target(world, cell))
        cell.kind, cell.state = "neutrophil", State.DIVIDE
        self.assertIsNone(fungi.immune_target(world, cell))

    def test_damaged_wall_extends_local_immune_recognition(self):
        world = self.world()
        cell = Cell(0, 3, 40, 10, 0, 0, kind="neutrophil")
        self.assertIsNone(fungi.immune_target(world, cell))
        world.hyphae[0].damage[1] = 0.3
        self.assertIsNotNone(fungi.immune_target(world, cell))

    def test_antagonist_attaches_then_causes_local_lysis(self):
        world = self.world()
        rod = Bacterium(
            4, 41, 41.6, 0, 1, "rod", 999, 999, rail=0, rail_from=0, rail_to=1, rail_until=999
        )
        world.bacteria = {4: rod}
        for _ in range(1200):
            world.time += STEP
            world._microbe_behavior(rod, STEP)
            fungi.update(world, STEP)
        self.assertTrue(world.hyphae[0].decay)
        self.assertGreater(rod.fed_until, 0)
        self.assertNotIn(2, world.hyphae[0].decay)

    def test_other_rod_uses_highway_without_damage_and_infection_stops_attack(self):
        from terminal_cells.models import Infection

        world = self.world()
        rod = Bacterium(
            1, 41, 41.6, 0, 1, "rod", 999, 999, rail=0, rail_from=0, rail_to=1, rail_until=999
        )
        self.assertFalse(fungi.bacterial_contact(world, rod, 5))
        rod.id, rod.infection = 4, Infection(0)
        world._microbe_behavior(rod, STEP)
        self.assertFalse(rod.fungal_feeding)
        self.assertFalse(world.hyphae[0].damage)

    def test_attachment_resists_flow_but_stir_can_displace_it(self):
        world = self.world()
        world.current = lambda x, y: (0.6, 0)
        rod = Bacterium(
            4, 41, 41.6, 0, 1, "rod", 999, 999, rail=0, rail_from=0, rail_to=1, rail_until=999
        )
        world.bacteria = {4: rod}
        for _ in range(150):
            world.update()
        self.assertTrue(rod.fungal_feeding)
        self.assertAlmostEqual(rod.x, 41)
        world.lab.stir(world, rod.x, rod.y)
        for _ in range(60):
            world.update()
        self.assertGreater(math.hypot(rod.x - 41, rod.y - 41.6), 3)
        self.assertFalse(rod.fungal_feeding)

    def test_surviving_tip_grows_again_after_old_nodes_are_reclaimed(self):
        world = self.world()
        hypha = world.hyphae[0]
        fungi.sync(hypha)
        hypha.ages = [500, 500, 0]
        hypha.hunger = [100, 100, 0]
        self.age(world, fungi.DECAY_TIME + 1)
        remaining = world.hyphae[0]
        remaining.grow_at = world.time
        world._update_hyphae()
        self.assertGreater(len(remaining.nodes), 2)

    def test_broken_or_removed_rails_cannot_produce_stale_indices(self):
        world = self.world()
        rod = Bacterium(
            4, 41, 41, 0, 1, "rod", 999, 999, rail=5, rail_from=40, rail_to=41, rail_until=999
        )
        world._microbe_behavior(rod, STEP)
        self.assertFalse(rod.fungal_feeding)
        rod.rail, rod.rail_from, rod.rail_to = 0, 40, 41
        rod.rail_ready = 999
        self.assertIsNone(world._rail_heading(rod))

    def test_resize_detaches_rider_when_network_cap_shrinks(self):
        from copy import deepcopy

        world = self.world()
        world.width, world.height = 400, 320
        world.hyphae += [deepcopy(world.hyphae[0]), deepcopy(world.hyphae[0])]
        rod = Bacterium(
            4, 41, 41, 0, 1, "rod", 999, 999, rail=2, rail_from=0, rail_to=1, fungal_feeding=True
        )
        world.bacteria = {4: rod}
        world.resize(80, 24)
        self.assertEqual(len(world.hyphae), 1)
        self.assertIsNone(rod.rail)
        self.assertFalse(rod.fungal_feeding)

    def test_all_styles_render_local_damage_without_mutating_simulation(self):
        world = self.world()
        world.hyphae[0].damage[1] = 0.5
        world.hyphae[0].decay[2] = 8
        before = pickle.dumps(world.hyphae)
        render(world, True)
        caps = RenderCapabilities(
            unicode=True, colors=256, backgrounds=True, blocks=True, color_pairs=256
        )
        for name in ("classic", "stained", "raster"):
            style = get_style(name)
            frame = check_style(style, world, RenderOptions.resolve(caps, fill=style.default_fill))
            self.assertTrue(frame.pixels)
        self.assertEqual(pickle.dumps(world.hyphae), before)
