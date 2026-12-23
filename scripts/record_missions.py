"""Record the missions that the website plays on phones: python scripts/record_missions.py"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from samanvay.run.local import record

FOLDER = Path(__file__).resolve().parents[1] / "public" / "recordings"
PLANS = {
    "earthquake": ({"family": "F1", "zone": "vile_parle_west", "seed": 5, "rival": "B1"}, 900),
    "flood": ({"family": "F2", "zone": "colaba", "seed": 14}, 900),
    "fire": ({"family": "F3", "zone": "dharavi", "seed": 5}, 900),
    "night": ({"family": "F4", "zone": "bandra", "seed": 17, "rival": "B2"}, 720),
}

index = json.loads((FOLDER / "index.json").read_text(encoding="utf-8"))
for entry in index:
    plan, seconds = PLANS[entry["id"]]
    entry["bytes"] = record(plan, FOLDER / f"{entry['id']}.jsonl.gz", seconds)
    print(f"{entry['id']}: {entry['bytes'] / 1e6:.2f} MB")
(FOLDER / "index.json").write_text(json.dumps(index, indent=1) + "\n", encoding="utf-8", newline="\n")
