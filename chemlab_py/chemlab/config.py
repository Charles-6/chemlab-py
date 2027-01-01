"""Static configuration: identity, window geometry and simulation constants.

Nothing in this module imports pygame, so the simulation core stays headless
and unit-testable.
"""

from __future__ import annotations

APP_NAME = "ChemLab 2D Studio"
APP_SUBTITLE = "Modular Analytical & Synthetic Workbench"
APP_VERSION = "2.0.0"

# ---------------------------------------------------------------------------
# Window / layout
# ---------------------------------------------------------------------------
WINDOW_W = 1440
WINDOW_H = 900
MIN_WINDOW_W = 1180
MIN_WINDOW_H = 760
FPS = 60

HEADER_H = 56
SIDEBAR_W = 330
INSPECTOR_W = 296
COUNTERTOP_H = 78
PANEL_GAP = 0

# Simulation timestep for the "physics" tick (heating, faucet, ...). Rendering
# runs at FPS; the physics tick is decoupled so the bench behaves identically
# on slow machines.
PHYSICS_DT = 1.0 / 60.0

# ---------------------------------------------------------------------------
# Physical constants
# ---------------------------------------------------------------------------
R_GAS = 8.314462618          # J / (mol * K)
P_AMBIENT_KPA = 101.325      # kPa
T_REF_K = 295.15             # 22 degC - reference for the thermal pressure term
T_AMBIENT_C = 22.0
T_MAX_C = 100.0

SECONDS_PER_TICK_LEGACY = 0.15   # the original React app ticked every 150 ms

# Legacy per-tick rates converted to per-second rates.
HEAT_RATE_C_PER_S = 0.65 / SECONDS_PER_TICK_LEGACY        # 4.33 C/s under a burner
COOL_RATE_C_PER_S = 0.14 / SECONDS_PER_TICK_LEGACY        # 0.93 C/s at the bench
FAUCET_ML_PER_S = 1.5 / SECONDS_PER_TICK_LEGACY           # 10 mL/s from the DI tap

# ---------------------------------------------------------------------------
# Interaction
# ---------------------------------------------------------------------------
DRAG_MARGIN_X = 12
DRAG_MARGIN_TOP = 40
SNAP_BOTTOM_ZONE = 330          # below this the vessel drops onto the countertop
POUR_NEIGHBOUR_DX = 160         # original x-only proximity test
POUR_NEIGHBOUR_DY = 96          # added: vessels must also be on the same row
POUR_VOLUME_ML = 15.0
SNAP_GRID = 4                   # px, keeps drag positions tidy

AUTOSAVE_INTERVAL_S = 20.0
