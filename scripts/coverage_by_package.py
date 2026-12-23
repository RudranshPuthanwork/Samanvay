"""Print line coverage for each package, and fail when a planner package is under its target."""

import json
import sys
from collections import defaultdict
from pathlib import Path

TARGET = 85.0
HELD_TO_IT = ("core", "w2", "w4", "w5", "w6")

lines: dict[str, list[int]] = defaultdict(lambda: [0, 0])
for name, found in json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["files"].items():
    parts = Path(name).parts
    package = parts[1] if len(parts) > 2 else "command line"
    lines[package][0] += found["summary"]["covered_lines"]
    lines[package][1] += found["summary"]["num_statements"]

print("| Package | Lines covered | Target |\n|---|---|---|")
low = []
for package, (covered, total) in sorted(lines.items()):
    share = 100 * covered / total if total else 100.0
    held = package in HELD_TO_IT
    print(f"| {package} | {share:.1f} % | {f'{TARGET:.0f} %' if held else ''} |")
    if held and share < TARGET:
        low.append(package)
if low:
    sys.exit(f"Under the target: {', '.join(low)}")
