"""One mission, one clock, any number of consoles.

The session owns the only loop that advances the mission. Every console gets the same
messages, and anything a console asks for is checked and applied between two seconds, so
two open windows can never run the world twice.
"""

import asyncio
import contextlib
import logging
import time
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path

from fastapi import WebSocket

from samanvay.core.crypto import load_or_create_key
from samanvay.core.models import ErrorMessage, ErrorPayload, WSMessage
from samanvay.run.engine import Engine
from samanvay.run.mission import Mission
from samanvay.run.runlog import write_log

logger = logging.getLogger(__name__)
CLIENT_BACKLOG = 400  # A console this far behind is dropped and has to reconnect
MAX_LAG_S = 1.0  # Time lost to a slow forecast is made up for, up to this much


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
        self.log_path: Path | None = None
        self.engine = Engine(family, seed, zone, finished=self._save)

    @property
    def mission(self) -> Mission:
        return self.engine.mission

    def broadcast(self, messages: Iterable[WSMessage]) -> None:
        for message in messages:
            for client in list(self.clients):
                try:
                    client.send(message)
                except ConnectionError:
                    self.clients.discard(client)
                    logger.warning("Dropped a console that was too far behind")

    def welcome(self, client: Client) -> None:
        """Bring a new console up to date."""
        for message in self.engine.welcome():
            client.send(message)

    async def advance(self) -> None:
        """One simulated second. The forecast takes a while, so it runs off the event loop."""
        async with self.lock:
            self.broadcast(await asyncio.to_thread(self.engine.step))

    async def run(self) -> None:
        """Advance the mission at the chosen speed until cancelled."""
        due = time.monotonic()
        while True:
            if not self.engine.running:
                self.wake.clear()
                await self.wake.wait()
                due = time.monotonic()
                continue
            try:
                await self.advance()
            except Exception:
                logger.exception("The mission stopped on an error")
                self.engine.paused = True
                problem = ErrorPayload(message="The mission stopped on an error. See the server log.")
                self.broadcast([ErrorMessage(payload=problem), self.engine.state()])
            due = max(due + 1.0 / self.engine.pace, time.monotonic() - MAX_LAG_S)
            await asyncio.sleep(max(0.0, due - time.monotonic()))

    def _save(self, mission: Mission) -> str | None:
        """Write the signed log of a finished mission."""
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S")
        path = self.runs_dir / f"{mission.sim.scenario_id}-{stamp}.jsonl"
        self.log_path = None
        try:
            write_log(mission, path, load_or_create_key(self.key_path))
        except (OSError, ValueError):
            logger.exception("Could not write the run log")
            return "The run log could not be saved."
        self.log_path = path
        return None

    async def receive(self, client: Client, text: str) -> None:
        """Check one request and carry it out."""
        async with self.lock:
            answer, news = await asyncio.to_thread(self.engine.receive, text)
            for message in answer:
                client.send(message)
            self.broadcast(news)
        self.wake.set()
