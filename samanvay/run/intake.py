"""Turns messages from agents into belief, tasks and events.

This is the only code that updates what the swarm knows, and it works from messages
alone. Observations may arrive late and out of order; the Bayesian update does not care.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from samanvay.core.belief import BeliefState, DetectionBelief
from samanvay.core.constants import DETECT_THRESHOLD, TRIAGE_TAU_S, TRIAGE_WEIGHTS
from samanvay.core.energy import reserve_at
from samanvay.core.grid import Cell
from samanvay.core.messages import AgentMessage
from samanvay.core.models import (
    EventType,
    Payload,
    PriorityClass,
    Task,
    TaskStatus,
    TaskType,
    ValueModel,
)
from samanvay.core.registry import sensor_for
from samanvay.w2.search import sector_of

EmitEvent = Callable[[EventType, dict[str, Any], str], int]
MAX_VERIFY_ATTEMPTS = 3
FINISHED = (TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.SHED)


def task_name(task: Task) -> str:
    """How a task is named in text."""
    where = f"cell {task.location[0]}, {task.location[1]}"
    if task.type == TaskType.SEARCH:
        kind = "low pass" if task.low_pass else "high pass"
        return f"the {kind} over block {task.id.split('-')[1]}"
    return f"the check at {where}" if task.type == TaskType.VERIFY else f"the rescue at {where}"


@dataclass
class Progress:
    """How far an agent has got with the plan it was sent."""

    plan_version: int = 0
    leg_index: int = 0
    route: list[Cell] = field(default_factory=list)
    dwelling: bool = False
    going_home: bool = False


class Intake:
    """Applies agent messages to the belief."""

    def __init__(self, belief: BeliefState, emit: EmitEvent) -> None:
        self.belief = belief
        self._emit = emit
        self.progress = {aid: Progress() for aid in belief.agents}
        self.deliver_enabled = False
        self.aid_achieved = 0.0
        self.survivors_aided = 0
        self.duplicates = 0
        self.triggers: list[int] = []  # Events that call for a new forecast
        self.new_rubble: set[Cell] = set()
        self._attempts: dict[str, int] = {}

    # ------------------------------------------------------------------ messages

    def apply(self, message: AgentMessage) -> None:
        handler = {
            "TELEMETRY": self._telemetry,
            "DETECTION": self._detection,
            "TASK_DONE": self._task_done,
            "BLOCKAGE": self._blockage,
            "BATTERY_ANOMALY": self._battery,
            "AGENT_FAULT": self._fault,
        }[message.type]
        handler(message)

    def _telemetry(self, message: AgentMessage) -> None:
        data, belief = message.data, self.belief
        agent = belief.agents[message.sender]
        sensor_low, sensor_high = sensor_for(agent.type, True), sensor_for(agent.type, False)
        for x, y, low_pass in data["looks"]:
            sensor = sensor_low if low_pass else sensor_high
            assert sensor is not None
            belief.update_bayesian_cell(x, y, False, sensor.p_detect, sensor.p_false_alarm)
        for x, y, kind in data["terrain"]:
            if belief.set_terrain((x, y), kind) and kind in ("rubble", "water"):
                self.new_rubble.add((x, y))
        self.progress[message.sender] = Progress(
            data["plan_version"], data["leg_index"], data["route"], data["dwelling"], data["going_home"]
        )
        status = agent.status if agent.status in ("failed", "lost") else data["status"]
        belief.agents[message.sender] = agent.model_copy(
            update={
                "pos": data["pos"],
                "alt_band": data["alt_band"],
                "battery": data["battery"],
                "status": status,
                "payload": Payload(capacity=agent.payload.capacity, carrying=["medkit"] * data["kits"]),
                "reserve_required": round(
                    reserve_at(agent.type, data["pos"], data["kits"], belief.wind_deg, belief.wind_mps), 4
                ),
            }
        )

    def _detection(self, message: AgentMessage) -> None:
        agent = self.belief.agents[message.sender]
        sensor = sensor_for(agent.type, message.data["low_pass"])
        assert sensor is not None
        x, y = message.data["cell"]
        posterior = self.belief.update_bayesian_cell(x, y, True, sensor.p_detect, sensor.p_false_alarm)
        self.report_detection((x, y), posterior, message.sender)

    def report_detection(self, cell: Cell, posterior: float, source: str) -> int | None:
        """Open a detection, and a check of it, when the evidence is strong enough."""
        known = next((d for d in self.belief.detections.values() if d.cell == cell), None)
        if known is not None and known.status != "false_alarm":
            known.posterior = max(known.posterior, posterior) if known.status == "unverified" else known.posterior
            return None
        if posterior < DETECT_THRESHOLD:
            return None
        number = len(self.belief.detections) + 1
        did = f"D{number}"
        self.belief.detections[did] = DetectionBelief(did, cell, posterior, first_detected_t=self.belief.t)
        data: dict[str, Any] = {"cell": cell, "posterior": round(posterior, 3), "detection": did}
        if source != "operator":
            data["agent_id"] = source
        event = self._emit(EventType.DETECTION, data, source)
        self._add_task(TaskType.VERIFY, did, cell, posterior, "serious", source)
        self.triggers.append(event)
        return event

    def _add_task(self, kind: TaskType, did: str, cell: Cell, p_real: float, urgency: str, created_by: str) -> None:
        verify = kind == TaskType.VERIFY
        task = Task(
            id=f"{kind.value.lower()}-{did}",
            type=kind,
            priority_class=PriorityClass.P2 if verify else PriorityClass.P1,
            asr_phase=3,
            location=cell,
            requires=["verify" if verify else "deliver"],
            value_model=ValueModel(urgency=urgency, p_real=p_real),  # type: ignore[arg-type]
            created_by=created_by,
            created_t=self.belief.t,
        )
        self.belief.tasks[task.id] = task

    def _finish(self, task: Task, status: TaskStatus) -> None:
        self.belief.tasks[task.id] = task.model_copy(update={"status": status})

    def _task_done(self, message: AgentMessage) -> None:
        data, belief, who = message.data, self.belief, message.sender
        task = belief.tasks.get(data["task_id"])
        outcome = data["outcome"]
        if task is None:  # An operator order; the mission clears it from the progress report.
            return
        if task.status in FINISHED or outcome == "already_aided":
            self.duplicates += 1
            self._finish(task, TaskStatus.COMPLETED)
            self._emit(EventType.DUPLICATE_WORK, {"agent_id": who, "task": task_name(task)}, who)
            return
        if outcome == "searched":
            self._finish(task, TaskStatus.COMPLETED)
            data = {"agent_id": who, "task": task_name(task), "sector": sector_of(task.location)}
            self._emit(EventType.TASK_DONE, data, who)
            return
        detection = belief.detections[task.id.split("-", 1)[1]]
        if task.type == TaskType.VERIFY:
            self._verified(task, detection, data, who)
        elif outcome == "aided":
            self._finish(task, TaskStatus.COMPLETED)
            detection.status = "aided"
            belief.search_prior[detection.cell[1], detection.cell[0]] = 0.0
            self.survivors_aided += 1
            urgency = data["urgency"]
            self.aid_achieved += TRIAGE_WEIGHTS[urgency] * math.exp(-data["t"] / TRIAGE_TAU_S[urgency])
            self._emit(
                EventType.SURVIVOR_AIDED,
                {"agent_id": who, "cell": detection.cell, "urgency": urgency, "aided_t": data["t"]},
                who,
            )
        elif outcome == "not_found":
            self._finish(task, TaskStatus.FAILED)
            detection.status = "false_alarm"
            belief.search_prior[detection.cell[1], detection.cell[0]] = 0.0
            self._emit(EventType.FALSE_ALARM_CLOSED, {"agent_id": who, "cell": detection.cell}, who)
        else:  # Could not reach it, or had no kit left: someone has to try again.
            belief.tasks[task.id] = task.model_copy(update={"status": TaskStatus.PENDING, "assigned_to": None})

    def _verified(self, task: Task, detection: DetectionBelief, data: dict[str, Any], who: str) -> None:
        belief = self.belief
        x, y = detection.cell
        belief.search_prior[y, x] = detection.posterior = data["posterior"]
        facts = {"agent_id": who, "cell": detection.cell, "posterior": data["posterior"], "detection": detection.id}
        if data["outcome"] == "confirmed":
            self._finish(task, TaskStatus.COMPLETED)
            detection.status = "confirmed"
            detection.confirmed_urgency = data["urgency"]
            event = self._emit(EventType.SURVIVOR_CONFIRMED, {**facts, "urgency": data["urgency"]}, who)
            if self.deliver_enabled:
                self._add_task(TaskType.DELIVER, detection.id, detection.cell, data["posterior"], data["urgency"], who)
                self.triggers.append(event)
            return
        attempts = self._attempts[task.id] = self._attempts.get(task.id, 0) + 1
        if data["outcome"] == "dismissed" or attempts >= MAX_VERIFY_ATTEMPTS:
            self._finish(task, TaskStatus.COMPLETED)
            detection.status = "false_alarm"
            self._emit(EventType.FALSE_ALARM_CLOSED, facts, who)
            return
        belief.tasks[task.id] = task.model_copy(
            update={
                "status": TaskStatus.PENDING,
                "assigned_to": None,
                "value_model": ValueModel(urgency="serious", p_real=data["posterior"]),
            }
        )

    def _blockage(self, message: AgentMessage) -> None:
        cell = tuple(message.data["cell"])
        self.belief.set_terrain(cell, message.data["kind"])
        self.new_rubble.add(cell)
        self.triggers.append(self._emit(EventType.BLOCKAGE, {"agent_id": message.sender, "cell": cell}, message.sender))

    def _battery(self, message: AgentMessage) -> None:
        agent = self.belief.agents[message.sender]
        self.belief.agents[agent.id] = agent.model_copy(update={"battery": message.data["battery"]})
        self.triggers.append(self._emit(EventType.BATTERY_FAULT, {"agent_id": agent.id, **message.data}, agent.id))

    def _fault(self, message: AgentMessage) -> None:
        agent = self.belief.agents[message.sender]
        self.belief.agents[agent.id] = agent.model_copy(update={"status": "failed", "route": [], "lease": None})
        self.triggers.append(self._emit(EventType.AGENT_FAILURE, {"agent_id": agent.id, **message.data}, agent.id))
