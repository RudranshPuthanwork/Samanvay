"""Write the results in README.md from public/evidence.json, so that no number there is typed.

python scripts/readme_results.py          rewrites the section
python scripts/readme_results.py --check  fails when the section is out of date
"""

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
START, END = "<!-- results: start -->", "<!-- results: end -->"


def signed(value: float) -> str:
    return f"{value:+.2f}"


def section(evidence: dict[str, Any]) -> str:
    judged = [t for t in evidence["targets"] if t["met"] is not None]
    met = sum(t["met"] for t in judged)
    lines = [
        f"{evidence['missions']:,} simulated missions, on code frozen at the tag `{evidence['tag']}`. The targets in "
        "[docs/preregistration.md](docs/preregistration.md) were written down first. "
        f"**{met} of {len(judged)} were met.**",
        "",
        "Difference in expected aid per mission, SAMANVAY minus the other planner, with its 95 % interval:",
        "",
    ]
    names = [row["name"] for row in evidence["families"][0]["against"]]
    lines += ["| Disaster | " + " | ".join(names) + " |", "|---" * (len(names) + 1) + "|"]
    for family in evidence["families"]:
        cells = [f"{signed(r['mean'])} [{signed(r['low'])}, {signed(r['high'])}]" for r in family["against"]]
        lines.append(f"| {family['name']} | " + " | ".join(cells) + " |")
    b2 = next(r for r in evidence["losses"] if r["planner"] == "B2")
    lines += [
        "",
        f"Agents lost per mission, minus the auction without forecasts: {signed(b2['mean'])} "
        f"[{signed(b2['low'])}, {signed(b2['high'])}]. This comparison was made after the runs and was not a target.",
    ]
    lines += ["", "Targets:", "", "| Measure | Target | Result | Met |", "|---|---|---|---|"]
    lines += [f"| {t['measure']} | {t['target']} | {t['result']} | {'yes' if t['met'] else '**no**'} |" for t in judged]
    return "\n".join(lines)


def main() -> int:
    evidence = json.loads((ROOT / "public" / "evidence.json").read_text(encoding="utf-8"))
    text = README.read_text(encoding="utf-8")
    before, rest = text.split(START)
    after = rest.split(END)[1]
    updated = f"{before}{START}\n{section(evidence)}\n{END}{after}"
    if "--check" in sys.argv:
        if updated != text:
            print("README.md is out of date: run python scripts/readme_results.py")
            return 1
        return 0
    README.write_text(updated, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
