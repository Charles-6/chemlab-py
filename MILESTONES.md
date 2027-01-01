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

## M7 — stable elements, elemental substances and reaction library

Development milestone in `D:\work\chemlab_v7` (started 2026-12-16).

* 81 elements: the 80 elements with at least one stable isotope plus Bi-209 as
  a primordial, long-lived extra; 251 observationally stable nuclides.
* NIST natural isotope compositions (283 records) and the periodic-table
  metadata (symbols, names, masses, categories, phases, CPK colours).
* 684 reagents, 592 species, 40 acid/base or hydrolysis systems, 14 metal
  hydroxide Ksp entries and 4 Ag(I) 1:1 salt Ksp entries.
* 262 reaction rules: metal + acid / water, cementation, Fe(III) redox,
  oxide / hydroxide / carbonate / sulfite / sulfide + acid, amphoteric
  Al/Zn/Si dissolution in base, CO2 / SO2 degassing.
* UI: element dropdown filter, `Elements` dialog (Ctrl+Shift+E) with stable
  nuclides and natural abundances, gas dosing in mL at 25 °C.
* Sources and reaction checks: `docs/chemistry_verification.md`.
* 108 tests, ruff clean, deterministic screenshot regression (4 scenes, 0.000%
  differing); launcher shortcut `ChemLab v7 Studio`.
* Known limits: only Ag(I) halides and metal hydroxides precipitate inside the
  equilibrium solver; oxidising acids, passivation, combustion, halogen
  displacement, complexation and organic chemistry are not modelled.

## M7.1 — extended precipitation, oxidising acids, combustion, halogens, complexes

* 686 reagents (adds 14 M concentrated nitric acid and 0.1 M bromine water) and
  597 species (aqueous Br2/I2 plus Ag(NH3)2+, Cu(NH3)4 2+ and FeSCN 2+).
* 338 reaction rules.  The new 75 are 41 Ksp precipitates (BaSO4, PbI2, CaC2O4,
  Ag2CrO4, carbonates, phosphates, fluorides, lead/mercury/Cu(I) halides),
  10 combustions, 4 Cu/Ag + dilute/concentrated HNO3 reactions, 3 halogen
  displacements, 6 complexations and 11 oxalate/phosphate/fluoride acid
  dissolutions.
* Al/Fe/Cr/Ni passivation in concentrated nitric acid is a heuristic
  (nitrate >= 10 M, pH < 1).
* Combustion: C/S/P4/Mg/Al/Fe/Cu/Zn/H2/CH4 in O2 above a temperature threshold.
* Halogen displacement: Cl2/Br2 with Br-/I-.  Complexes: Ag(NH3)2+,
  Cu(NH3)4 2+, FeSCN 2+, AgCl/AgBr + NH3, Cu(OH)2 + NH3.
* UI: selecting a solution sets the dispense concentration to its stock
  molarity (editable); new reagents are searchable in the library.
* Bunsen burner is now really flagged as a heater; dry vessels with solid/gas
  contents can reach 700 C while liquid vessels stay capped at 100/135 C, so
  combustion experiments run through the ordinary GUI simulation.
* 131 tests, ruff clean, deterministic screenshot regression (4 scenes, 0.000%
  differing); sources in `docs/chemistry_verification.md`.
* v7.1 architecture: reaction logic (reaction classes + intensity),
  phenomenon logic (`chemcore/phenomena.py`) and presentation are separated;
  reaction rules carry a four-level intensity tag that scales bubble and
  surface-motion phenomena; `families_for_pair` matches by class.
* Remaining limits: the new Ksp solids are handled by a greedy reaction-layer
  pass rather than the coupled charge-balance residual; most organic
  transformations and general ligand equilibria are still not modelled.
