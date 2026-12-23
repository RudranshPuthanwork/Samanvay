"""Command line: ``python -m samanvay <command>``."""

import argparse
import json
import platform
import socket
import sys
import tempfile
import time
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path
from typing import NoReturn
from unittest import mock

from samanvay import __version__
from samanvay.core.constants import MISSION_DURATION_S
from samanvay.core.crypto import (
    generate_private_key,
    load_or_create_key,
    load_private_key,
    public_hex,
    save_private_key,
)
from samanvay.core.setup import FAMILIES
from samanvay.core.zones import DEFAULT_ZONE, ZONES
from samanvay.run.mission import Mission
from samanvay.run.runlog import RunLogError, replay, verify, write_log
from samanvay.sim.scenario_generator import generate_scenario

ROOT = Path(__file__).resolve().parents[1]
KEY_PATH = ROOT / "keys" / "samanvay.pem"
DEFAULT_OBJECTIVE = (
    "Assess the whole area, then search sectors B and C, deliver medkits to anyone found, "
    "keep everyone in contact, avoid the smoke."
)


def _fail(message: str) -> NoReturn:
    print(message, file=sys.stderr)
    raise SystemExit(1)


def _launch(family: str, seed: int, zone: str, objective: str) -> Mission:
    mission = Mission(family, seed, zone)
    parsed = mission.submit(objective)
    if parsed.spec is None:
        _fail(f"Mission refused: {parsed.refusal}")
    for line in parsed.phase_lines:
        print(f"  {line}")
    if parsed.unparsed:
        print(f"  Not understood: {'; '.join(parsed.unparsed)}")
    mission.confirm()
    return mission


def cmd_serve(args: argparse.Namespace) -> None:
    """Run the console."""
    import uvicorn

    from samanvay.server.app import create_app

    if args.host not in ("127.0.0.1", "localhost"):
        print(f"Warning: {args.host} lets other machines on this network open the console.", file=sys.stderr)
    print(f"SAMANVAY console on http://{args.host}:{args.port}")
    uvicorn.run(create_app(args.family, args.seed, args.zone), host=args.host, port=args.port, log_level="warning")


def cmd_run(args: argparse.Namespace) -> None:
    """Run one mission without the console and save its signed log."""
    print(f"Scenario {args.family}, seed {args.seed}, {ZONES[args.zone].name}")
    mission = _launch(args.family, args.seed, args.zone, args.objective)
    started = time.perf_counter()
    while mission.belief.t < args.duration:
        for event in mission.step().events:
            if args.verbose:
                print(f"  {event.t:5.0f} s  {event.text} [{event.origin.value}]")
    outcomes = mission.end()
    found = sum(s.t_detected is not None for s in outcomes)
    aided = sum(s.t_aided is not None for s in outcomes)
    print(f"Simulated {mission.belief.t:.0f} s in {time.perf_counter() - started:.1f} s")
    print(f"Survivors: {aided} aided, {found} detected, {len(outcomes)} in the scenario")
    print(f"Agents out of action: {sum(a.status in ('lost', 'failed') for a in mission.belief.agents.values())}")
    print(f"Decisions: {len(mission.log.records)}, questions to the operator: {mission.escalations.count}")
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S")
    path = args.out or ROOT / "runs" / f"{mission.sim.scenario_id}-{stamp}.jsonl"
    digest = write_log(mission, path, load_or_create_key(args.key))
    print(f"Log: {path}")
    print(f"Digest: {digest}")


def cmd_replay(args: argparse.Namespace) -> None:
    """Run a logged mission again and compare every decision."""
    same, detail = replay(args.file)
    print(f"{'PASS' if same else 'FAIL'}  {detail}")
    if not same:
        raise SystemExit(1)


def cmd_verify_log(args: argparse.Namespace) -> None:
    """Check a run log: hash chain, digest and signature."""
    trusted = args.public_key
    if trusted and Path(trusted).is_file():
        trusted = Path(trusted).read_text(encoding="ascii")
    result = verify(args.file, trusted)
    for name, passed, detail in result.checks:
        print(f"{'PASS' if passed else 'FAIL'}  {name}: {detail}")
    if trusted is None and result.ok:
        print("The signer was not checked. Pass --public-key to do that.")
    if not result.ok:
        raise SystemExit(1)


def cmd_record(args: argparse.Namespace) -> None:
    """Run a mission and keep every message a console would have heard."""
    from samanvay.run.local import record

    plan = json.loads(args.plan.read_text(encoding="utf-8")) if args.plan else {}
    plan = {"family": args.family, "seed": args.seed, "zone": args.zone, "rival": args.rival, **plan}
    size = record(plan, args.out, args.duration)
    print(f"{args.out}: {size / 1e6:.2f} MB")


def cmd_article(args: argparse.Namespace) -> None:
    """Write the first state of every case study figure."""
    from samanvay.run.article import openings

    args.out.write_text(json.dumps(openings(), allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    print(f"{args.out}: {args.out.stat().st_size / 1e3:.0f} kB")


def cmd_evaluate(args: argparse.Namespace) -> None:
    """Run an experiment of docs/preregistration.md. Finished missions are never run again."""
    from samanvay.eval import experiments
    from samanvay.eval.registry import FreezeError

    if args.experiment == "summary":
        from samanvay.eval.summary import summarise, write_csv

        args.out.mkdir(parents=True, exist_ok=True)
        found = summarise(args.registry)
        (args.out / "evidence.json").write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8", newline="\n")
        write_csv(args.registry, args.out / "evidence.csv")
        for row in found["targets"]:
            mark = {True: "MET   ", False: "MISSED", None: "      "}[row["met"]]
            print(f"{mark}  {row['n']}. {row['measure']}: {row['result']} (target: {row['target']})")
        return

    if args.experiment == "recheck":
        from samanvay.eval.recheck import recheck

        args.out.mkdir(parents=True, exist_ok=True)
        again = recheck(args.registry, args.n or 40, args.workers)
        (args.out / "recheck.json").write_text(json.dumps(again, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(f"{again['same']} of {again['missions']} missions gave the registered results. {again['losses']}")
        return

    makers: dict[str, Callable[..., Iterator[experiments.Job]]] = {
        "main": experiments.main_jobs,
        "stress": experiments.stress_jobs,
        "random": experiments.random_jobs,
        "crawler": experiments.crawler_jobs,
    }
    maker = makers[args.experiment]
    jobs = list(maker() if args.n is None else maker(args.n))
    try:
        ran = experiments.run(jobs, args.registry, args.workers)
    except FreezeError as error:
        _fail(str(error))
    print(f"{ran} missions run, {len(jobs)} in this experiment. Results: {args.registry}")


def _check_imports() -> str:
    for package in ("numpy", "scipy", "fastapi", "pydantic", "cryptography", "shapely", "pyproj"):
        metadata.version(package)
    return f"Python {platform.python_version()} on {platform.system()}"


def _check_console() -> str:
    if not (ROOT / "dist" / "index.html").exists():
        raise RuntimeError("not built, run: npm run build")
    return "built"


def _check_loopback() -> str:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
    return "can listen on 127.0.0.1"


def _check_mission() -> str:
    """A short mission, signed, verified and replayed, with every network call refused."""

    def refuse(*_: object, **__: object) -> NoReturn:
        raise RuntimeError("the mission tried to open a network connection")

    with (
        mock.patch.object(socket.socket, "connect", refuse),
        mock.patch.object(socket.socket, "connect_ex", refuse),
        mock.patch.object(socket, "getaddrinfo", refuse),
        tempfile.TemporaryDirectory() as folder,
    ):
        mission = Mission("F1", 42, DEFAULT_ZONE)
        mission.submit(DEFAULT_OBJECTIVE)
        mission.confirm()
        while mission.belief.t < 120.0:
            mission.step()
        mission.end()
        path = Path(folder) / "check.jsonl"
        write_log(mission, path, generate_private_key())
        if not verify(path).ok:
            raise RuntimeError("the run log did not verify")
        same, detail = replay(path)
        if not same:
            raise RuntimeError(f"the replay differed: {detail}")
    return f"120 s run, verified and replayed with the network refused, {detail}"


def cmd_doctor(_: argparse.Namespace) -> None:
    """Check that this machine can run everything. Each line is a real check."""
    failed = False
    for name, check in (
        ("Packages", _check_imports),
        ("Console", _check_console),
        ("Loopback", _check_loopback),
        ("Offline mission", _check_mission),
    ):
        try:
            print(f"PASS  {name}: {check()}")
        except Exception as error:  # noqa: BLE001 - the point is to report any failure
            failed = True
            print(f"FAIL  {name}: {error}")
    if failed:
        raise SystemExit(1)


def cmd_scenario(args: argparse.Namespace) -> None:
    """Print the full scenario, survivors included. Not something a mission can see."""
    manifest, _ = generate_scenario(args.family, args.seed, zone=args.zone)
    print(manifest.model_dump_json(indent=2))


def cmd_keygen(args: argparse.Namespace) -> None:
    """Create a signing key. Refuses to replace one."""
    if args.out.exists():
        _fail(f"{args.out} exists. Logs signed with it need it, so it was left alone. Choose another --out.")
    save_private_key(generate_private_key(), args.out)
    print(f"Private key: {args.out} (keep it off GitHub)")
    print(f"Public key:  {public_hex(load_private_key(args.out))}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="samanvay", description="Mission orchestration for rescue robots")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)

    def scenario_options(command: argparse.ArgumentParser) -> None:
        command.add_argument("--family", default="F1", choices=tuple(FAMILIES))
        command.add_argument("--seed", type=int, default=42)
        command.add_argument("--zone", default=DEFAULT_ZONE, choices=list(ZONES), help="where the mission runs")

    serve = commands.add_parser("serve", help="run the console")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    scenario_options(serve)
    serve.set_defaults(func=cmd_serve)

    run = commands.add_parser("run", help="run one mission without the console")
    scenario_options(run)
    run.add_argument("--duration", type=float, default=MISSION_DURATION_S, help="simulated seconds")
    run.add_argument("--objective", default=DEFAULT_OBJECTIVE)
    run.add_argument("--out", type=Path, help="where to save the run log")
    run.add_argument("--key", type=Path, default=KEY_PATH, help="signing key, created if missing")
    run.add_argument("--verbose", action="store_true", help="print every event")
    run.set_defaults(func=cmd_run)

    again = commands.add_parser("replay", help="run a logged mission again and compare")
    again.add_argument("file", type=Path)
    again.set_defaults(func=cmd_replay)

    check = commands.add_parser("verify-log", help="check a run log")
    check.add_argument("file", type=Path)
    check.add_argument("--public-key", help="expected signer, as hex or a .pub file")
    check.set_defaults(func=cmd_verify_log)

    evaluate = commands.add_parser("evaluate", help="run a preregistered experiment")
    evaluate.add_argument("experiment", choices=("main", "stress", "random", "crawler", "summary", "recheck"))
    evaluate.add_argument("--n", type=int, help="seeds per family, or missions; for recheck, one mission in n")
    evaluate.add_argument("--workers", type=int, default=4)
    evaluate.add_argument("--registry", type=Path, default=ROOT / "results" / "registry.jsonl")
    evaluate.add_argument("--out", type=Path, default=ROOT / "public", help="folder for the summary")
    evaluate.set_defaults(func=cmd_evaluate)

    recorder = commands.add_parser("record", help="record a mission for the web version")
    scenario_options(recorder)
    recorder.add_argument("--rival", choices=("B0", "B1", "B2", "B3"))
    recorder.add_argument("--plan", type=Path, help="scenario file saved in the lab")
    recorder.add_argument("--duration", type=int, default=1800, help="seconds")
    recorder.add_argument("--out", type=Path, required=True, help="file ending in .jsonl.gz")
    recorder.set_defaults(func=cmd_record)

    article = commands.add_parser("article", help="compute the opening figures of the case study")
    article.add_argument("--out", type=Path, default=Path("public/article.json"))
    article.set_defaults(func=cmd_article)

    commands.add_parser("doctor", help="check this machine").set_defaults(func=cmd_doctor)

    scenario = commands.add_parser("scenario", help="print a scenario, ground truth included")
    scenario_options(scenario)
    scenario.set_defaults(func=cmd_scenario)

    keygen = commands.add_parser("keygen", help="create a signing key")
    keygen.add_argument("--out", type=Path, default=KEY_PATH)
    keygen.set_defaults(func=cmd_keygen)
    return parser


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    try:
        args.func(args)
    except RunLogError as error:
        _fail(str(error))


if __name__ == "__main__":
    main()
