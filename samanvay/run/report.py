"""The debrief of a finished mission, as data for the Review stage."""

import math
from typing import Any

from samanvay.core.constants import MISSION_DURATION_S, TRIAGE_TAU_S, TRIAGE_WEIGHTS
from samanvay.run.baselines import PLANNERS
from samanvay.run.mission import Mission
from samanvay.run.runlog import LogCheck


def _result(mission: Mission) -> dict[str, Any]:
    """How one planner did, measured with the true survivors."""
    aided = [s for s in mission.outcomes if s.t_aided is not None]
    return {
        "planner": mission.planner,
        "name": PLANNERS[mission.planner],
        "aided": len(aided),
        "survivors": len(mission.outcomes),
        "aid": round(
            sum(TRIAGE_WEIGHTS[s.urgency] * math.exp(-(s.t_aided or 0.0) / TRIAGE_TAU_S[s.urgency]) for s in aided), 2
        ),
        "agents_out": sum(a.status in ("lost", "failed") for a in mission.belief.agents.values()),
        "duplicate_tasks": mission.intake.duplicates,
        "questions": mission.escalations.count,
    }


def debrief(mission: Mission, rival: Mission | None = None, log: tuple[str, LogCheck] | None = None) -> dict[str, Any]:
    """Everything the Review stage shows. The truth is open once a mission has ended."""
    name, check = log if log is not None else (None, LogCheck())
    return {
        "scenario_id": mission.sim.scenario_id,
        "objective": mission.objective,
        "duration_s": mission.belief.t,
        "planned_s": MISSION_DURATION_S,
        "result": _result(mission),
        "rival": None if rival is None else _result(rival),
        "agents": [{"id": a.id, "status": a.status, "battery": a.battery} for a in mission.belief.agents.values()],
        "survivors": [
            {
                "id": s.id,
                "cell": s.cell,
                "urgency": s.urgency,
                "detected_t": s.t_detected,
                "aided_t": s.t_aided,
                "aided_by": s.aided_by,
            }
            for s in mission.outcomes
        ],
        "events": [e.model_dump(mode="json") for e in mission.events],
        "decisions": [r.model_dump(mode="json") for r in mission.log.records],
        "log": {
            "saved": name is not None,
            "file": name,
            "ok": name is not None and check.ok,
            "checks": [{"name": n, "ok": ok, "detail": d} for n, ok, d in check.checks],
        },
    }
