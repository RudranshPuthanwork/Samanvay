"""Run one mission and measure it against the truth (Spec 10.1)."""

import math
import time
from collections.abc import Callable
from typing import Any

import numpy as np

from samanvay.core.constants import (
    MATERIAL_ESA_GAIN,
    MISSION_DURATION_S,
    PLUME_NO_FLY_THRESHOLD,
    TRIAGE_TAU_S,
    TRIAGE_WEIGHTS,
)
from samanvay.core.models import EventType, PriorityClass, TaskStatus
from samanvay.core.registry import is_air
from samanvay.core.setup import MissionSetup
from samanvay.core.zones import PRACTICE, ZONES
from samanvay.eval.hindsight import Review, review
from samanvay.run.baselines import make_mission
from samanvay.run.mission import Mission

OBJECTIVE = (
    "Assess the whole area, then search sectors B and C, deliver medkits to anyone found, "
    "keep everyone in contact, avoid the smoke."
)
REAL_ZONES = tuple(z for z in ZONES if z != PRACTICE)


def zone_of(seed: int) -> str:
    """Seeds go round the five real neighbourhoods in turn."""
    return REAL_ZONES[seed % len(REAL_ZONES)]


def _churn(mission: Mission, holder: dict[str, str]) -> int:
    """Tasks that passed from one agent to another since the last look."""
    moved = 0
    for aid, queue in mission.dispatch.queues.items():
        for tid in queue:
            moved += holder.get(tid, aid) != aid
            holder[tid] = aid
    return moved


def measure(
    planner: str,
    family: str,
    seed: int,
    zone: str | None = None,
    setup: MissionSetup | None = None,
    duration_s: float = MISSION_DURATION_S,
    hindsight: bool = False,
    look: Callable[[Mission], None] | None = None,
) -> dict[str, float]:
    """One mission without an operator: an open question ends in its safe default."""
    mission = make_mission(planner, family, seed, zone or zone_of(seed), setup)
    truth = mission.sim._truth
    reviews: list[Review] = []
    if hindsight:
        mission.observer = lambda belief, plans, forecast: reviews.append(review(truth, belief, plans, forecast))
    mission.submit(OBJECTIVE)
    mission.confirm()
    latency: list[float] = []
    holder: dict[str, str] = {}
    churn = in_smoke = 0
    opened: list[Review] = []
    while mission.belief.t < duration_s:
        started, asked_before = time.perf_counter(), mission.escalations.count
        result = mission.step()
        if result.forecast is not None:
            latency.append(time.perf_counter() - started)
            if hindsight and mission.escalations.count > asked_before:
                opened.append(reviews[-1])
        churn += _churn(mission, holder)
        for agent in truth.agents.values():
            if is_air(agent.type_id) and not agent.lost and max(abs(agent.pos[0] - 2), abs(agent.pos[1] - 2)) > 1:
                in_smoke += truth.plume_grid[agent.cell[1], agent.cell[0]] >= PLUME_NO_FLY_THRESHOLD
    outcomes = mission.end()
    if look is not None:
        look(mission)
    return _metrics(mission, outcomes, latency, churn, in_smoke, opened, reviews, hindsight, duration_s)


def _metrics(
    mission: Mission,
    outcomes: list[Any],
    latency: list[float],
    churn: int,
    in_smoke: int,
    opened: list[Review],
    reviews: list[Review],
    hindsight: bool,
    duration_s: float,
) -> dict[str, float]:
    truth = mission.sim._truth
    aided = [o for o in outcomes if o.t_aided is not None]
    buildings = np.array(truth.base_terrain) == "building"
    rescues = [t for t in mission.belief.tasks.values() if t.priority_class == PriorityClass.P1]
    done_at = {e.data.get("cell"): e.t for e in mission.events if e.type == EventType.SURVIVOR_AIDED}
    late = sum(
        t.status != TaskStatus.COMPLETED
        or done_at.get(t.location, 0.0) > t.created_t + TRIAGE_TAU_S[t.value_model.urgency]
        for t in rescues
    )
    out: dict[str, float] = {
        "esa": sum(TRIAGE_WEIGHTS[o.urgency] * math.exp(-o.t_aided / TRIAGE_TAU_S[o.urgency]) for o in aided),
        "survivors": len(outcomes),
        "aided": len(aided),
        "aided_in_time": sum(o.t_aided <= TRIAGE_TAU_S[o.urgency] for o in aided),
        "coverage": float((mission.sim._look_count[buildings] > 0).mean()),
        "rescues_opened": len(rescues),
        "rescues_failed": late,
        "agents_lost": sum(a.lost for a in truth.agents.values()),
        "seconds_in_dense_smoke": float(in_smoke),
        "duplicates": mission.intake.duplicates,
        "questions": mission.escalations.count,
        "questions_per_hour": mission.escalations.count / duration_s * 3600.0,
        "churn_per_agent_10min": churn / len(truth.agents) / (duration_s / 600.0),
    }
    if aided:
        out["first_aid_s"] = min(o.t_aided for o in aided)
    if latency:
        out["replan_p95_s"] = float(np.percentile(latency, 95))
    if hindsight:
        alone = [r for r in reviews if not r.value_question]
        out |= {
            "questions_worth_asking": sum(r.worth_asking for r in opened),
            "questions_worth_asking_in_hindsight": sum(r.disagree for r in opened),
            "decisions_alone": len(alone),
            "decisions_alone_wrongly": sum(r.disagree and r.regret >= MATERIAL_ESA_GAIN for r in alone),
        }
    return out
