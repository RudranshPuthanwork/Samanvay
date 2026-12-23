"""The command line."""

from pathlib import Path
from unittest import mock

import pytest

from samanvay import cli


def test_run_verify_and_replay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(cli, "KEY_PATH", tmp_path / "k.pem")
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    cli.main(["run", "--duration", "40", "--seed", "3"])
    (log,) = tmp_path.rglob("*.jsonl")
    cli.main(["verify-log", str(log)])
    cli.main(["replay", str(log)])
    assert "Survivors:" in capsys.readouterr().out


def test_held_out_seeds_need_the_frozen_code(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    with (
        mock.patch("samanvay.eval.registry._git", return_value=""),
        pytest.raises(SystemExit) as stop,
    ):
        cli.main(["evaluate", "main", "--n", "1", "--registry", str(tmp_path / "r.jsonl")])
    assert stop.value.code == 1
    assert "eval-freeze" in capsys.readouterr().err


def test_an_unknown_family_is_refused_without_a_traceback() -> None:
    with pytest.raises(SystemExit) as stop:
        cli.main(["run", "--family", "F9"])
    assert stop.value.code not in (0, None)
