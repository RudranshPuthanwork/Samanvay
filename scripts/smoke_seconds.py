"""How each randomised mission with time in dense smoke came to it. Not a preregistered measure.

python scripts/smoke_seconds.py     repeats those missions from results/registry.jsonl
"""

import json
from pathlib import Path

import numpy as np

from samanvay.core.registry import is_air
from samanvay.eval.experiments import OBJECTIVE, RANDOM_MISSION_S, _inject, zone_of
from samanvay.run.mission import Mission

REGISTRY = Path(__file__).resolve().parents[1] / "results" / "registry.jsonl"
DENSE = 0.5


def seconds(family: str, seed: int) -> dict[str, int]:
    """Seconds of each kind, for the same mission as `random_mission`."""
    rng = np.random.default_rng([seed, 31])
    mission = Mission(family, seed, zone_of(seed))
    truth = mission.sim._truth
    mission.submit(OBJECTIVE)
    mission.confirm()
    next_event = float(rng.uniform(30.0, 120.0))
    kinds = {"already failed": 0, "standing still": 0, "moving": 0}
    before: dict[str, tuple[int, int]] = {}
    while mission.belief.t < RANDOM_MISSION_S:
        if mission.belief.t >= next_event:
            _inject(mission, rng)
            next_event += float(rng.uniform(30.0, 120.0))
        mission.step()
        for agent in truth.agents.values():
            x, y = agent.cell
            away = max(abs(x - 2), abs(y - 2)) > 1
            if is_air(agent.type_id) and not agent.lost and away and truth.plume_grid[y, x] >= DENSE:
                still = before.get(agent.id) == agent.cell
                kinds["already failed" if not agent.active else "standing still" if still else "moving"] += 1
            before[agent.id] = agent.cell
    return kinds


def main() -> None:
    rows = [json.loads(line) for line in REGISTRY.read_text(encoding="utf-8").splitlines() if line.strip()]
    for row in rows:
        found = row["metrics"]
        if row["experiment"] == "random" and found["seconds_in_dense_smoke"] > 0:
            print(row["scenario"], seconds(row["family"], row["seed"]), "lost to smoke:", found["lost_to_smoke"])


if __name__ == "__main__":
    main()
