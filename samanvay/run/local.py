"""A mission inside one process, spoken to in JSON text.

The browser version runs this in a Web Worker, and the recorder uses it to write the
missions that the web version can play back. Neither needs a server.
"""

import gzip
import json
from collections.abc import Iterable
from pathlib import Path
from tempfile import mkdtemp
from typing import Any

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from samanvay.core.models import WSMessage
from samanvay.core.zones import DEFAULT_ZONE
from samanvay.run.engine import Engine
from samanvay.run.mission import Mission
from samanvay.run.report import debrief
from samanvay.run.runlog import verify, write_log

OBJECTIVE = (
    "Assess the whole area, then search sectors B and C, deliver medkits to anyone found, "
    "keep everyone in contact, avoid the smoke."
)


def _text(messages: Iterable[WSMessage]) -> str:
    return "[" + ",".join(m.model_dump_json() for m in messages) + "]"


class LocalSession:
    """An engine whose answers are JSON arrays of messages."""

    def __init__(self, n_rollouts: int | None = None) -> None:
        self._folder = Path(mkdtemp(prefix="samanvay-"))
        self._key = Ed25519PrivateKey.generate()  # Lives as long as the page
        self._log: Path | None = None
        self.engine = Engine("F1", 5, DEFAULT_ZONE, finished=self._save, n_rollouts=n_rollouts)

    def _save(self, mission: Mission) -> str | None:
        self._log = self._folder / f"{mission.sim.scenario_id}.jsonl"
        write_log(mission, self._log, self._key)
        return None

    def opening(self) -> str:
        return _text(self.engine.welcome())

    def receive(self, text: str) -> str:
        refused, heard = self.engine.receive(text)
        return _text([*refused, *heard])

    def step(self) -> str:
        return _text(self.engine.step())

    def pace(self) -> float:
        """Seconds to the next step on the wall clock, or 0 when nothing is running."""
        return 1.0 / self.engine.speed if self.engine.running else 0.0

    def report(self) -> str:
        log = None if self._log is None else (self._log.name, verify(self._log))
        return json.dumps(debrief(self.engine.mission, self.engine.rival, log))

    def log(self) -> str:
        return self._log.read_text(encoding="utf-8") if self._log is not None else ""


def record(plan: dict[str, Any], out: Path, duration_s: int) -> int:
    """Run a plan without an operator and write what a console hears. Returns the size in bytes."""
    session = LocalSession()

    def tell(**message: Any) -> list[dict[str, Any]]:
        heard: list[dict[str, Any]] = json.loads(session.receive(json.dumps(message)))
        problems = [m["payload"]["message"] for m in heard if m["type"] == "ERROR"]
        if problems:
            raise ValueError("; ".join(problems))
        return heard

    tell(type="SIM_CONTROL", action="reset", **plan)
    if session.engine.mission.phase == "awaiting":
        tell(type="MISSION_SUBMIT", objective=OBJECTIVE)
        tell(type="MISSION_CONFIRM")
    out.parent.mkdir(parents=True, exist_ok=True)
    # A fixed time stamp, so the same mission gives the same file.
    with gzip.GzipFile(out, "wb", compresslevel=9, mtime=0) as handle:
        handle.write(session.opening().encode() + b"\n")
        for _ in range(duration_s):
            if session.engine.mission.phase != "running":
                break
            handle.write(session.step().encode() + b"\n")
        if session.engine.mission.phase == "running":
            handle.write(json.dumps(tell(type="MISSION_END")).encode() + b"\n")
        ending = {"report": json.loads(session.report()), "log": session.log()}
        handle.write(json.dumps(ending).encode() + b"\n")
    return out.stat().st_size
