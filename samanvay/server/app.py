"""HTTP and WebSocket server for the console (Spec 5.2, 5.3.8).

Everything runs on this machine. The server listens on the loopback address unless told
otherwise, answers only pages it served or the local development server, and never opens
an outgoing connection.
"""

import asyncio
import contextlib
import json
import mimetypes
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from fastapi import FastAPI, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from samanvay.core.constants import MISSION_DURATION_S
from samanvay.core.zones import DEFAULT_ZONE
from samanvay.run.runlog import verify
from samanvay.server.session import Client, Session

mimetypes.add_type("text/javascript", ".mjs")  # The Windows registry maps .mjs to text/plain

ROOT = Path(__file__).resolve().parents[2]
_RANGE = re.compile(r"bytes=(\d*)-(\d*)")
_LOCAL_HOSTS = {"127.0.0.1", "localhost", "[::1]", "::1"}


def allowed_origin(origin: str | None, host: str | None) -> bool:
    """Accept pages from this server or this machine, so no other site can drive the console."""
    if origin is None:
        return True  # Not a browser
    parts = urlsplit(origin)
    return parts.hostname in _LOCAL_HOSTS or parts.netloc == host


def ranged(path: Path, header: str | None, media_type: str) -> Response:
    """Serve a file, or one byte range of it (RFC 9110, single range)."""
    size = path.stat().st_size
    match = _RANGE.fullmatch(header.strip()) if header else None
    if match is None or match.groups() == ("", ""):
        return FileResponse(path, media_type=media_type, headers={"Accept-Ranges": "bytes"})
    first, last = match.groups()
    if first:
        start, end = int(first), min(int(last), size - 1) if last else size - 1
    else:
        start, end = max(0, size - int(last)), size - 1  # The last N bytes
    if start > end or start >= size:
        return Response(status_code=416, headers={"Content-Range": f"bytes */{size}"})
    with path.open("rb") as handle:
        handle.seek(start)
        body = handle.read(end - start + 1)
    headers = {"Content-Range": f"bytes {start}-{end}/{size}", "Accept-Ranges": "bytes"}
    return Response(body, status_code=206, headers=headers, media_type=media_type)


def _debrief(session: Session) -> dict[str, Any]:
    """The debrief, from the finished mission and the log on disk."""
    mission = session.mission
    log: dict[str, Any] = {"saved": False, "checks": [], "ok": False, "file": None}
    if session.log_path is not None:
        result = verify(session.log_path)
        log = {
            "saved": True,
            "file": session.log_path.name,
            "ok": result.ok,
            "checks": [{"name": n, "ok": ok, "detail": d} for n, ok, d in result.checks],
        }
    return {
        "scenario_id": mission.sim.scenario_id,
        "objective": mission.objective,
        "duration_s": mission.belief.t,
        "planned_s": MISSION_DURATION_S,
        "aid_achieved": round(mission.intake.aid_achieved, 2),
        "duplicate_tasks": mission.intake.duplicates,
        "escalations": mission.escalations.count,
        "agents": [{"id": a.id, "status": a.status, "battery": a.battery} for a in mission.belief.agents.values()],
        "survivors": [
            {
                "id": s.id,
                "cell": s.cell,
                "urgency": s.urgency,
                "detected_t": s.t_detected,
                "aided_t": s.t_aided,
                "aided_by": s.aided_by,
            }
            for s in mission.outcomes
        ],
        "events": [e.model_dump(mode="json") for e in mission.events],
        "decisions": [r.model_dump(mode="json") for r in mission.log.records],
        "log": log,
    }


def create_app(
    family: str = "F1",
    seed: int = 42,
    zone: str = DEFAULT_ZONE,
    runs_dir: Path = ROOT / "runs",
    key_path: Path = ROOT / "keys" / "samanvay.pem",
    public_dir: Path = ROOT / "public",
    dist_dir: Path = ROOT / "dist",
) -> FastAPI:
    """Build the application around one mission session."""
    session = Session(family, seed, zone, runs_dir, key_path)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        clock = asyncio.create_task(session.run())
        yield
        clock.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await clock

    app = FastAPI(title="SAMANVAY", version="3.0.0", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.state.session = session

    def zone_ids() -> set[str]:
        return {p.stem for p in (public_dir / "zones").glob("*.json")}

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "scenario": session.mission.sim.scenario_id, "phase": session.mission.phase}

    @app.get("/mumbai.pmtiles")
    def map_tiles(request: Request) -> Response:
        path = public_dir / "mumbai.pmtiles"
        if not path.exists():
            return JSONResponse({"error": "The map file is not installed"}, status_code=404)
        return ranged(path, request.headers.get("range"), "application/vnd.pmtiles")

    @app.get("/api/zones")
    def zones() -> Response:
        path = public_dir / "zones.json"
        if not path.exists():
            return JSONResponse({"zones": [], "default_zone_id": None})
        return JSONResponse(json.loads(path.read_text(encoding="utf-8")))

    @app.get("/api/zones/{zone_id}")
    def zone_file(zone_id: str) -> Response:
        if zone_id not in zone_ids():  # Only names found on disk, never a path from the request
            return JSONResponse({"error": "There is no such zone"}, status_code=404)
        return FileResponse(public_dir / "zones" / f"{zone_id}.json", media_type="application/json")

    @app.get("/api/report")
    async def report() -> Response:
        if session.mission.phase != "ended":
            return JSONResponse({"error": "The debrief opens when the mission ends"}, status_code=409)
        return JSONResponse(json.loads(json.dumps(await asyncio.to_thread(_debrief, session))))

    @app.get("/api/report/log")
    def run_log() -> Response:
        if session.log_path is None:
            return JSONResponse({"error": "No run log has been saved"}, status_code=404)
        return FileResponse(session.log_path, media_type="application/x-ndjson", filename=session.log_path.name)

    @app.get("/api/evidence")
    def evidence() -> dict[str, Any]:
        """Evaluation results. There are none yet: the evaluation is Milestone 5."""
        return {"valid": False, "summary": "No valid evaluation yet", "entries": []}

    @app.websocket("/ws")
    async def console(socket: WebSocket) -> None:
        if not allowed_origin(socket.headers.get("origin"), socket.headers.get("host")):
            await socket.close(code=1008)
            return
        await socket.accept()
        client = Client(socket)
        async with session.lock:
            session.welcome(client)
            session.clients.add(client)
        pump = asyncio.create_task(client.pump())
        try:
            while client in session.clients:
                await session.receive(client, await socket.receive_text())
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            session.clients.discard(client)
            pump.cancel()
            with contextlib.suppress(asyncio.CancelledError, WebSocketDisconnect, RuntimeError):
                await pump

    if (dist_dir / "index.html").exists():
        # Every built file is served from dist; unknown paths get a plain 404.
        app.mount("/", StaticFiles(directory=dist_dir, html=True), name="console")
    else:

        @app.get("/")
        def not_built() -> dict[str, str]:
            return {"status": "The console is not built. Run: npm run build"}

    return app
