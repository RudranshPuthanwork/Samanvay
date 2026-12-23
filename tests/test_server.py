"""The console protocol and the HTTP routes."""

import asyncio
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from starlette.testclient import WebSocketTestSession
from starlette.websockets import WebSocketDisconnect

from samanvay.run.engine import Engine
from samanvay.server.app import create_app
from samanvay.server.session import Session

OBJECTIVE = "Assess the whole area, then search sectors B and C, deliver medkits to anyone found"


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    public = tmp_path / "public"
    public.mkdir()
    (public / "mumbai.pmtiles").write_bytes(bytes(range(100)))
    (tmp_path / "secret.json").write_text("{}", encoding="utf-8")
    app = create_app("F1", 42, "practice", tmp_path / "runs", tmp_path / "keys" / "k.pem", public, tmp_path / "no-dist")
    with TestClient(app) as test_client:
        yield test_client


def _until(ws: WebSocketTestSession, kind: str, limit: int = 400) -> dict[str, Any]:
    for _ in range(limit):
        message = ws.receive_json()
        if message["type"] == kind:
            return message  # type: ignore[no-any-return]
    raise AssertionError(f"no {kind} arrived")


def _launch_paused(ws: WebSocketTestSession) -> None:
    ws.send_json({"type": "MISSION_SUBMIT", "objective": OBJECTIVE})
    ws.send_json({"type": "MISSION_CONFIRM"})
    ws.send_json({"type": "SIM_CONTROL", "action": "pause"})
    while _until(ws, "MISSION_STATE")["payload"]["phase"] != "paused":
        pass


def test_map_tiles_support_byte_ranges(client: TestClient) -> None:
    def get(value: str) -> Any:
        return client.get("/mumbai.pmtiles", headers={"Range": value})

    assert client.get("/mumbai.pmtiles").content == bytes(range(100))
    part = get("bytes=10-19")
    assert (part.status_code, part.content, part.headers["content-range"]) == (
        206,
        bytes(range(10, 20)),
        "bytes 10-19/100",
    )
    assert get("bytes=-5").content == bytes(range(95, 100))
    assert get("bytes=90-").content == bytes(range(90, 100))
    assert get("bytes=200-300").status_code == 416


def test_the_debrief_stays_closed_until_the_mission_ends(client: TestClient) -> None:
    assert client.get("/api/report").status_code == 409
    assert client.get("/api/report/log").status_code == 404
    with client.websocket_connect("/ws") as ws:
        _launch_paused(ws)
        assert client.get("/api/report").status_code == 409
        ws.send_json({"type": "MISSION_END"})
        while _until(ws, "MISSION_STATE")["payload"]["phase"] != "ended":
            pass
    report = client.get("/api/report").json()
    assert len(report["survivors"]) == 7
    assert report["log"]["ok"] is True and len(report["log"]["checks"]) >= 3
    assert client.get("/api/report/log").status_code == 200


@pytest.mark.parametrize("origin", ["https://evil.example", "http://127.0.0.1.evil.example"])
def test_other_sites_cannot_drive_the_console(client: TestClient, origin: str) -> None:
    with pytest.raises(WebSocketDisconnect), client.websocket_connect("/ws", headers={"origin": origin}) as ws:
        ws.receive_json()
    with client.websocket_connect("/ws", headers={"origin": "http://localhost:5173"}) as ws:
        assert ws.receive_json()["type"] == "SNAPSHOT"


@pytest.mark.parametrize(
    "text",
    ["not json", "{}", '{"type": "NOPE"}', '{"type": "SIM_CONTROL", "action": "speed", "speed": -4}', "[1, 2]"],
)
def test_bad_messages_get_an_error_and_the_connection_survives(client: TestClient, text: str) -> None:
    with client.websocket_connect("/ws") as ws:
        ws.send_text(text)
        assert _until(ws, "ERROR")["payload"]["message"]
        ws.send_json({"type": "MISSION_SUBMIT", "objective": OBJECTIVE})
        assert _until(ws, "MISSION_STATE")


def test_two_consoles_share_one_clock(client: TestClient) -> None:
    with client.websocket_connect("/ws") as one, client.websocket_connect("/ws") as two:
        one.send_json({"type": "MISSION_SUBMIT", "objective": OBJECTIVE})
        one.send_json({"type": "MISSION_CONFIRM"})
        one.send_json({"type": "SIM_CONTROL", "action": "speed", "speed": 8})
        a = [_until(one, "TICK")["payload"]["t"] for _ in range(6)]
        b = [_until(two, "TICK")["payload"]["t"] for _ in range(6)]
    assert a == b == [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]


def test_an_injection_shows_even_while_paused(client: TestClient) -> None:
    with client.websocket_connect("/ws") as ws:
        _launch_paused(ws)
        ws.send_json({"type": "INJECT_EVENT", "event_type": "WEATHER_CHANGE", "wind_deg": 270, "wind_mps": 6})
        seen: list[dict[str, Any]] = []
        while not any(e["type"] == "WEATHER_CHANGE" for e in seen):
            message = ws.receive_json()
            if message["type"] == "EVENTS":
                seen += message["payload"]
            elif message["type"] == "TICK":
                seen += message["payload"]["events_this_tick"]
        event = next(e for e in seen if e["type"] == "WEATHER_CHANGE")
        assert event["origin"] == "operator_injected"


def test_a_reset_starts_a_new_world_for_everyone(client: TestClient) -> None:
    with client.websocket_connect("/ws") as ws:
        _launch_paused(ws)
        ws.send_json({"type": "SIM_CONTROL", "action": "reset", "seed": 9, "family": "F1"})
        while (fresh := _until(ws, "SNAPSHOT")["payload"])["seed"] != 9:
            pass
        assert fresh["t"] == 0.0 and fresh["mission"]["phase"] == "awaiting"


def test_a_late_console_is_brought_up_to_date(client: TestClient) -> None:
    with client.websocket_connect("/ws") as ws:
        _launch_paused(ws)
        with client.websocket_connect("/ws") as late:
            first = late.receive_json()
            assert first["type"] == "SNAPSHOT"
            assert _until(late, "ESCALATION")["payload"] is None


def test_a_slow_step_does_not_slow_the_mission_clock(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async def steps_in(seconds: float) -> int:
        session = Session("F1", 42, "practice", tmp_path / "runs", tmp_path / "k.pem")
        count = 0

        async def advance() -> None:
            nonlocal count
            count += 1
            if count == 1:
                await asyncio.sleep(0.5)

        monkeypatch.setattr(Engine, "running", True)
        monkeypatch.setattr(session, "advance", advance)
        session.engine.speed = 20.0
        clock = asyncio.create_task(session.run())
        await asyncio.sleep(seconds)
        clock.cancel()
        return count

    assert asyncio.run(steps_in(1.0)) >= 15  # 20 are due; without catching up it would be about 11
