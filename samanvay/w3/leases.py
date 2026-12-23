"""Leases: how a plan stays correct when an agent goes silent (Spec 6.4.3).

A lease is a promise with an end time. While it runs, nobody else is given the task, even
if the agent cannot be heard. When it runs out in silence, the task is released, because
by then the agent has either finished or is not going to.
"""

from samanvay.core.constants import LEASE_MARGIN_S, SILENCE_RETURN_FACTOR
from samanvay.core.models import AgentState, Lease
from samanvay.core.registry import STANDARD_AGENT_TYPES


def lease_expiry(agent_type: str, t: float, expected_done_t: float) -> float:
    """``t + ETA (1 + 2 cv) + 30 s``: late by two sigma is still on time."""
    cv = STANDARD_AGENT_TYPES[agent_type].drain_cv
    return round(t + max(0.0, expected_done_t - t) * (1.0 + 2.0 * cv) + LEASE_MARGIN_S, 1)


def silence_limit_s(lease_length_s: float) -> float:
    """How long an agent works on in silence before it heads home by itself."""
    return SILENCE_RETURN_FACTOR * max(LEASE_MARGIN_S, lease_length_s)


class LeaseManager:
    """One lease per held task. Renewed while the agent is in contact, frozen when it is not."""

    def __init__(self) -> None:
        self._leases: dict[str, tuple[str, float]] = {}  # task -> (agent, expiry)

    def renew(self, agent: AgentState, t: float, expected_done: dict[str, float]) -> None:
        """Replace an agent's leases with ones for the tasks it now holds."""
        self.release_agent(agent.id)
        for task_id, done_t in expected_done.items():
            self._leases[task_id] = (agent.id, lease_expiry(agent.type, t, done_t))

    def release(self, task_id: str) -> None:
        self._leases.pop(task_id, None)

    def release_agent(self, agent_id: str) -> None:
        self._leases = {k: v for k, v in self._leases.items() if v[0] != agent_id}

    def expiry(self, task_id: str) -> float | None:
        held = self._leases.get(task_id)
        return held[1] if held else None

    def current(self, queue: list[str]) -> Lease | None:
        """The lease on the first task in an agent's queue, for display."""
        if not queue or queue[0] not in self._leases:
            return None
        return Lease(task=queue[0], expires_t=self._leases[queue[0]][1])

    def expired(self, agent_id: str, t: float) -> list[str]:
        return [task for task, (aid, until) in self._leases.items() if aid == agent_id and t >= until]
