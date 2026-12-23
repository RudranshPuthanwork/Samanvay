"""Escalations: questions only a person should answer (Spec 6.6.2).

One question at a time, at most one a minute, always with a deadline in simulated time
and a safe default. An unanswered question never stalls the mission.
"""

from dataclasses import dataclass

from samanvay.core.constants import ESCALATION_MIN_INTERVAL_S, ESCALATION_TIMEOUT_S
from samanvay.core.models import EscalationOption, EscalationPayload, Forecast, ForecastCandidate


def default_option(candidates: list[ForecastCandidate], p1_fail_floor: float) -> str:
    """Lowest agent-loss risk among plans that keep the rescues; else fewest failed rescues."""
    keeps = [c for c in candidates if c.p_p1_fail <= p1_fail_floor]
    if keeps:
        return min(keeps, key=lambda c: (c.p_agent_loss, -c.esa_mean)).plan_id
    return min(candidates, key=lambda c: (c.p_p1_fail, c.p_agent_loss)).plan_id


@dataclass(frozen=True)
class Resolution:
    option: str
    response_s: float
    timed_out: bool


class EscalationManager:
    """Holds the open question, if any."""

    def __init__(self, timeout_s: float = ESCALATION_TIMEOUT_S, min_interval_s: float = ESCALATION_MIN_INTERVAL_S):
        self.timeout_s = timeout_s
        self.min_interval_s = min_interval_s
        self.active: EscalationPayload | None = None
        self.count = 0
        self._last_opened: float | None = None

    def may_open(self, t: float) -> bool:
        if self.active is not None:
            return False
        return self._last_opened is None or t - self._last_opened >= self.min_interval_s

    def open(
        self,
        t: float,
        forecast: Forecast,
        reason: str,
        titles: dict[str, str],
        p1_fail_floor: float,
        target_cell: tuple[int, int] | None = None,
    ) -> EscalationPayload:
        """Put the plans on the front of a forecast to the operator."""
        front = [c for c in forecast.candidates if c.plan_id in forecast.front]
        default = default_option(front, p1_fail_floor)
        self.count += 1
        self._last_opened = t
        self.active = EscalationPayload(
            escalation_id=self.count,
            opened_t=t,
            trigger_reason=reason,
            deadline_t=t + self.timeout_s,
            default_option_id=default,
            mission_at_risk=forecast.mission_at_risk,
            target_cell=target_cell,
            options=[
                EscalationOption(
                    id=c.plan_id,
                    title=titles.get(c.plan_id, c.plan_id),
                    tradeoff_summary=c.summary,
                    esa_mean=c.esa_mean,
                    esa_ci95=c.esa_ci95,
                    p_agent_loss=c.p_agent_loss,
                    p_agent_loss_ci95=c.p_agent_loss_ci95,
                    p_p1_fail=c.p_p1_fail,
                    routes=c.routes,
                    losses=c.losses,
                    is_default=c.plan_id == default,
                )
                for c in front
            ],
        )
        return self.active

    def respond(self, escalation_id: int, option: str, t: float) -> Resolution:
        """The operator's answer. Raises ValueError when it does not fit the open question."""
        if self.active is None or self.active.escalation_id != escalation_id:
            raise ValueError("That question is no longer open")
        if option not in {o.id for o in self.active.options}:
            raise ValueError(f"{option} is not one of the options")
        return self._close(option, t, timed_out=False)

    def tick(self, t: float) -> Resolution | None:
        """Apply the default once the deadline has passed."""
        if self.active is None or t < self.active.deadline_t:
            return None
        return self._close(self.active.default_option_id, t, timed_out=True)

    def withdraw(self) -> None:
        self.active = None

    def _close(self, option: str, t: float, timed_out: bool) -> Resolution:
        assert self.active is not None
        opened = self.active.opened_t
        self.active = None
        return Resolution(option, round(t - opened, 1), timed_out)
