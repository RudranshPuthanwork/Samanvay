"""What agents say over the radio, and what they are sent (Spec 6.4.5, 5.5)."""

from dataclasses import dataclass, field
from typing import Any, Literal

from samanvay.core.grid import Router
from samanvay.core.models import EventOrigin, EventType, Leg

MessageType = Literal["TELEMETRY", "DETECTION", "TASK_DONE", "BLOCKAGE", "BATTERY_ANOMALY", "AGENT_FAULT"]


@dataclass
class AgentMessage:
    """One message from an agent, waiting onboard or in the base-link queue.

    ``TELEMETRY`` data: pos, alt_band, battery, kits, status, plan_version, done_legs,
    route (cells still to visit), looks (x, y, low_pass) that saw nothing, and terrain
    (x, y, kind) that differs from the old map.
    """

    id: str
    sender: str
    type: MessageType
    created_t: float
    data: dict[str, Any] = field(default_factory=dict)


def merge_telemetry(older: AgentMessage, newer: AgentMessage) -> AgentMessage:
    """Fold two telemetry messages into one, so a slow link never drops an observation."""
    data = dict(newer.data)
    data["looks"] = older.data["looks"] + newer.data["looks"]
    data["terrain"] = older.data["terrain"] + newer.data["terrain"]
    return AgentMessage(older.id, older.sender, "TELEMETRY", older.created_t, data)


@dataclass(frozen=True)
class PlanUpload:
    """A plan as sent to an agent, with the map it needs to get home on its own."""

    version: int
    legs: tuple[Leg, ...]
    router: Router
    silence_limit_s: float
    hold: bool = False


@dataclass(frozen=True)
class PublicEvent:
    """Something everyone at the base learns without an agent reporting it."""

    type: EventType
    origin: EventOrigin
    data: dict[str, Any]
