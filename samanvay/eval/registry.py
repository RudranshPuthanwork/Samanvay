"""Where every published number comes from (Spec 10).

One JSON line per metric of one mission: experiment, scenario, seed, planner, metric, value
and code. Held-out seeds are accepted only from the exact commit tagged ``eval-freeze``.
"""

import hashlib
import json
import subprocess
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import Final

ROOT: Final = Path(__file__).resolve().parents[2]
FREEZE_TAG: Final = "eval-freeze"
TUNING_SEEDS: Final = range(0, 50)
# Everything that decides how a mission goes. The console and the server are not in it.
PLANNING_CODE: Final = (
    "samanvay/core", "samanvay/w1", "samanvay/w2", "samanvay/w3", "samanvay/w4", "samanvay/w5", "samanvay/sim",
    "samanvay/run/mission.py", "samanvay/run/dispatch.py", "samanvay/run/intake.py", "samanvay/run/baselines.py",
    "samanvay/run/routing_optimiser.py", "samanvay/eval/runs.py", "samanvay/eval/hindsight.py",
)  # fmt: skip


class FreezeError(RuntimeError):
    """A held-out seed was about to be run by code that is not frozen."""


def _git(*args: str) -> str:
    done = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=False)
    return done.stdout.strip() if done.returncode == 0 else ""


def commit() -> str:
    return _git("rev-parse", "HEAD") or "unknown"


def planning_digest(root: Path = ROOT) -> str:
    """One hash over the files that decide how a mission goes."""
    digest = hashlib.sha256()
    for entry in PLANNING_CODE:
        path = root / entry
        files = sorted(p for p in path.rglob("*") if p.suffix in (".py", ".txt")) if path.is_dir() else [path]
        for file in files:
            digest.update(file.relative_to(root).as_posix().encode())
            digest.update(file.read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()


def require_freeze(seeds: Iterable[int]) -> None:
    """Refuse to look at held-out seeds unless this is the frozen code, unmodified."""
    if all(seed in TUNING_SEEDS for seed in seeds):
        return
    frozen = _git("rev-parse", f"{FREEZE_TAG}^{{commit}}")
    if not frozen:
        raise FreezeError(f"There is no {FREEZE_TAG} tag. Freeze the code before touching held-out seeds.")
    if commit() != frozen:
        raise FreezeError(f"Held-out seeds run only on the commit tagged {FREEZE_TAG}. Check it out first.")
    if _git("status", "--porcelain", "--untracked-files=no"):
        raise FreezeError("There are uncommitted changes. Held-out seeds run only on the frozen code.")


Row = dict[str, str | int | float]
Key = tuple[str, str, str]  # experiment, family, planner


def load(path: Path) -> dict[Key, dict[int, dict[str, float]]]:
    """Results as ``[experiment, family, planner][seed][metric]``."""
    out: dict[Key, dict[int, dict[str, float]]] = defaultdict(lambda: defaultdict(dict))
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                row = json.loads(line)
                key = (row["experiment"], row["family"], row["planner"])
                out[key][row["seed"]] |= row["metrics"]
    return out
