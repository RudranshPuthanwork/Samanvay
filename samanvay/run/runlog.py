"""Run logs on disk: write, sign, verify and replay (Spec 6.7.3).

A run log is JSON Lines: a header, every operator input, every decision, and a signed
footer. Verifying it needs only the file. Replaying it runs the mission again from the
seed and the inputs and compares the decision log hash for hash.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from pydantic import ValidationError

from samanvay.core.crypto import (
    canonical_json,
    compute_decision_hash,
    public_hex,
    sha256_hex,
    sign_text,
    verify_chain,
    verify_text,
)
from samanvay.core.models import SCHEMA_VERSION, DecisionRecord, EventOrigin, EventType, PolicyConfig
from samanvay.core.setup import MissionSetup
from samanvay.run.mission import Mission, RequestError

__all__ = ["LogCheck", "RunLogError", "compute_decision_hash", "read_log", "replay", "verify", "write_log"]


class RunLogError(ValueError):
    """The file is not a run log this version can read."""


def _lines(mission: Mission) -> list[dict[str, Any]]:
    header = {
        "type": "header",
        "schema_version": SCHEMA_VERSION,
        "family": mission.family,
        "seed": mission.seed,
        "zone": mission.zone,
        "setup": mission.setup.model_dump(mode="json"),
        "scenario_id": mission.sim.scenario_id,
    }
    return [
        header,
        *({"type": "input", **entry} for entry in mission.inputs),
        *({"type": "decision", "record": r.model_dump(mode="json")} for r in mission.log.records),
    ]


def _digest(lines: list[dict[str, Any]], footer: dict[str, Any]) -> str:
    """One hash over the header, inputs, decisions and results."""
    running = ""
    for line in [*lines, footer]:
        running = sha256_hex(running + canonical_json(line))
    return running


def write_log(mission: Mission, path: Path, key: Ed25519PrivateKey) -> str:
    """Write and sign a finished run. Returns the digest."""
    lines: list[dict[str, Any]] = json.loads(json.dumps(_lines(mission)))
    footer: dict[str, Any] = {
        "type": "footer",
        "end_t": mission.belief.t,
        "decisions": len(mission.log.records),
        "last_hash": mission.log.last_hash,
        "survivors_aided": mission.intake.survivors_aided,
    }
    digest = _digest(lines, footer)
    signed = {**footer, "digest": digest, "public_key": public_hex(key), "signature": sign_text(key, digest)}
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for line in [*lines, signed]:
            handle.write(canonical_json(line) + "\n")
    return digest


def read_log(path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """The body lines and the footer."""
    try:
        text = path.read_text(encoding="utf-8")
        lines = [json.loads(line) for line in text.splitlines() if line.strip()]
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise RunLogError(f"Cannot read {path}: {error}") from error
    if len(lines) < 2 or not all(isinstance(line, dict) for line in lines):
        raise RunLogError(f"{path} is not a run log")
    if lines[0].get("type") != "header" or lines[-1].get("type") != "footer":
        raise RunLogError(f"{path} has no header or no footer. It may have been cut short.")
    return lines[:-1], lines[-1]


@dataclass(frozen=True)
class LogCheck:
    """Result of verifying a log, one line per check."""

    checks: list[tuple[str, bool, str]] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return all(passed for _, passed, _ in self.checks)


def verify(path: Path, trusted_key: str | None = None) -> LogCheck:
    """Check the hash chain, the digest and the signature."""
    lines, footer = read_log(path)
    checks: list[tuple[str, bool, str]] = []
    try:
        records = [DecisionRecord(**line["record"]) for line in lines if line["type"] == "decision"]
        intact, detail = verify_chain(records)
    except (ValidationError, KeyError, TypeError):
        records, intact, detail = [], False, "A decision record is malformed"
    if intact:
        last = records[-1].hash if records else "0" * 64
        if footer.get("last_hash") != last or footer.get("decisions") != len(records):
            intact, detail = False, "Records are missing from the end of the log"
    checks.append(("Hash chain", intact, detail))
    unsigned = {k: v for k, v in footer.items() if k not in ("digest", "public_key", "signature")}
    digest = _digest(lines, unsigned)
    same = digest == footer.get("digest")
    checks.append(("Digest", same, "Covers every line" if same else "A line was changed, added or removed"))
    public = str(footer.get("public_key", ""))
    signed = verify_text(public, digest, str(footer.get("signature", "")))
    checks.append(("Signature", signed, f"Key {public[:16]}" if signed else "Does not match this log"))
    if trusted_key is not None:
        known = trusted_key.strip().lower() == public
        checks.append(("Signer", known, "Matches the given key" if known else "Signed by a different key"))
    return LogCheck(checks)


def apply_input(mission: Mission, entry: dict[str, Any]) -> None:
    """Do what the operator did."""
    cell = tuple(entry["cell"]) if entry.get("cell") else None
    match entry["input"]:
        case "submit":
            mission.submit(entry["objective"])
        case "confirm":
            mission.confirm()
        case "end":
            mission.end()
        case "policy":
            mission.set_policy(PolicyConfig(**entry["policy"]))
        case "no_fly":
            mission.set_no_fly([(x, y) for x, y in entry["polygon"]])
        case "command":
            mission.command(entry["agent_id"], (entry["target"][0], entry["target"][1]))
        case "assign":
            mission.assign(entry["task_id"], entry["agent_id"])
        case "respond":
            mission.respond(entry["escalation_id"], entry["option"])
        case "inject":
            mission.inject(
                EventType(entry["event_type"]),
                EventOrigin(entry["origin"]),
                cell=cell,
                agent_id=entry["agent_id"],
                duration_s=entry["duration_s"],
                wind_deg=entry["wind_deg"],
                wind_mps=entry["wind_mps"],
            )
        case other:
            raise RunLogError(f"Unknown input {other!r}")


def replay(path: Path) -> tuple[bool, str]:
    """Run the mission again and compare it with the log."""
    lines, footer = read_log(path)
    header = lines[0]
    if header.get("schema_version") != SCHEMA_VERSION:
        raise RunLogError(f"This log uses schema {header.get('schema_version')}, this version reads {SCHEMA_VERSION}")
    mission = Mission(header["family"], header["seed"], header["zone"], MissionSetup(**header["setup"]))
    inputs = [line for line in lines if line["type"] == "input"]
    end_t = float(footer["end_t"])
    while True:
        while inputs and inputs[0]["t"] <= mission.belief.t:
            try:
                apply_input(mission, inputs.pop(0))
            except RequestError:
                continue  # It was refused in the original run too.
        if mission.phase == "ended" or mission.belief.t >= end_t:
            break
        mission.step()
    if mission.log.last_hash == footer["last_hash"]:
        return True, f"{len(mission.log.records)} decisions reproduced exactly"
    original = [DecisionRecord(**line["record"]) for line in lines if line["type"] == "decision"]
    for old, new in zip(original, mission.log.records):
        if old.hash != new.hash:
            return False, f"First difference at decision {old.id}, t = {old.t:.0f} s"
    return False, f"{len(original)} decisions in the log, {len(mission.log.records)} in the replay"
