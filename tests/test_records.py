"""Signed records, the run log, and explanations that say only what was measured."""

import json
from pathlib import Path

import pytest
from conftest import Recorded, launch

from samanvay.core.crypto import (
    DecisionLogger,
    generate_private_key,
    load_or_create_key,
    public_hex,
    sign_text,
    verify_chain,
    verify_text,
)
from samanvay.core.models import DecisionRecord, EventOrigin, EventType
from samanvay.run.runlog import RunLogError, read_log, replay, verify, write_log
from samanvay.w6.fidelity import check_fidelity


@pytest.fixture(scope="module")
def short() -> Recorded:
    """A short mission with operator actions in it."""
    recorded = launch(seed=11)
    recorded.run(60.0)
    recorded.mission.inject(EventType.WEATHER_CHANGE, EventOrigin.OPERATOR_INJECTED, wind_deg=270.0, wind_mps=6.0)
    recorded.mission.set_no_fly([(20, 10), (24, 10), (24, 14), (20, 14)])
    recorded.run(120.0)
    recorded.mission.command("scout-1", (10, 30))
    recorded.run(180.0)
    recorded.mission.end()
    return recorded


@pytest.fixture(scope="module")
def log_file(short: Recorded, tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("log") / "run.jsonl"
    write_log(short.mission, path, generate_private_key())
    return path


def test_every_explanation_states_only_recorded_numbers(long_run: Recorded, short: Recorded) -> None:
    records = long_run.mission.log.records + short.mission.log.records
    assert len(records) > 20
    for record in records:
        ok, why = check_fidelity(record)
        assert ok, f"{record.explanation}: {why}"


def test_a_made_up_number_is_caught(long_run: Recorded) -> None:
    record = long_run.mission.log.records[0]
    ok, _ = check_fidelity(record.model_copy(update={"explanation": record.explanation + " This saves 87 minutes."}))
    assert not ok


@pytest.mark.parametrize("field", ["explanation", "t", "facts"])
def test_changing_any_field_breaks_the_chain(long_run: Recorded, field: str) -> None:
    records = list(long_run.mission.log.records)
    assert verify_chain(records)[0]
    changed = {"explanation": "Something else", "t": 1.5, "facts": {"x": 1}}[field]
    records[3] = records[3].model_copy(update={field: changed})
    assert not verify_chain(records)[0]


def test_removing_or_reordering_a_record_breaks_the_chain(long_run: Recorded) -> None:
    records: list[DecisionRecord] = list(long_run.mission.log.records)
    assert not verify_chain(records[:2] + records[3:])[0]
    assert not verify_chain([records[1], records[0], *records[2:]])[0]
    assert verify_chain(DecisionLogger().records)[0]


def test_keys_are_kept_and_signatures_checked(tmp_path: Path) -> None:
    path = tmp_path / "keys" / "k.pem"
    key = load_or_create_key(path)
    assert public_hex(load_or_create_key(path)) == public_hex(key)
    signature = sign_text(key, "hello")
    assert verify_text(public_hex(key), "hello", signature)
    assert not verify_text(public_hex(key), "hallo", signature)
    assert not verify_text(public_hex(generate_private_key()), "hello", signature)


def test_a_saved_log_verifies_and_replays_to_the_same_decisions(log_file: Path) -> None:
    assert verify(log_file).ok
    ok, detail = replay(log_file)
    assert ok, detail


def test_a_log_signed_by_someone_else_is_not_trusted(log_file: Path) -> None:
    assert not verify(log_file, trusted_key=public_hex(generate_private_key())).ok


def test_editing_one_word_of_the_log_is_detected(log_file: Path, tmp_path: Path) -> None:
    lines = log_file.read_text(encoding="utf-8").splitlines()
    index = next(i for i, line in enumerate(lines) if '"explanation"' in line)
    lines[index] = lines[index].replace("Scout", "Cargo", 1).replace("Rover", "Scout", 1)
    if lines[index] == log_file.read_text(encoding="utf-8").splitlines()[index]:
        lines[index] = lines[index].replace("the", "teh", 1)
    forged = tmp_path / "forged.jsonl"
    forged.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert not verify(forged).ok


def test_cutting_the_end_off_the_log_is_detected(log_file: Path, tmp_path: Path) -> None:
    lines = log_file.read_text(encoding="utf-8").splitlines()
    cut = tmp_path / "cut.jsonl"
    cut.write_text("\n".join([*lines[:-3], lines[-1]]) + "\n", encoding="utf-8")
    assert not verify(cut).ok


@pytest.mark.parametrize("content", ["", "not json\n", json.dumps({"a": 1}) + "\n"])
def test_files_that_are_not_run_logs_are_refused_plainly(tmp_path: Path, content: str) -> None:
    path = tmp_path / "junk.jsonl"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(RunLogError):
        read_log(path)
