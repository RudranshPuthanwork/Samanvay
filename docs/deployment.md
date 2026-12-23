# Running SAMANVAY

One Python process serves the console, the map file and the WebSocket. Nothing is fetched from the internet while it runs.

There is no login. Anyone who can open the page can command the simulated swarm. Keep it on 127.0.0.1.

## On Windows

```powershell
cd D:\Samanvay
.\.venv\Scripts\Activate.ps1
pip install -r requirements.lock
npm ci
npm run build
python -m samanvay doctor
python -m samanvay serve
```

Open `http://127.0.0.1:8000`. Press Ctrl+C to stop.

`doctor` checks the packages, the built console, the local port, and a 120 s mission that it signs, verifies and replays with the network refused.

## In Docker

Not tested yet: there was no Docker on the machine that wrote it.

```powershell
docker compose up --build
```

`compose.yaml` publishes port 8000 on 127.0.0.1 only.

## Before going offline

`dist/`, `.venv/` and `public/mumbai.pmtiles` must exist. Without the map file the 3D view has no city around the mission area, and the flat plate still works.

## Public website

Planned for M4. It will be a static site that runs the same Python in the browser. This server is not meant to be put on the internet.
