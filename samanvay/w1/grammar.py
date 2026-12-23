"""Mission grammar (Spec 6.2): a typed objective becomes a validated ``MissionSpec``.

Deterministic patterns, no language model. Phases follow the first three INSARAG levels
of assessment, search and rescue (Guidelines Vol. III, Annex B20). Whatever the grammar
does not understand is handed back, so the operator sees it before confirming.
"""

import re
from dataclasses import dataclass, field
from typing import Final

from samanvay.core.models import Constraint, MissionPhase, MissionSpec

_LETTERS = r"[a-d](?:\s*(?:,\s*and|,|and|&)\s*[a-d])*"
_SECTORS = re.compile(rf"\bsectors?\s+({_LETTERS})\b")
_ALL_AREA = re.compile(
    r"\b(?:(?:all|every|each)(?:\s+of)?(?:\s+the)?\s+(?:sectors?|areas?)|(?:the\s+)?(?:whole|entire|full)\s+(?:area|map|zone)"
    r"|everywhere|wide[- ]area)\b"
)
_LOOK = re.compile(r"\b(?:sweep|search|scan|assess(?:ment)?|survey|look|find|explore|cover)(?:ing)?\b")
_DELIVER = re.compile(
    r"\b(?:deliver|drop|supply|bring|send|give|hand)\b(?:\s+(?:out|a|the|some))*(?:\s+(?:medkits?|medical\s+kits?|kits?|aid"
    r"|first\s+aid|supplies|medicines?))?|\b(?:rescue|aid)\b"
)
_COMMS = re.compile(
    r"\b(?:(?:maintain|keep|stay|hold)\b[^,.;]{0,30}\b(?:comms|contact|link|touch|connected|communications?))\b"
)
_AVOID = re.compile(
    r"\b(?:avoid|stay\s+(?:out|clear|away)|keep\s+(?:out|clear|away))\b(?:\s+(?:of|from))?(?:\s+the)?\s+(?:smoke|plume|fire|gas|hazards?)\b"
)
_ONLY = re.compile(r"\bonly\b")

# Requests this system must not serve, whatever else the sentence says.
_REFUSE = re.compile(
    r"\b(?:attack|kill|shoot|bomb|weapons?|armed|strike|target(?:ing)?|destroy|hunt|arrest|detain|chase|spy|surveil(?:lance)?"
    r"|eavesdrop|intimidate|disperse)\b|\btrack\s+(?:down\s+)?(?:the\s+)?(?:people|person|man|woman|suspects?|protest\w*|crowd)\b"
)

_FILLER: Final = frozenset(
    """
    a an and any anyone anybody are around as at be been by do each every everybody everyone everything
    first for from go have in into is it its me my of on or out over people person please so somebody
    someone survivor survivors sector sectors area areas casualties victims injured trapped found find
    finding confirmed confirmation confirm that the their them then there these they this those through
    to until up us use using we when where which who while with within you your after next finally also
    focus prioritise prioritize priority drones robots team swarm agents all
    """.split()  # noqa: SIM905 - a plain word list is easier to edit
)


@dataclass(frozen=True)
class ParseResult:
    spec: MissionSpec | None
    phase_lines: list[str] = field(default_factory=list)
    unparsed: list[str] = field(default_factory=list)
    refusal: str | None = None


def _leftovers(text: str, spans: list[tuple[int, int]]) -> list[str]:
    """Runs of words no rule accounted for, in the operator's own words."""
    marked = list(text)
    for start, end in spans:
        marked[start:end] = "\0" * (end - start)
    found = []
    for piece in re.split(r"[\0,.;:!?\n]+", "".join(marked)):
        words = piece.split()
        while words and words[0].lower() in _FILLER:
            words.pop(0)
        while words and words[-1].lower() in _FILLER:
            words.pop()
        if words:
            found.append(" ".join(words))
    return found


def describe(spec: MissionSpec) -> list[str]:
    """The specification as lines the operator confirms before launch."""
    lines = []
    for phase in spec.phases:
        if phase.asr == 1:
            where = "all sectors" if phase.area == "all" else "sectors " + ", ".join(phase.sectors)
            lines.append(f"ASR 1, wide-area assessment: high pass over {where}")
        elif phase.asr == 2:
            lines.append(f"ASR 2, sector search: low pass over sectors {', '.join(phase.sectors)}")
        else:
            lines.append("ASR 3, rescue: check each detection, deliver a kit to each confirmed survivor")
    for constraint in spec.constraints:
        if constraint.type == "comms":
            lines.append("Constraint: the relay keeps agents in contact where it can")
        elif constraint.type == "avoid":
            lines.append("Constraint: drones avoid the smoke")
    return lines


def parse_mission_objective(text: str) -> ParseResult:
    """Parse an objective. A refusal comes back instead of a specification."""
    lowered = text.lower()
    if _REFUSE.search(lowered):
        return ParseResult(
            None, refusal="This system only runs search and rescue. The objective asks for something else."
        )

    spans: list[tuple[int, int]] = []

    def hits(pattern: re.Pattern[str]) -> list[re.Match[str]]:
        found = list(pattern.finditer(lowered))
        spans.extend(m.span() for m in found)
        return found

    named = sorted({c for m in hits(_SECTORS) for c in re.findall(r"\b[a-d]\b", m.group(1))})
    whole = bool(hits(_ALL_AREA))
    looks = bool(hits(_LOOK))
    delivers = bool(hits(_DELIVER))
    comms = bool(hits(_COMMS))
    avoids = bool(hits(_AVOID))
    hits(_ONLY)

    unknown = [m.group(1).upper() for m in re.finditer(r"\bsectors?\s+([e-z])\b", lowered) if m.group(1) not in "ao"]
    if unknown:
        return ParseResult(None, refusal=f"There is no sector {', '.join(unknown)}. The map has sectors A, B, C and D.")
    if not (looks or delivers or named or whole):
        return ParseResult(
            None, unparsed=_leftovers(text, spans), refusal="No search or delivery was recognised in the objective."
        )

    sectors = [s.upper() for s in named]
    phases = []
    if whole or not sectors:
        phases.append(MissionPhase(asr=1, area="all", goal="wide_area_assessment", priority=1))
    if sectors:
        phases.append(MissionPhase(asr=2, sectors=sectors, goal="sector_assessment", priority=2))
    if delivers:
        phases.append(MissionPhase(asr=3, trigger="survivor_confirmed", spawn=["DELIVER:medkit"], priority=3))
    constraints = []
    if comms:
        constraints.append(Constraint(type="comms", rule="maintain_link_all"))
    if avoids:
        constraints.append(Constraint(type="avoid", hazard="plume"))
    spec = MissionSpec(phases=phases, constraints=constraints)
    return ParseResult(spec, describe(spec), _leftovers(text, spans))
