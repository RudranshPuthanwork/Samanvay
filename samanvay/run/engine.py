"""A mission and the messages a console exchanges with it, without any transport.

The server feeds this from a WebSocket. The browser version feeds it from a Web Worker, so
both run the same Python and speak the same protocol. With a rival, a second mission runs
on the same disaster in step with the first, planned another way.
"""

from collections.abc import Callable
from typing import Any

from pydantic import ValidationError

from samanvay.core.constants import MISSION_DURATION_S
from samanvay.core.models import (
    INBOUND,
    CommsMessage,
    DecisionMessage,
    ErrorMessage,
    ErrorPayload,
    EscalationMessage,
    EscalationResponse,
    EventOrigin,
    EventsMessage,
    EventType,
    ForecastMessage,
    InjectEvent,
    MissionConfirm,
    MissionEnd,
    MissionStateMessage,
    MissionSubmit,
    OperatorCommand,
    PolicySet,
    RivalMessage,
    ScriptedInput,
    SetNoFlyPolygon,
    SimControl,
    SnapshotMessage,
    TaskOverride,
    TickMessage,
    WSMessage,
)
from samanvay.core.setup import MissionSetup
from samanvay.run.baselines import PLANNERS, make_mission
from samanvay.run.mission import Mission, RequestError, StepResult
from samanvay.run.runlog import apply_input
from samanvay.run.view import TickView, mission_state, snapshot

Finished = Callable[[Mission], str | None]


class Engine:
    """Runs one mission, and a rival if asked, and says what a console should hear.

    ``finished`` is called once when a mission ends, to save its log. It may return a
    message for the operator.
    """

    def __init__(
        self,
        family: str,
        seed: int,
        zone: str,
        setup: MissionSetup | None = None,
        rival: str | None = None,
        inputs: list[ScriptedInput] | None = None,
        finished: Finished = lambda _: None,
        n_rollouts: int | None = None,
    ) -> None:
        self._finished = finished
        self._n_rollouts = n_rollouts
        self.load(family, seed, zone, setup, rival, inputs)

    def load(
        self,
        family: str,
        seed: int,
        zone: str,
        setup: MissionSetup | None = None,
        rival: str | None = None,
        inputs: list[ScriptedInput] | None = None,
    ) -> None:
        """Start over with another scenario. ``inputs`` are carried out at their times."""
        if rival is not None and rival not in PLANNERS:
            raise RequestError(f"There is no planner called {rival}.")
        try:
            against = None if rival is None else make_mission(rival, family, seed, zone, setup)
        except ImportError as error:
            raise RequestError(f"{PLANNERS[rival or '']} needs OR-Tools, which is not installed here.") from error
        self.mission, self.rival = Mission(family, seed, zone, setup), against
        for mission in self._missions():
            if self._n_rollouts is not None:
                mission.n_rollouts = self._n_rollouts
        self.view = TickView(self.mission)
        self.rival_view = None if self.rival is None else TickView(self.rival)
        self.paused = False
        self.speed = 1.0
        self.script = sorted((i.model_dump(mode="json") for i in inputs or []), key=lambda i: float(i["t"]))
        self._play_script()

    def _missions(self) -> list[Mission]:
        return [m for m in (self.mission, self.rival) if m is not None]

    def _play_script(self) -> None:
        """Carry out the inputs that are due, before the next second starts."""
        while self.script and self.script[0]["t"] <= self.mission.belief.t:
            entry = self.script.pop(0)
            both = entry["input"] in ("submit", "confirm", "inject", "no_fly")
            for mission in self._missions() if both else [self.mission]:
                try:
                    apply_input(mission, entry)
                except RequestError:
                    continue  # It was refused in the original run too.

    @property
    def running(self) -> bool:
        return self.mission.phase == "running" and not self.paused

    @property
    def pace(self) -> float:
        """Simulated seconds per second. A person gets the full time to answer a question."""
        return 1.0 if self.mission.escalations.active is not None else self.speed

    # ------------------------------------------------------------------ outgoing

    def state(self) -> MissionStateMessage:
        return MissionStateMessage(payload=mission_state(self.mission, self.paused, self.speed))

    def welcome(self) -> list[WSMessage]:
        """Bring a new console up to date."""
        mission = self.mission
        rival = self.rival.planner if self.rival is not None else None
        out: list[WSMessage] = [
            SnapshotMessage(payload=snapshot(mission, self.paused, self.speed, rival)),
            EventsMessage(payload=mission.events[-200:]),
            *(DecisionMessage(payload=record) for record in mission.log.records[-200:]),
        ]
        if mission.forecast is not None:
            out.append(ForecastMessage(payload=mission.forecast))
        if self.rival is not None:
            out.append(RivalMessage(payload=TickView(self.rival, fresh=True).rival()))
        return [*out, EscalationMessage(payload=mission.escalations.active)]

    def _news(self, result: StepResult, tick: bool) -> list[WSMessage]:
        out: list[WSMessage] = []
        if tick:
            out += [TickMessage(payload=self.view.tick(result)), CommsMessage(payload=self.view.comms(result))]
            if self.rival_view is not None:
                out.append(RivalMessage(payload=self.rival_view.rival()))
        elif result.events:
            out.append(EventsMessage(payload=result.events))
        if result.forecast is not None:
            out.append(ForecastMessage(payload=result.forecast))
        out += [DecisionMessage(payload=record) for record in result.decisions]
        if result.escalation_changed:
            out.append(EscalationMessage(payload=self.mission.escalations.active))
        return out

    # ------------------------------------------------------------------ the clock

    def step(self) -> list[WSMessage]:
        """One simulated second of every mission."""
        if self.mission.phase != "running":
            return []
        self._play_script()
        if self.mission.phase != "running":  # The script ended it
            return self._finish()
        result = self.mission.step()
        if self.rival is not None and self.rival.phase == "running":
            self.rival.step()
        out = self._news(result, tick=True)
        if self.mission.belief.t >= MISSION_DURATION_S:
            out += self._finish()
        return out

    def _finish(self) -> list[WSMessage]:
        for mission in self._missions():
            mission.end()
        out = self._news(self.mission.take_result(), tick=False)
        problem = self._finished(self.mission)
        if problem is not None:
            out.append(ErrorMessage(payload=ErrorPayload(message=problem)))
        return [*out, self.state()]

    # ------------------------------------------------------------------ incoming

    def receive(self, text: str) -> tuple[list[WSMessage], list[WSMessage]]:
        """Check one request and carry it out. Returns what the sender hears, and what everyone hears."""
        try:
            message = INBOUND.validate_json(text)
        except ValidationError as error:
            return [ErrorMessage(payload=ErrorPayload(message=_first(error)))], []
        try:
            out = self._handle(message)
        except RequestError as error:
            return [ErrorMessage(payload=ErrorPayload(message=str(error), request=message.type))], []
        out += self._news(self.mission.take_result(), tick=False)
        if not isinstance(message, (MissionSubmit, MissionConfirm, PolicySet, SimControl, MissionEnd)):
            out.append(self.state())  # The list of inputs has grown
        if self.paused and isinstance(message, (InjectEvent, OperatorCommand, SetNoFlyPolygon)):
            out += self.step()  # Show the effect even while paused
        return [], out

    def _handle(self, message: object) -> list[WSMessage]:
        mission = self.mission
        shared = [m for m in self._missions() if m.phase not in ("ended",)]
        if isinstance(message, MissionSubmit):
            for m in shared:
                m.submit(message.objective)
        elif isinstance(message, MissionConfirm):
            for m in shared:
                m.confirm()
            self.paused = False
        elif isinstance(message, MissionEnd):
            if mission.phase != "running":
                raise RequestError("No mission is running.")
            return self._finish()
        elif isinstance(message, InjectEvent):
            self._inject(message)
        elif isinstance(message, OperatorCommand):
            mission.command(message.agent_id, message.target_cell)
        elif isinstance(message, TaskOverride):
            mission.assign(message.task_id, message.agent_id)
        elif isinstance(message, EscalationResponse):
            mission.respond(message.escalation_id, message.chosen_option)
        elif isinstance(message, PolicySet):
            mission.set_policy(message.policy)
        elif isinstance(message, SetNoFlyPolygon):
            for m in shared or [mission]:
                m.set_no_fly(message.polygon)
        elif isinstance(message, SimControl) and self._control(message):
            return self.welcome()
        if isinstance(message, (MissionSubmit, MissionConfirm, PolicySet, SimControl)):
            return [self.state()]
        return []

    def _inject(self, message: InjectEvent) -> None:
        """What goes wrong goes wrong for the rival too."""
        for mission in self._missions():
            mission.inject(
                EventType(message.event_type),
                EventOrigin.OPERATOR_INJECTED,
                cell=message.cell,
                agent_id=message.agent_id,
                duration_s=message.duration_s,
                wind_deg=message.wind_deg,
                wind_mps=message.wind_mps,
            )

    def _control(self, message: SimControl) -> bool:
        """Returns whether a new scenario was loaded."""
        if message.action == "play":
            self.paused = False
        elif message.action == "pause":
            self.paused = True
        elif message.action == "speed":
            self.speed = message.speed
        else:
            self.load(
                message.family, message.seed, message.zone, parse_setup(message.setup), message.rival, message.inputs
            )
            return True
        return False


def parse_setup(data: dict[str, Any] | None) -> MissionSetup:
    """A setup from outside, checked, with a readable complaint when it does not hold up."""
    try:
        return MissionSetup.model_validate(data or {})
    except ValidationError as error:
        raise RequestError(_first(error)) from error


def _first(error: ValidationError) -> str:
    first = error.errors()[0]
    message = str(first["msg"]).removeprefix("Value error, ")
    field = ".".join(str(part) for part in first["loc"])
    return f"{field}: {message}" if field else message
