"""One mission, one clock, any number of consoles.

The session owns the only loop that advances the mission. Every console gets the same
messages, and anything a console asks for is checked and applied between two seconds, so
two open windows can never run the world twice.
"""

import asyncio
import contextlib
import logging
import time
from datetime import UTC, datetime
from pathlib import Path

from fastapi import WebSocket
from pydantic import ValidationError

from samanvay.core.constants import MISSION_DURATION_S
from samanvay.core.crypto import load_or_create_key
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
    SetNoFlyPolygon,
    SimControl,
    SnapshotMessage,
    TaskOverride,
    TickMessage,
    WSMessage,
)
from samanvay.run.mission import Mission, RequestError, StepResult
from samanvay.run.runlog import write_log
from samanvay.run.view import TickView, mission_state, snapshot

logger = logging.getLogger(__name__)
CLIENT_BACKLOG = 400  # A console this far behind is dropped and has to reconnect


class Client:
    """One open console with its own outgoing queue, so a slow one cannot stall the rest."""

    def __init__(self, socket: WebSocket) -> None:
        self.socket = socket
        self.outgoing: asyncio.Queue[str] = asyncio.Queue(CLIENT_BACKLOG)

    def send(self, message: WSMessage) -> None:
        with contextlib.suppress(asyncio.QueueFull):
            self.outgoing.put_nowait(message.model_dump_json())
            return
        raise ConnectionError("Console is too far behind")

    async def pump(self) -> None:
        while True:
            await self.socket.send_text(await self.outgoing.get())


class Session:
    """The mission being run by this server."""

    def __init__(self, family: str, seed: int, zone: str, runs_dir: Path, key_path: Path) -> None:
        self.runs_dir, self.key_path = runs_dir, key_path
        self.clients: set[Client] = set()
        self.lock = asyncio.Lock()
        self.wake = asyncio.Event()
        self._start(family, seed, zone)

    def _start(self, family: str, seed: int, zone: str) -> None:
        self.mission = Mission(family, seed, zone)
        self.view = TickView(self.mission)
        self.paused = False
        self.speed = 1.0
        self.log_path: Path | None = None

    # ------------------------------------------------------------------ outgoing

    def broadcast(self, message: WSMessage) -> None:
        for client in list(self.clients):
            try:
                client.send(message)
            except ConnectionError:
                self.clients.discard(client)
                logger.warning("Dropped a console that was too far behind")

    def _state(self) -> MissionStateMessage:
        return MissionStateMessage(payload=mission_state(self.mission, self.paused, self.speed))

    def welcome(self, client: Client) -> None:
        """Bring a new console up to date."""
        mission = self.mission
        client.send(SnapshotMessage(payload=snapshot(mission, self.paused, self.speed)))
        client.send(EventsMessage(payload=mission.events[-200:]))
        for record in mission.log.records[-200:]:
            client.send(DecisionMessage(payload=record))
        if mission.forecast is not None:
            client.send(ForecastMessage(payload=mission.forecast))
        client.send(EscalationMessage(payload=mission.escalations.active))

    def _publish(self, result: StepResult, tick: bool) -> None:
        if tick:
            self.broadcast(TickMessage(payload=self.view.tick(result)))
            self.broadcast(CommsMessage(payload=self.view.comms(result)))
        elif result.events:
            self.broadcast(EventsMessage(payload=result.events))
        if result.forecast is not None:
            self.broadcast(ForecastMessage(payload=result.forecast))
        for record in result.decisions:
            self.broadcast(DecisionMessage(payload=record))
        if result.escalation_changed:
            self.broadcast(EscalationMessage(payload=self.mission.escalations.active))

    # ------------------------------------------------------------------ the clock

    async def advance(self) -> None:
        """One simulated second. The forecast takes a while, so it runs off the event loop."""
        async with self.lock:
            if self.mission.phase != "running":
                return
            result = await asyncio.to_thread(self.mission.step)
            self._publish(result, tick=True)
            if self.mission.belief.t >= MISSION_DURATION_S:
                self._finish()

    async def run(self) -> None:
        """Advance the mission at the chosen speed until cancelled."""
        while True:
            if self.mission.phase != "running" or self.paused:
                self.wake.clear()
                await self.wake.wait()
                continue
            started = time.monotonic()
            try:
                await self.advance()
            except Exception:
                logger.exception("The mission stopped on an error")
                self.paused = True
                problem = ErrorPayload(message="The mission stopped on an error. See the server log.")
                self.broadcast(ErrorMessage(payload=problem))
                self.broadcast(self._state())
            await asyncio.sleep(max(0.0, 1.0 / self.speed - (time.monotonic() - started)))

    def _finish(self) -> None:
        """Close the mission and write its signed log."""
        self.mission.end()
        self._publish(self.mission.take_result(), tick=False)
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S")
        path = self.runs_dir / f"{self.mission.sim.scenario_id}-{stamp}.jsonl"
        try:
            write_log(self.mission, path, load_or_create_key(self.key_path))
            self.log_path = path
        except (OSError, ValueError):
            logger.exception("Could not write the run log")
            self.broadcast(ErrorMessage(payload=ErrorPayload(message="The run log could not be saved.")))
        self.broadcast(self._state())

    # ------------------------------------------------------------------ incoming

    async def receive(self, client: Client, text: str) -> None:
        """Check one request and carry it out."""
        try:
            message = INBOUND.validate_json(text)
        except ValidationError as error:
            first = error.errors()[0]
            field = ".".join(str(part) for part in first["loc"]) or "message"
            client.send(ErrorMessage(payload=ErrorPayload(message=f"{field}: {first['msg']}")))
            return
        try:
            async with self.lock:
                self._handle(message)
                self._publish(self.mission.take_result(), tick=False)
        except RequestError as error:
            client.send(ErrorMessage(payload=ErrorPayload(message=str(error), request=message.type)))
            return
        if self.paused and isinstance(message, (InjectEvent, OperatorCommand, SetNoFlyPolygon)):
            await self.advance()  # Show the effect even while paused
        self.wake.set()

    def _handle(self, message: object) -> None:
        mission = self.mission
        if isinstance(message, MissionSubmit):
            mission.submit(message.objective)
        elif isinstance(message, MissionConfirm):
            mission.confirm()
            self.paused = False
        elif isinstance(message, MissionEnd):
            if mission.phase != "running":
                raise RequestError("No mission is running.")
            self._finish()
        elif isinstance(message, InjectEvent):
            mission.inject(
                EventType(message.event_type),
                EventOrigin.OPERATOR_INJECTED,
                cell=message.cell,
                agent_id=message.agent_id,
                duration_s=message.duration_s,
                wind_deg=message.wind_deg,
                wind_mps=message.wind_mps,
            )
        elif isinstance(message, OperatorCommand):
            mission.command(message.agent_id, message.target_cell)
        elif isinstance(message, TaskOverride):
            mission.assign(message.task_id, message.agent_id)
        elif isinstance(message, EscalationResponse):
            mission.respond(message.escalation_id, message.chosen_option)
        elif isinstance(message, PolicySet):
            mission.set_policy(message.policy)
        elif isinstance(message, SetNoFlyPolygon):
            mission.set_no_fly(message.polygon)
        elif isinstance(message, SimControl):
            self._control(message)
        if isinstance(message, (MissionSubmit, MissionConfirm, PolicySet, SimControl)):
            self.broadcast(self._state())

    def _control(self, message: SimControl) -> None:
        if message.action == "play":
            self.paused = False
        elif message.action == "pause":
            self.paused = True
        elif message.action == "speed":
            self.speed = message.speed
        else:
            self._start(message.family, message.seed, message.zone)
            for client in list(self.clients):
                self.welcome(client)
