"""The rate-limited base link (Spec 6.4.5).

At most ``MESSAGES_PER_TICK`` messages get through each second. The order is a fixed table
by message type plus an ageing term, so nothing waits forever. Ordering by the value of
information (Spec 6.5.6) is not built.
"""

from typing import Final

from samanvay.core.constants import MESSAGE_AGEING_PER_S, MESSAGES_PER_TICK
from samanvay.core.messages import AgentMessage, MessageType, merge_telemetry
from samanvay.core.models import CommsQueueItem

TYPE_PRIORITY: Final[dict[MessageType, float]] = {
    "DETECTION": 1.0,
    "AGENT_FAULT": 0.95,
    "BLOCKAGE": 0.9,
    "BATTERY_ANOMALY": 0.8,
    "TASK_DONE": 0.7,
    "TELEMETRY": 0.1,
}


class CommsQueue:
    """Messages that have reached the mesh and wait for the base link."""

    def __init__(self, budget: int = MESSAGES_PER_TICK) -> None:
        self.budget = budget
        self._waiting: list[AgentMessage] = []

    def enqueue(self, message: AgentMessage) -> None:
        """Add a message. Telemetry from one agent is folded into a single entry."""
        if message.type == "TELEMETRY":
            for i, old in enumerate(self._waiting):
                if old.type == "TELEMETRY" and old.sender == message.sender:
                    self._waiting[i] = merge_telemetry(old, message)
                    return
        self._waiting.append(message)

    @staticmethod
    def priority(message: AgentMessage, t: float) -> float:
        return TYPE_PRIORITY[message.type] + MESSAGE_AGEING_PER_S * max(0.0, t - message.created_t)

    def dispatch(self, t: float) -> list[AgentMessage]:
        """Take the messages that get through this second, most urgent first."""
        self._waiting.sort(key=lambda m: (-self.priority(m, t), m.created_t))
        sent, self._waiting = self._waiting[: self.budget], self._waiting[self.budget :]
        return sent

    def view(self, messages: list[AgentMessage], t: float) -> list[CommsQueueItem]:
        return [
            CommsQueueItem(
                id=m.id,
                sender=m.sender,
                type=m.type,
                priority=round(self.priority(m, t), 2),
                waited_s=round(max(0.0, t - m.created_t), 1),
            )
            for m in messages
        ]

    @property
    def waiting(self) -> list[AgentMessage]:
        return self._waiting
