"""Fidelity check (Spec 6.7.2): every number in an explanation is in its record.

The text is stripped of names that contain digits, such as ``Scout-1``. Each number left
must equal a recorded fact, as written or as a percentage, to the precision shown.
"""

import re
from typing import Any

from samanvay.core.models import DecisionRecord

_NUMBER = re.compile(r"(?<![\w.])[-+]?\d+(?:\.\d+)?( %)?")
_CONFIDENCE = "95 % interval"  # A fixed part of the wording, not a recorded value


def _numeric(facts: dict[str, Any]) -> list[float]:
    return [float(v) for v in facts.values() if isinstance(v, (int, float)) and not isinstance(v, bool)]


def unsupported_numbers(text: str, facts: dict[str, Any]) -> list[str]:
    """Numbers in the text that no fact accounts for."""
    text = text.replace(_CONFIDENCE, "")
    names = [str(v) for v in facts.values() if isinstance(v, str)]
    for name in sorted(names, key=len, reverse=True):
        text = text.replace(name, " ")
    values = _numeric(facts)
    missing = []
    for match in _NUMBER.finditer(text):
        shown = match.group().replace(" %", "")
        places = len(shown.partition(".")[2])
        scale = 100.0 if match.group(1) else 1.0
        tolerance = 0.5 * 10.0**-places + 1e-6
        if not any(abs(value * scale - float(shown)) <= tolerance for value in values):
            missing.append(match.group())
    return missing


def check_fidelity(record: DecisionRecord) -> tuple[bool, str]:
    """Whether the explanation of a record says only what the record holds."""
    if not record.explanation.strip():
        return False, "The explanation is empty"
    missing = unsupported_numbers(record.explanation, record.facts)
    if missing:
        return False, f"Not in the record: {', '.join(missing)}"
    return True, "Every number is in the record"
