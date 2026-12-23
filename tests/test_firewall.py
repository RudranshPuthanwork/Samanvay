"""The planner, the server and the console never see ground truth (Spec 5.4)."""

import ast
import json
import subprocess
import sys
from pathlib import Path

import pytest

from samanvay.run.mission import Mission
from samanvay.run.view import snapshot

ROOT = Path(__file__).resolve().parents[1]
SOURCES = sorted((ROOT / "samanvay").rglob("*.py"))
MAY_SEE_TRUTH = ("sim", "eval")


def _area(path: Path) -> str:
    return path.relative_to(ROOT / "samanvay").parts[0]


@pytest.mark.parametrize("path", [p for p in SOURCES if _area(p) not in MAY_SEE_TRUTH], ids=lambda p: p.stem)
def test_no_module_outside_the_simulator_touches_truth(path: Path) -> None:
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom):
            assert node.module != "samanvay.core.truth", f"{path} imports ground truth"
            names = {alias.name for alias in node.names}
            assert not (node.module == "samanvay.core" and "truth" in names), f"{path} imports ground truth"
        elif isinstance(node, ast.Import):
            assert all(alias.name != "samanvay.core.truth" for alias in node.names)
        elif isinstance(node, ast.Attribute):
            assert node.attr != "_truth", f"{path}:{node.lineno} reaches into the simulator"


def test_import_contracts_hold() -> None:
    program = "from importlinter.cli import lint_imports_command; lint_imports_command()"
    result = subprocess.run(
        [sys.executable, "-c", program], cwd=ROOT, capture_output=True, text=True, timeout=120, check=False
    )
    assert result.returncode == 0, result.stdout
    assert "5 kept, 0 broken" in result.stdout


def test_a_console_is_never_sent_the_survivors() -> None:
    mission = Mission("F1", 42)
    sent = json.dumps(snapshot(mission, False, 1.0).model_dump(mode="json"))
    assert "survivors" not in sent.replace("survivors_aided", "")
    assert mission.outcomes == []


def test_the_brain_starts_with_the_old_map() -> None:
    belief = Mission("F1", 42).belief
    assert not any("rubble" in row for row in belief.observed_terrain)
    assert belief.detections == {}
