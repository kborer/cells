"""Biological vignette progress, physical encounters, and renderer contracts."""

import math
import unittest

from terminal_cells import Bacterium, Cell, STEP, World
from terminal_cells.complement import recognition
from terminal_cells.frame import FILL_INKS, TINT_INKS, Ink, PALETTES
from terminal_cells.geometry import Target, hit_test
from terminal_cells.interaction import describe
from terminal_cells.models import Infection
from terminal_cells.scenes import make_scene
from terminal_cells.style_checks import check_style
from terminal_cells.styles import STYLES, RenderOptions
from terminal_cells.capabilities import RenderCapabilities
from terminal_cells.tissue import Antibody
from tools.endurance import check_world


def advance(world, seconds):
    for _ in range(round(seconds / STEP)):
        world.update()


class TissueTests(unittest.TestCase):
    def test_opt_in_and_small_window_recovery(self):
        self.assertIsNone(World(120, 40, 42).tissue)
        world = World(80, 24, 42, scene="tissue")
        self.assertFalse(world.tissue.actors)
        self.assertIn("100 columns", world.tissue.caption)
        world.resize(120, 40)
        self.assertEqual(len(world.tissue.actors), 4)
        world.resize(20, 8)
        self.assertFalse(world.tissue.actors)
        self.assertFalse(world.tissue.antibodies)
        check_world(world)

    def test_bcell_matures_then_secretes_without_lysing(self):
        world = make_scene("plasma-cell")
        actor = world.tissue.actors[0]
        advance(world, 1)
        self.assertEqual(actor.phase, "activating")
        advance(world, 21)
        self.assertEqual(actor.phase, "plasma")
        self.assertEqual(actor.radius, 7)
        advance(world, 40)
        self.assertGreater(world.tissue.secreted, 5)
        self.assertLessEqual(len(world.tissue.antibodies), 12)
        self.assertIn(actor, world.tissue.actors)

    def test_antibodies_bind_only_matching_free_membranes_and_decay(self):
        world = make_scene("plasma-cell")
        world.tissue.actors.clear()
        host = world.bacteria[0]
        world.tissue.antibodies = [Antibody(host.x + 4, host.y, "coccus", 0, 0)]
        world.tissue.update(world, STEP)
        self.assertEqual(host.antibody, 0)
        world.tissue.antibodies = [Antibody(host.x + 4, host.y, "rod", 0, 0)]
        world.tissue.update(world, STEP)
        self.assertEqual(host.antibody, 1)
        self.assertEqual(world.tissue.bound, 1)
        self.assertEqual(recognition(host), 1)
        self.assertFalse(world.tissue.antibodies)
        host.infection = Infection()
        world.tissue.antibodies = [Antibody(host.x + 4, host.y, "rod", 0, 0)]
        world.tissue.update(world, STEP)
        self.assertEqual(world.tissue.bound, 1)
        world.tissue.antibodies.clear()
        world.tissue.update(world, 41)
        self.assertEqual(host.antibody, 0)

    def test_antibodies_drift_and_stir_without_homing_or_crossing_cells(self):
        world = make_scene("plasma-cell")
        world.tissue.actors.clear()
        world.bacteria.clear()
        antibody = Antibody(20, 20, "rod", 0, 0)
        world.tissue.antibodies = [antibody]
        world.current = lambda x, y: (1, 0)
        world.tissue.update(world, 1)
        self.assertEqual((antibody.x, antibody.y), (21, 20))
        before = antibody.x, antibody.y
        world.lab.stir(world, antibody.x - 3, antibody.y)
        self.assertNotEqual(before, (antibody.x, antibody.y))
        world.cells = [Cell(0, antibody.x, antibody.y, 8, 0, 0)]
        world.tissue.update(world, STEP)
        self.assertFalse(world.is_blocked(antibody.x, antibody.y, 0.6))

    def test_mast_release_keeps_membrane_intact_and_signal_expires(self):
        world = make_scene("mast-release")
        mast = world.tissue.actors[0]
        cell = Cell(0, 20, 40, 8, 0, 0)
        advance(world, 3)
        self.assertEqual(mast.phase, "releasing")
        self.assertGreater(world.tissue.attraction(cell)[0], 0)
        self.assertEqual(mast.radius, 6)
        advance(world, 23)
        self.assertEqual(mast.phase, "recovering")
        self.assertEqual(world.tissue.attraction(cell), (0, 0))
        advance(world, 70)
        self.assertIn(mast, world.tissue.actors)
        self.assertEqual(mast.phase, "loaded")

    def test_nk_contact_precedes_apoptosis_and_macrophage_cleanup(self):
        world = make_scene("nk-contact")
        target = next(a for a in world.tissue.actors if a.kind == "abnormal")
        advance(world, 6)
        self.assertEqual(target.phase, "contact")
        self.assertFalse(world.bacteria)
        advance(world, 8)
        self.assertEqual(target.phase, "shrinking")
        self.assertLess(target.radius, 7)
        advance(world, 12)
        self.assertEqual(target.phase, "blebbing")
        advance(world, 12)
        self.assertEqual(target.phase, "absent")
        self.assertEqual(world.tissue.kills, 1)
        self.assertEqual(world.tissue.fragments, 4)
        advance(world, 85)
        self.assertGreater(world.engulfed, 0)
        self.assertFalse(any(b.apoptotic for b in world.bacteria.values()))

    def test_lysing_nk_during_contact_releases_its_target(self):
        world = make_scene("nk-contact", at=6)
        nk = next(a for a in world.tissue.actors if a.kind == "nk")
        target = next(a for a in world.tissue.actors if a.kind == "abnormal")
        world.lab.lyse(world, Target("tissue", nk), nk.x, nk.y)
        world.update()
        self.assertEqual(target.phase, "abnormal")
        self.assertEqual(world.tissue.kills, 0)

    def test_nk_never_targets_phage_infected_bacteria(self):
        world = make_scene("nk-contact")
        world.tissue.actors = [a for a in world.tissue.actors if a.kind == "nk"]
        world.cells.clear()
        world.bacteria = {
            0: Bacterium(0, 46, 40, 0, 0, "rod", math.inf, math.inf, infection=Infection())
        }
        advance(world, 20)
        self.assertEqual(world.tissue.kills, 0)
        self.assertEqual(world.tissue.actors[0].phase, "patrolling")

    def test_apoptotic_bodies_cannot_reproduce_or_accept_phages_or_complement(self):
        world = make_scene("nk-contact", at=35)
        world.cells.clear()
        body = next(b for b in world.bacteria.values() if b.apoptotic)
        self.assertEqual(recognition(body), 1)
        self.assertFalse(world.complement.bind(world, body))
        world._add_phage(body.x, body.y)
        world._update_phages(STEP)
        self.assertIsNone(body.infection)
        body.divide_at = 0
        before = len(world.bacteria)
        world._reproduce_microbe(body, STEP, 100)
        self.assertEqual(len(world.bacteria), before)
        self.assertIn("Apoptotic body", describe(world, Target("microbe", body)))

    def test_fragmentation_respects_capacity_after_a_resize(self):
        world = make_scene("nk-contact", at=26)
        world.resize(100, 32)
        target = next(a for a in world.tissue.actors if a.kind == "abnormal")
        for i in range(world._limits()[1] * 2):
            world.bacteria[i] = Bacterium(i, 5, 5, 0, 0, "rod", math.inf, math.inf)
        world.next_id = len(world.bacteria)
        target.age = 11
        world.tissue._target(world, target, STEP)
        self.assertEqual(target.phase, "blebbing")
        for ident in list(world.bacteria)[:4]:
            del world.bacteria[ident]
        world.tissue._target(world, target, STEP)
        self.assertEqual(target.phase, "absent")
        self.assertEqual(len(world.bacteria), world._limits()[1] * 2)

    def test_tissue_picking_lysis_and_nonoverlapping_membranes(self):
        world = make_scene("mast-release")
        actor = world.tissue.actors[0]
        selected = hit_test(world, actor.x, actor.y / 2)
        self.assertIs(selected.obj, actor)
        self.assertEqual(selected.kind, "tissue")
        self.assertIn("Mast cell", describe(world, selected))
        self.assertTrue(world.is_blocked(actor.x, actor.y))
        world.lab.lyse(world, selected, actor.x, actor.y)
        self.assertFalse(selected.alive(world))
        self.assertNotIn(actor, world.tissue.actors)

    def test_styles_keep_tissue_lifecycles_pure_and_palettes_bounded(self):
        options = RenderOptions.resolve(
            RenderCapabilities(
                unicode=True, colors=256, backgrounds=True, blocks=True, color_pairs=256
            )
        )
        self.assertLess(len(Ink) + len(FILL_INKS) * len(TINT_INKS), 256)
        self.assertTrue(all(len(p) == len(Ink) for p in PALETTES.values()))
        for name, at in (("plasma-cell", 30), ("mast-release", 7), ("nk-contact", 26)):
            world = make_scene(name, at=at)
            for style in STYLES.values():
                for opts in (RenderOptions(), options):
                    with self.subTest(scene=name, style=style.name, unicode=opts.unicode):
                        check_style(style, world, opts)

    def test_long_run_is_bounded_and_repeats_immune_vignettes(self):
        world = World(120, 40, 42, scene="tissue", rare_events=False)
        for i in range(18000):
            world.update()
            if i % 300 == 0:
                check_world(world)
                self.assertLessEqual(len(world.tissue.actors), 4)
                self.assertLessEqual(len(world.tissue.antibodies), 12)
                self.assertLessEqual(sum(b.apoptotic for b in world.bacteria.values()), 4)
        self.assertGreater(world.tissue.secreted, 10)
        self.assertGreater(world.tissue.releases, 2)
        self.assertGreater(world.tissue.kills, 1)
