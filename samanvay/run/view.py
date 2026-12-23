"""What the console is shown: the belief and the plan, never ground truth."""

from typing import Any

import numpy as np

from samanvay.core.constants import (
    BASE_COORDINATES,
    CELL_METERS,
    MISSION_DURATION_S,
    PLUME_UPDATE_S,
    SHIELD_LOOKAHEAD_S,
)
from samanvay.core.models import (
    AgentTypeInfo,
    CommsPayload,
    DetectionView,
    KPIData,
    MissionState,
    PriorityClass,
    RivalPayload,
    SnapshotPayload,
    TickPayload,
)
from samanvay.core.plume import forecast_plume
from samanvay.core.registry import STANDARD_AGENT_TYPES, sensor_for
from samanvay.core.setup import FAMILIES
from samanvay.core.zones import ZONES
from samanvay.run.baselines import PLANNERS
from samanvay.run.intake import FINISHED
from samanvay.run.mission import Mission, StepResult

HEATMAP_EVERY_S = 5.0
RATE_NEEDS_S = 600.0  # An hourly rate from less than this would be noise


def kpis(mission: Mission) -> KPIData:
    belief, forecast = mission.belief, mission.forecast
    expected = tti = None
    at_risk = 0
    rescues = [t.id for t in belief.tasks.values() if t.priority_class == PriorityClass.P1 and t.status not in FINISHED]
    if forecast is not None:
        plan_id = forecast.recommended or forecast.candidates[0].plan_id
        plan = next(c for c in forecast.candidates if c.plan_id == plan_id)
        expected = round(mission.intake.aid_achieved + plan.esa_mean, 2)
        if rescues and plan.tti_s is not None:
            tti = max(0.0, round(plan.tti_s - (belief.t - forecast.t), 0))
        floor = mission.policy.p1_fail_floor
        at_risk = sum(forecast.p1_fail_by_task.get(t, 0.0) > floor for t in rescues)
    asked = mission.escalations.count
    return KPIData(
        expected_aid=expected,
        aid_achieved=round(mission.intake.aid_achieved, 2),
        survivors_aided=mission.intake.survivors_aided,
        p1_open=len(rescues),
        p1_at_risk=at_risk,
        tti_s=tti,
        escalations=asked,
        escalations_per_hour=round(asked / belief.t * 3600.0, 1) if belief.t >= RATE_NEEDS_S else None,
        agents_lost=sum(a.status in ("lost", "failed") for a in belief.agents.values()),
        duplicate_tasks=mission.intake.duplicates,
    )


def _world(mission: Mission) -> dict[str, Any]:
    belief = mission.belief
    checks = {t.location: t.id for t in belief.tasks.values() if t.status not in FINISHED and t.type != "SEARCH"}
    return {
        "t": belief.t,
        "agents": belief.agents,
        # Only what the operator can hand to somebody else. Search blocks show up as routes.
        "tasks": {
            tid: t.model_copy(update={"waypoints": [], "cells": []})
            for tid, t in belief.tasks.items()
            if t.status not in FINISHED and t.type != "SEARCH"
        },
        "kpis": kpis(mission),
        "wind": {"deg": round(belief.wind_deg, 1), "mps": round(belief.wind_mps, 1)},
        "radio_edges": belief.radio_edges,
        "detections": [
            DetectionView(
                id=d.id,
                cell=d.cell,
                posterior=round(d.posterior, 3),
                urgency=d.confirmed_urgency,
                status=d.status,
                task_id=checks.get(d.cell),
            )
            for d in belief.detections.values()
        ],
    }


def _grid(values: np.ndarray[Any, Any], places: int = 2) -> list[list[float]]:
    return np.round(values, places).tolist()  # type: ignore[no-any-return]


def _smoke(mission: Mission) -> dict[str, Any]:
    belief = mission.belief
    ahead = forecast_plume(
        belief.known_plume,
        belief.plume_source,
        belief.wind_deg,
        belief.wind_mps,
        SHIELD_LOOKAHEAD_S,
        belief.plume_strength,
    )
    return {"plume": _grid(belief.known_plume), "plume_forecast": _grid(ahead[-1])}


def _terrain(mission: Mission) -> dict[str, Any]:
    ys, xs = np.nonzero(mission.belief.no_fly)
    return {
        "terrain": mission.belief.observed_terrain,
        "no_fly": [(int(x), int(y)) for x, y in zip(xs, ys)],
    }


def mission_state(mission: Mission, paused: bool, speed: float) -> MissionState:
    parsed = mission.parsed
    return MissionState(
        phase="paused" if paused and mission.phase == "running" else mission.phase,
        objective=mission.objective,
        spec=mission.spec,
        phase_lines=parsed.phase_lines if parsed else [],
        unparsed=parsed.unparsed if parsed else [],
        refusal=parsed.refusal if parsed else None,
        policy=mission.policy,
        speed=speed,
        duration_s=MISSION_DURATION_S,
        inputs=mission.inputs,
    )


def _roster(mission: Mission) -> list[AgentTypeInfo]:
    rows = []
    for aid, agent in mission.belief.agents.items():
        spec = STANDARD_AGENT_TYPES[agent.type]
        sensor = sensor_for(agent.type, low_pass=False)
        seen = "none"
        if sensor is not None:
            width = (2 * sensor.footprint_radius + 1) * CELL_METERS
            seen = f"{width:.0f} m wide, finds {100 * sensor.p_detect:.0f} %"
        rows.append(
            AgentTypeInfo(
                agent_id=aid,
                type=agent.type,
                name=spec.name,
                symbol=spec.symbol,
                speed_mps=spec.speed_mps,
                endurance_min=round(1.0 / spec.drain_per_s(spec.speed_mps, spec.payload_capacity) / 60.0, 0),
                sensor=seen,
                radio_range_m=spec.radio_range_m,
                payload_capacity=spec.payload_capacity,
            )
        )
    return rows


def snapshot(mission: Mission, paused: bool, speed: float, rival: str | None = None) -> SnapshotPayload:
    """Everything a console needs when it connects."""
    return SnapshotPayload(
        **_world(mission),
        **_smoke(mission),
        **_terrain(mission),
        belief_heatmap=_grid(mission.belief.search_prior, 3),
        scenario_id=mission.sim.scenario_id,
        family=mission.family,
        family_name=FAMILIES[mission.family].name,
        setup={} if mission.setup.standard else mission.setup.model_dump(mode="json", exclude_defaults=True),
        centre=mission.setup.centre or FAMILIES[mission.family].centre,
        fire=mission.belief.plume_source,
        planner=mission.planner,
        planner_name=PLANNERS[mission.planner],
        rival=rival,
        seed=mission.seed,
        zone=mission.zone,
        zone_name=ZONES[mission.zone].name,
        zone_mapped=ZONES[mission.zone].mapped,
        zone_centre=ZONES[mission.zone].centre,
        grid_size=mission.belief.grid_size,
        base=BASE_COORDINATES,
        mission=mission_state(mission, paused, speed),
        roster=_roster(mission),
    )


class TickView:
    """Builds tick messages, sending each grid only when it has changed."""

    def __init__(self, mission: Mission, fresh: bool = False) -> None:
        self._mission = mission
        self._everything = fresh  # The next message carries every grid
        self._terrain_version = mission.belief.terrain_version

    def tick(self, result: StepResult) -> TickPayload:
        """Everything that can change in a second."""
        return TickPayload(**self._frame(), events_this_tick=result.events)

    def rival(self) -> RivalPayload:
        """The same view of a rival's world, for the comparison."""
        planner = self._mission.planner
        ended = self._mission.phase == "ended"
        return RivalPayload(**self._frame(), planner=planner, planner_name=PLANNERS[planner], ended=ended)

    def _frame(self) -> dict[str, Any]:
        mission, belief = self._mission, self._mission.belief
        grids: dict[str, Any] = {}
        if self._everything:
            self._everything = False
            heat = {"belief_heatmap": _grid(belief.search_prior, 3)}
            return _world(mission) | _smoke(mission) | _terrain(mission) | heat
        if belief.t % PLUME_UPDATE_S == 0:
            grids |= _smoke(mission)
        if belief.t % HEATMAP_EVERY_S == 0:
            grids["belief_heatmap"] = _grid(belief.search_prior, 3)
        if belief.terrain_version != self._terrain_version:
            self._terrain_version = belief.terrain_version
            grids |= _terrain(mission)
        return _world(mission) | grids

    def comms(self, result: StepResult) -> CommsPayload:
        queue, t = self._mission.queue, self._mission.belief.t
        waiting = sorted(queue.waiting, key=lambda m: -queue.priority(m, t))
        return CommsPayload(
            t=t,
            budget=queue.budget,
            queue=queue.view(waiting[:20], t),
            sent_this_tick=queue.view(result.sent, t),
        )
