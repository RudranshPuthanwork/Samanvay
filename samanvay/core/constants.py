"""System constants, default policies, assumptions and estimates.

Labels follow the specification:

- ``[ASSUMPTION]``: a believed parameter of the simulated world, tunable per scenario
- ``[ESTIMATE]``: a performance or computational budget that has not been measured
- ``[POLICY]``: a value an operator or commander sets
- ``[TARGET]``: a quality goal
"""

from typing import Final

# -----------------------------------------------------------------------------
# Map and grid geometry
# -----------------------------------------------------------------------------
GRID_WIDTH: Final[int] = 64
GRID_HEIGHT: Final[int] = 48
CELL_METERS: Final[float] = 10.0  # 640 m x 480 m area [ASSUMPTION]

SIM_DT_S: Final[float] = 1.0
MISSION_DURATION_S: Final[float] = 1800.0  # Default mission length [ASSUMPTION]

BASE_COORDINATES: Final[tuple[int, int]] = (2, 2)
BASE_PAD_RADIUS_CELLS: Final[int] = 1  # Within this distance an agent is on a pad
BASE_STAGING_PADS: Final[dict[str, tuple[float, float]]] = {
    "scout-1": (1.0, 2.0),
    "scout-2": (2.0, 1.0),
    "cargo-1": (2.0, 3.0),
    "rover-1": (3.0, 2.0),
    "relay-1": (3.0, 3.0),
}
CHARGE_PER_S: Final[float] = 1.0 / 180.0  # Battery exchange at base: 3 min for a full pack [ASSUMPTION]
DEPART_BATTERY: Final[float] = 0.6  # Below this an agent on its pad charges fully before leaving [POLICY]
RELOAD_S: Final[float] = 20.0  # Loading kits at base [ASSUMPTION]

# -----------------------------------------------------------------------------
# Triage and expected survival-weighted aid (ESA) [POLICY defaults]
# -----------------------------------------------------------------------------
TRIAGE_WEIGHTS: Final[dict[str, float]] = {"critical": 3.0, "serious": 2.0, "stable": 1.0}
TRIAGE_TAU_S: Final[dict[str, float]] = {"critical": 1200.0, "serious": 3600.0, "stable": 10800.0}
URGENCY_PRIOR: Final[dict[str, float]] = {"critical": 0.2, "serious": 0.5, "stable": 0.3}  # [ASSUMPTION]
VERIFY_DELIVER_DELAY_S: Final[float] = 180.0  # Detection to delivery [ASSUMPTION]
DELIVER_DELAY_S: Final[float] = 120.0  # Confirmation to delivery [ASSUMPTION]

# -----------------------------------------------------------------------------
# Earthquake, damage and survivors [ASSUMPTION]
# -----------------------------------------------------------------------------
QUAKE_DECAY_CELLS: Final[float] = 28.0
QUAKE_NOISE_SIGMA: Final[float] = 0.1
COLLAPSE_K: Final[float] = 10.0
COLLAPSE_I50: Final[float] = 0.55
DAMAGED_INTENSITY: Final[float] = 0.35
RUBBLE_SPILL_P: Final[float] = 0.5
SURVIVORS_PER_COLLAPSE: Final[float] = 0.05
MAX_SURVIVORS: Final[int] = 12
SURVIVOR_WEIGHTS: Final[dict[str, float]] = {
    "collapsed": 5.0,
    "damaged": 2.0,
    "intact": 0.5,
    "open": 0.1,
}

# -----------------------------------------------------------------------------
# Search and verification [POLICY defaults]
# -----------------------------------------------------------------------------
DETECT_THRESHOLD: Final[float] = 0.25  # Posterior that spawns VERIFY
CONFIRM_THRESHOLD: Final[float] = 0.90  # Posterior that confirms a survivor
DISMISS_THRESHOLD: Final[float] = 0.05  # Posterior that closes a false alarm
RESCAN_INTERVAL_S: Final[float] = 45.0  # One look per cell per pass
VERIFY_LOOK_S: Final[float] = 5.0  # Time between looks while verifying
VERIFY_MAX_S: Final[float] = 60.0
DELIVER_DWELL_S: Final[float] = 20.0
SEARCH_BLOCK: Final[tuple[int, int]] = (8, 12)  # Sub-sector width and height, at most 120 cells

# -----------------------------------------------------------------------------
# Smoke plume and wind [ASSUMPTION]
# -----------------------------------------------------------------------------
PLUME_UPDATE_S: Final[float] = 10.0
PLUME_DRIFT_FRACTION: Final[float] = 0.12  # Smoke near rooftops drifts slower than the free wind
PLUME_DIFFUSION: Final[float] = 0.55  # Share of a cell's smoke spread to its neighbours per update
PLUME_HALF_LIFE_S: Final[float] = 150.0
PLUME_EMISSION: Final[float] = 1.0  # Added at the source per update in a 4 m/s wind
WIND_WALK_DEG_PER_SQRT_MIN: Final[float] = 5.0
WIND_COUPLING: Final[float] = 0.25  # Share of the wind that pushes a drone at rooftop height
MIN_GROUND_SPEED_MPS: Final[float] = 1.0
HEADWIND_DRAIN: Final[float] = 0.03  # Extra drain per m/s of headwind

PLUME_NO_FLY_THRESHOLD: Final[float] = 0.5  # [POLICY]
SMOKE_LOSS_THRESHOLD: Final[float] = 0.8  # A drone in smoke this dense is lost
SMOKE_RISK_ONSET: Final[float] = 0.2  # Below this, smoke does not endanger an airframe
SMOKE_RISK_AT_NO_FLY: Final[float] = 0.02  # Loss rate per second at the no-fly threshold
SMOKE_SIGHT_CELLS: Final[float] = 6.0  # How far a drone's own camera makes out smoke
SMOKE_CLEAR_LEVEL: Final[float] = 0.12  # A "clear of smoke" route avoids cells above this

# -----------------------------------------------------------------------------
# Stochastic events [ASSUMPTION]
# -----------------------------------------------------------------------------
AFTERSHOCK_MEAN_INTERVAL_S: Final[float] = 600.0
LINK_DROP_MEAN_INTERVAL_S: Final[float] = 1500.0  # Per agent
LINK_DROP_DURATION_S: Final[tuple[float, float]] = (30.0, 90.0)
AGENT_FAULT_PER_MIN: Final[float] = 0.002

# -----------------------------------------------------------------------------
# Communications
# -----------------------------------------------------------------------------
BASE_RADIO_RANGE_M: Final[float] = 400.0
MESSAGES_PER_TICK: Final[int] = 3  # Base-link budget B [ASSUMPTION]
MESSAGE_AGEING_PER_S: Final[float] = 0.01
LEASE_MARGIN_S: Final[float] = 30.0
SILENCE_RETURN_FACTOR: Final[float] = 3.0  # Return after this many lease lengths of silence
RELAY_REPLAN_S: Final[float] = 60.0

# -----------------------------------------------------------------------------
# Foresight [TARGET / ESTIMATE]
# -----------------------------------------------------------------------------
FORESIGHT_N_ROLLOUTS: Final[int] = 64
FORESIGHT_HORIZON_S: Final[float] = 600.0
FORESIGHT_DT_S: Final[float] = 5.0
FORESIGHT_BOOTSTRAP_ROUNDS: Final[int] = 1000
FORESIGHT_EPOCH_S: Final[float] = 30.0
FORESIGHT_SEARCH_CELLS: Final[int] = 200
MAX_CANDIDATES: Final[int] = 5
DOMINANCE_TOLERANCE: Final[float] = 0.01  # epsilon [POLICY]
MATERIAL_ESA_GAIN: Final[float] = 0.05  # A switch must be worth at least this much [POLICY]
P1_FAIL_FLOOR: Final[float] = 0.30  # [POLICY]

# -----------------------------------------------------------------------------
# Planning
# -----------------------------------------------------------------------------
HAZARD_ROUTE_WEIGHT: Final[float] = 4.0  # alpha in the A* edge cost [ASSUMPTION]
MAX_QUEUE: Final[int] = 4  # Rolling horizon: tasks held by one agent
MAX_OPEN_SEARCH: Final[int] = 12  # Search tasks offered in one auction

# -----------------------------------------------------------------------------
# Safety shield and escalation [POLICY]
# -----------------------------------------------------------------------------
SHIELD_LOOKAHEAD_S: Final[float] = 60.0
MIN_RESERVE: Final[float] = 0.05
MAX_ALTITUDE_BAND: Final[int] = 4
ESCALATION_TIMEOUT_S: Final[float] = 45.0
ESCALATION_MIN_INTERVAL_S: Final[float] = 60.0
ESCALATIONS_PER_HOUR_TARGET: Final[float] = 6.0  # [TARGET]
