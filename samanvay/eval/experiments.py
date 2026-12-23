"""The experiments of Spec 10 and the runner that works through them."""

import contextlib
import json
import multiprocessing
import time
import zlib
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import numpy as np

from samanvay.core.models import EventOrigin, EventType
from samanvay.core.registry import is_air
from samanvay.core.setup import MissionSetup, Stress
from samanvay.eval.registry import commit, planning_digest, require_freeze
from samanvay.eval.runs import OBJECTIVE, measure, zone_of
from samanvay.run.mission import Mission, RequestError
from samanvay.run.runlog import replay, write_log

BASELINES: Final = ("B0", "B1", "B2", "B3")
ASKING_RULES: Final = ("E-thr", "E-util")
HELD_OUT: Final = {"F1": 1000, "F2": 2000, "F3": 2000, "F4": 2000}
STRESSES: Final[dict[str, Stress]] = {
    "drain": Stress(drain=2.0),
    "detection": Stress(detection=0.8),
    "wind": Stress(wind=1.5),
    "dropouts": Stress(dropouts=2.0),
}
RANDOM_MISSION_S: Final = 600.0


@dataclass(frozen=True)
class Job:
    experiment: str
    family: str
    planner: str
    seed: int

    @property
    def key(self) -> tuple[str, str, str, int]:
        return self.experiment, self.family, self.planner, self.seed


def main_jobs(n: int = 100, first: dict[str, int] | None = None) -> Iterator[Job]:
    """SAMANVAY and four baselines on every family, and two asking rules on F2 to F4."""
    for i in range(n):
        for family, start in (first or HELD_OUT).items():
            rules = ASKING_RULES if family != "F1" else ()
            for planner in ("S", *BASELINES, *rules):
                yield Job("main", family, planner, start + i)


def stress_jobs(n: int = 50, start: int = 1000) -> Iterator[Job]:
    """The world differs from what the planners assume."""
    for i in range(n):
        for name in STRESSES:
            for planner in ("S", "B2", "B3"):
                yield Job(f"stress-{name}", "F1", planner, start + i)


def random_jobs(n: int = 1000, start: int = 5000) -> Iterator[Job]:
    """Short missions with something going wrong every 30 to 120 seconds."""
    for i in range(n):
        yield Job("random", ("F1", "F2", "F3", "F4")[i % 4], "S", start + i)


def crawler_jobs(n: int = 50, start: int = 2000) -> Iterator[Job]:
    """One scout replaced by a declared type the planner has never seen."""
    for i in range(n):
        for planner in ("S", "B2", "B3"):
            yield Job("crawler", "F3", planner, start + i)


def _inject(mission: Mission, rng: np.random.Generator) -> None:
    kind = EventType(
        str(
            rng.choice(
                ["AFTERSHOCK", "COMMS_LOSS", "WEATHER_CHANGE", "BATTERY_FAULT", "AGENT_FAILURE", "DETECTION"],
            )
        )
    )
    # A refused request is what a console would see too.
    with contextlib.suppress(RequestError):
        mission.inject(
            kind,
            EventOrigin.OPERATOR_INJECTED,
            cell=(int(rng.integers(8, 64)), int(rng.integers(8, 48))),
            agent_id=str(rng.choice(list(mission.belief.agents))),
            duration_s=float(rng.uniform(10.0, 180.0)),
            wind_deg=float(rng.uniform(0.0, 360.0)),
            wind_mps=float(rng.uniform(0.0, 12.0)),
        )


def random_mission(family: str, seed: int, folder: Path) -> dict[str, float]:
    """One randomised mission: does it finish, stay safe, and replay exactly?"""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    rng = np.random.default_rng([seed, 31])
    mission = Mission(family, seed, zone_of(seed))
    truth = mission.sim._truth
    mission.submit(OBJECTIVE)
    mission.confirm()
    next_event = float(rng.uniform(30.0, 120.0))
    injected = in_smoke = off_road = 0
    while mission.belief.t < RANDOM_MISSION_S:
        if mission.belief.t >= next_event:
            _inject(mission, rng)
            injected += 1
            next_event += float(rng.uniform(30.0, 120.0))
        mission.step()
        for agent in truth.agents.values():
            if agent.lost:
                continue
            x, y = agent.cell
            away = max(abs(x - 2), abs(y - 2)) > 1
            if is_air(agent.type_id):
                in_smoke += away and truth.plume_grid[y, x] >= 0.5
            else:
                off_road += truth.realized_terrain[y][x] == "building"
    mission.end()
    path = folder / f"random-{seed}.jsonl"
    write_log(mission, path, Ed25519PrivateKey.generate())
    same, _ = replay(path)
    path.unlink()
    return {
        "finished": 1.0,
        "replayed": float(same),
        "events_injected": float(injected),
        "agents_lost": float(sum(a.lost for a in truth.agents.values())),
        "lost_to_smoke": float(sum(a.lost and a.battery > 0.0 for a in truth.agents.values())),
        "lost_to_battery": float(sum(a.lost and a.battery <= 0.0 for a in truth.agents.values())),
        "seconds_in_dense_smoke": float(in_smoke),
        "seconds_inside_buildings": float(off_road),
    }


def run_job(job: Job, folder: Path) -> dict[str, float]:
    if job.experiment == "random":
        return random_mission(job.family, job.seed, folder)
    setup = None
    if job.experiment.startswith("stress-"):
        setup = MissionSetup(stress=STRESSES[job.experiment.removeprefix("stress-")])
    if job.experiment == "crawler":
        from samanvay.core.registry import INSPECTION_CRAWLER

        fleet = ["scout_drone", "inspection_crawler", "cargo_drone", "ground_rover", "relay_drone"]
        setup = MissionSetup(fleet=fleet, declared=[INSPECTION_CRAWLER])
    looking_back = job.experiment == "main" and job.planner in ("S", *ASKING_RULES)
    return measure(job.planner, job.family, job.seed, setup=setup, hindsight=looking_back)


def _work(args: tuple[Job, Path]) -> dict[str, Any]:
    job, folder = args
    started = time.perf_counter()
    row: dict[str, Any] = {
        "experiment": job.experiment,
        "family": job.family,
        "planner": job.planner,
        "seed": job.seed,
        "scenario": f"{job.family}_{zone_of(job.seed)}_s{job.seed:04d}",
    }
    try:
        row["metrics"] = {k: round(float(v), 6) for k, v in run_job(job, folder).items()}
    except Exception as error:  # noqa: BLE001  A crash is a result too, and it is recorded.
        row["metrics"] = {"finished": 0.0}
        row["error"] = f"{type(error).__name__}: {error}"
    row["wall_s"] = round(time.perf_counter() - started, 1)
    return row


def run(jobs: list[Job], registry: Path, workers: int) -> int:
    """Run the jobs that are not in the registry yet. Returns how many were run."""
    require_freeze(job.seed for job in jobs)
    done: set[tuple[str, str, str, int]] = set()
    if registry.exists():
        for line in registry.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            done.add((row["experiment"], row["family"], row["planner"], row["seed"]))
    todo = [job for job in jobs if job.key not in done]
    stamp = {"commit": commit(), "code": planning_digest()[:16]}
    registry.parent.mkdir(parents=True, exist_ok=True)
    # Long jobs first in each block of seeds would not help: they are close enough in length.
    context = multiprocessing.get_context("spawn")
    with context.Pool(workers) as pool, registry.open("a", encoding="utf-8", newline="\n") as handle:
        for i, row in enumerate(pool.imap(_work, [(job, registry.parent) for job in todo]), start=1):
            handle.write(json.dumps({**row, **stamp}, sort_keys=True) + "\n")
            handle.flush()
            if i % 20 == 0 or i == len(todo):
                print(f"{i} of {len(todo)} missions", flush=True)
    return len(todo)


def checksum(path: Path) -> str:
    """Short check value of a registry file, printed next to the figures made from it."""
    return f"{zlib.crc32(path.read_bytes()):08x}"
