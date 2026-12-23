# Running SAMANVAY

There are two forms. On a laptop, one Python process serves the console, the map file and the WebSocket, and nothing is fetched from the internet. On the web, the site is static and the same Python runs in the visitor's browser.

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

There is no login. Anyone who can open the page can command the simulated swarm. Keep it on 127.0.0.1, and do not put this server on the internet.

Before going offline, `dist/`, `.venv/` and `public/mumbai.pmtiles` must exist. Without the map file the 3D view has no city around the mission area, and the flat plate still works.

## In Docker

Not tested yet: there was no Docker on the machine that wrote it. `docker compose up --build` publishes port 8000 on 127.0.0.1 only.

## The website, on your computer

```powershell
npm run build:site
npm run site
```

Open `http://127.0.0.1:4173`. `build:site` downloads about 25 MB of Pyodide files once, checks each against the hash in Pyodide's lock file, and copies them into the build. `npm run site` applies the headers of `vercel.json`, so a content security problem shows up here and not after the release.

`node scripts/check-runtime.mjs python` runs one mission in the browser runtime and in local Python and compares every decision.

## The website, on Vercel

No secrets, no server functions, no storage account.

1. Push the branch to GitHub and merge it to `main` when you are ready.
2. On vercel.com choose Add New, Project, and import the repository. The settings come from `vercel.json`: build command `npm run build:site`, output `dist`. Change nothing.
3. Vercel then builds every push. If only releases should go live, set the production branch to `release` in the project settings.
4. Open the address and check four things:
   - the Brief stage loads and says "Running in this browser"
   - the 3D map shows the city around the zone
   - `/case-study/` opens, and changing a figure runs it
   - a phone shows a recorded mission
5. Check that the map file is served in pieces:

```powershell
curl.exe -s -o NUL -w "%{http_code}" -H "Range: bytes=0-99" https://YOUR-ADDRESS/mumbai.pmtiles
```

It should print `206`. If it prints `200`, the map loads slowly or not at all. Then upload the file to storage that supports range requests, and change the address in `src/map/mapStyle.ts` and `connect-src` in `vercel.json`.
