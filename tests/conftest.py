"""Shared fixtures. The long mission runs once per session."""

from dataclasses import dataclass, field

import pytest

from samanvay.core.models import DecisionRecord, Event, EventType, Forecast
from samanvay.run.mission import Mission

OBJECTIVE = (
    "Assess the whole area, then search sectors B and C, deliver medkits to anyone found, "
    "keep everyone in contact, avoid the smoke."
)


@dataclass
class Recorded:
    mission: Mission
    events: list[Event] = field(default_factory=list)
    decisions: list[DecisionRecord] = field(default_factory=list)
    forecasts: list[Forecast] = field(default_factory=list)

    def run(self, until: float) -> None:
        while self.mission.belief.t < until:
            result = self.mission.step()
            self.events += result.events
            self.decisions += result.decisions
            if result.forecast is not None:
                self.forecasts.append(result.forecast)

    def seen(self, kind: EventType) -> list[Event]:
        return [e for e in self.events if e.type == kind]


def launch(seed: int = 42, objective: str = OBJECTIVE) -> Recorded:
    mission = Mission("F1", seed)
    mission.submit(objective)
    mission.confirm()
    mission.take_result()
    return Recorded(mission)


@pytest.fixture(scope="session")
def long_run() -> Recorded:
    """Ten minutes of an undisturbed mission on seed 42."""
    recorded = launch()
    recorded.run(600.0)
    recorded.mission.end()
    return recorded
