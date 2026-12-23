"""Explanations (Spec 6.7.1). One sentence pattern per kind of decision, no language model.

A template may use only the ``facts`` stored on the record, so the text cannot say
anything the record does not. ``w6.fidelity`` checks that this holds.
"""

from collections.abc import Callable
from typing import Any

Facts = dict[str, Any]


def agent_name(agent_id: str) -> str:
    """``scout-1`` becomes ``Scout-1``."""
    return agent_id[:1].upper() + agent_id[1:]


PLAN_NAMES = {
    "P-current": "the current plan",
    "P-repair": "the local repair",
    "P-resolve": "the full re-plan",
    "P-clear": "the smoke-clear routes",
    "P-direct": "the direct routes",
    "P-shed": "rescues only",
}


def plan_name(plan_id: str) -> str:
    return PLAN_NAMES.get(plan_id, plan_id)


def _sentence(text: str) -> str:
    return text[:1].upper() + text[1:]


def _pct(value: float) -> str:
    percent = 100.0 * value
    return f"{percent:.0f} %" if percent == round(percent) or percent >= 10 else f"{percent:.1f} %"


def _outcome(f: Facts, p: str) -> str:
    return (
        f"expected aid {f[p + '_aid']:.2f}, agent-loss risk {_pct(f[p + '_loss'])}, "
        f"rescue-failure risk {_pct(f[p + '_p1'])}"
    )


def _assign(f: Facts) -> str:
    text = f"{f['agent']} takes {f['task']}, done in about {f['eta_s']:.0f} s."
    if "runner_up" in f:
        return f"{text} {f['runner_up']} was next best, worth {f['margin']:.3f} less expected aid."
    return f"{text} No other agent can do it now."


def _reassign(f: Facts) -> str:
    return f"{f['agent']} takes {f['task']} over from {f['previous']}, done in about {f['eta_s']:.0f} s."


def _reroute(f: Facts) -> str:
    return f"{f['agent']} takes a new route to {f['task']}: {f['cause']}."


def _switch(f: Facts) -> str:
    return (
        f"Switched to {f['plan']}: better on {f['better_on']} and no worse on the rest. "
        f"Expected aid {f['d_aid']:+.2f} (95 % interval {f['d_aid_low']:+.2f} to {f['d_aid_high']:+.2f}), "
        f"agent-loss risk {_pct(f['loss_before'])} to {_pct(f['loss_after'])}, "
        f"rescue-failure risk {_pct(f['p1_before'])} to {_pct(f['p1_after'])}."
    )


def _switch_policy(f: Facts) -> str:
    return (
        f"Commander policy chose {f['plan']}: {_outcome(f, 'chosen')}. "
        f"Against {f['other']}: {_outcome(f, 'other')}. "
        f"The policy trades {f['rate']:g} expected aid for each point of loss risk."
    )


def _switch_operator(f: Facts) -> str:
    return (
        f"The operator chose {f['plan']} after {f['response_s']:.0f} s: {_outcome(f, 'chosen')}. "
        f"The default was {f['default']}."
    )


def _switch_timeout(f: Facts) -> str:
    return f"No answer in {f['response_s']:.0f} s, so the default runs, {f['plan']}: {_outcome(f, 'chosen')}."


def _escalate(f: Facts) -> str:
    return (
        f"The plans trade differently. {_sentence(f['plan_a'])}: {_outcome(f, 'a')}. "
        f"{_sentence(f['plan_b'])}: {_outcome(f, 'b')}. "
        "This is a judgement about acceptable risk, so it is yours."
    )


def _escalate_risk(f: Facts) -> str:
    return (
        f"Every plan leaves at least a {_pct(f['best_p1'])} chance of failing a committed rescue, "
        f"above the floor of {_pct(f['floor'])}. The plans trade off what to give up, so the choice is yours."
    )


def _shield(f: Facts) -> str:
    reasons: dict[str, Callable[[], str]] = {
        "I1": lambda: (
            f"smoke of {f['hazard']:.2f} within {f['lead_s']:.0f} s"
            if f["lead_s"]
            else f"smoke of {f['hazard']:.2f} where it is now"
        ),
        "I2": lambda: f"battery would fall to {_pct(f['battery'])}, below the {_pct(f['reserve'])} needed to get home",
        "I3": lambda: "the route leaves the permitted area",
        "I4": lambda: f"too close to {f['other']} at the same altitude",
        "I5": lambda: f"it is not equipped for {f['task']}",
        "I6": lambda: "the ground ahead is not passable",
    }
    actions = {
        "hold": "Held",
        "return": "Sent home",
        "retreat": "Pulled back",
        "reject": "Refused",
        "refuse": "Refused the order to",
    }
    return f"{actions[f['action']]} {f['agent']}: {reasons[f['invariant']]()}."


def _lease(f: Facts) -> str:
    return (
        f"{f['agent']} has been silent for {f['silent_s']:.0f} s and its lease on {f['task']} has run out. "
        "The task is open again."
    )


def _relay(f: Facts) -> str:
    return (
        f"{f['agent']} moves to cell {f['cell']}. From there the swarm is expected to be in contact "
        f"{_pct(f['coverage'])} of the next {f['window_s']:.0f} s."
    )


def _shed(f: Facts) -> str:
    return f"Gave up {f['task']}: {f['cause']}."


def _policy_set(f: Facts) -> str:
    if "rate" not in f:
        return "The commander will be asked about every trade between aid and risk."
    return f"The commander set a policy: {f['rate']:g} expected aid for each point of agent-loss risk."


def _order(f: Facts) -> str:
    return f"The operator ordered {f['agent']} to {f['task']}, about {f['eta_s']:.0f} s away."


TEMPLATES: dict[str, Callable[[Facts], str]] = {
    "assign": _assign,
    "reassign": _reassign,
    "reroute": _reroute,
    "switch": _switch,
    "switch_policy": _switch_policy,
    "switch_operator": _switch_operator,
    "switch_timeout": _switch_timeout,
    "escalate": _escalate,
    "escalate_risk": _escalate_risk,
    "shield": _shield,
    "lease": _lease,
    "relay": _relay,
    "shed": _shed,
    "policy_set": _policy_set,
    "order": _order,
}


def explain(facts: Facts) -> str:
    """Render the sentence named by ``facts["template"]``."""
    return TEMPLATES[facts["template"]](facts)
