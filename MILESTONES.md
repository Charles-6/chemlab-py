# Milestones

## M6 — v6 expanded apparatus catalogue (frozen)

Frozen on 2026-12-16. This is the baseline for the next development line.

* Source: `chem-lab-by-GPT-v6` (1545-line single-file React app).
* 18 reagents, 74 apparatus, 13 apparatus categories.
* Layered `chemcore` (no Qt) + `ui` (PySide6), JSON save, undo/redo,
  instruments (UV-Vis/FT-IR/NMR/MS/XRD), script runner, 2D lab environment.
* 87 tests, ruff clean, deterministic screenshot regression (4 scenes,
  0.000% differing), launcher + desktop shortcut `ChemLab v6 Studio`.
* Known scope limits: Ksp model covers AgCl + Cu(OH)2/Fe(OH)3; reaction
  rules cover metal/carbonate acid dissolution, cementation and CO2 degassing.
* The `chem-lab-by-GPT-v6` catalogue is complete; do not add to it in this
  frozen copy. New chemistry work goes to the next version directory.

The frozen tree is committed with git tag `v6-milestone`.
