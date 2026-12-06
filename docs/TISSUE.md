# Tissue immune interactions

Run `cells --scene tissue --observe` in a terminal at least 100 columns by
32 rows. The preset adds four bounded tissue residents to the existing
macrophage/microbe simulation. Smaller windows retain the ordinary slide and
show a size hint in observations; resizing restores the tissue vignette.
Classic, stained, and raster presentations read the same state. Inspect works
on every resident, and Lyse can remove one without pausing the scene.

| Resident | What to watch |
| --- | --- |
| B / plasma cell, magenta | A large central nucleus gives way to a larger body, eccentric nucleus, and prominent ER folds. |
| Mast cell, dusty rose | Round granules leave an intact membrane; a local signal briefly attracts nearby phagocytes. |
| NK cell, periwinkle | Approach, eight-second contact-side granule pulse, then detachment. |
| Abnormal human target, jade | Shrinkage, nuclear condensation, membrane blebs, and four small apoptotic bodies. |

The B cell selects a nearby bacterial shape as an illustrative antigen, then
matures over 20 seconds. Plasma cells release a sparse, bounded population of
antibodies. Free antibodies drift with the fluid and respond to Stir; they do
not pursue microbes. Only a physical encounter with a matching, uninfected,
free microbe adds pale paired surface marks and improves recognition by existing
phagocytes. Marks decay over 40 seconds. Antibodies use `+` in ASCII or `⊣` in
Unicode, keeping their shape and pale color distinct from lime phages.

![A plasma cell with an eccentric nucleus, ER folds, and sparse antibodies](plasma-cell.svg)

Mast cells remain anchored in tissue. Release lasts twelve seconds, followed
by gradual granule recovery and a quiet interval. A fading local signal changes
immune-cell steering for 24 seconds. This is secretion from an intact cell,
not rupture; the drawing's expanding granules represent a local mediator field.
It does not model histamine concentration or vascular physiology.

![Granules leaving an intact mast cell](mast-release.svg)

NK cells recognize only the scene's explicit abnormal human target. Bacteria,
including bacteriophage-infected bacteria, never become NK targets. After a
successful contact the target shrinks for twelve seconds, blebs for ten, and
breaks into four membrane-bound bodies. Existing macrophages approach and
engulf those bodies through the normal membrane-cup and vesicle animation.
Uncollected bodies fade and disintegrate after two minutes. A replacement
human target later enters through an edge, allowing another encounter.

![NK detachment and a shrinking, condensed target](nk-contact.svg)

These are compressed biological illustrations. Antigen matching uses microbial
shape as a stand-in, not a claim that antibodies recognize shape classes. B-cell
activation omits antigen presentation, helper T cells, clonal selection, and
memory. Mast signals summarize many mediators. NK recognition is an explicit
abnormal-target flag, not a model of MHC or receptor signaling. Apoptotic bodies
reuse the existing generic microbial-body/capture machinery, with an explicit
non-reproductive, non-bacterial lifecycle; their internal catalog carrier is
not a biological identification as yeast.

Simulation state is in `terminal_cells/tissue.py`; glyphs are in
`terminal_cells/tissue_render.py`. `World.tissue`, shared obstacles, and shared
selection keep presentation experiments independent of the lifecycle.
Comparison fixtures are `plasma-cell`, `mast-release`, and `nk-contact`:

```sh
python tools/gallery.py --scene nk-contact --style classic --output /tmp/nk.svg
python -m unittest discover -s tests -p test_tissue.py -v
python tools/endurance.py --scene tissue --size 120x40 --fixed-size --steps 27000
```
