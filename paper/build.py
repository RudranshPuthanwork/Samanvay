"""Build the technical report: python paper/build.py [output.pdf]. Needs `pip install typst==0.15.2`."""

import sys
from pathlib import Path

import typst

ROOT = Path(__file__).resolve().parents[1]
out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "public" / "samanvay-report.pdf"
typst.compile(ROOT / "paper" / "report.typ", output=out, root=ROOT)
print(f"{out}: {out.stat().st_size / 1e3:.0f} kB")
