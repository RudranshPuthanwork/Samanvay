"""The command line."""

from pathlib import Path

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


def test_there_is_no_evaluation_to_run_yet(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stop:
        cli.main(["evaluate"])
    assert stop.value.code == 1
    assert "No valid evaluation yet" in capsys.readouterr().err


def test_an_unbuilt_family_is_refused_without_a_traceback() -> None:
    with pytest.raises(SystemExit) as stop:
        cli.main(["run", "--family", "F2"])
    assert stop.value.code not in (0, None)
