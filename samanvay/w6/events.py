"""Event text for the console and the debrief."""

from typing import Any

from samanvay.core.models import EventType
from samanvay.w6.templates import agent_name


def _cell(data: dict[str, Any]) -> str:
    return f"cell {data['cell'][0]}, {data['cell'][1]}"


def event_text(event_type: EventType, data: dict[str, Any]) -> str:
    """One line per event, from its data only."""
    agent = agent_name(str(data.get("agent_id", "")))
    match event_type:
        case EventType.DETECTION:
            who = agent or "The operator"
            return f"{who} reports a possible survivor at {_cell(data)}, {100 * data['posterior']:.0f} % likely"
        case EventType.SURVIVOR_CONFIRMED:
            return f"{agent} confirms a survivor at {_cell(data)}, {data['urgency']}"
        case EventType.FALSE_ALARM_CLOSED:
            return f"{agent} finds nobody at {_cell(data)}"
        case EventType.SURVIVOR_AIDED:
            return f"{agent} delivers a kit at {_cell(data)}"
        case EventType.AFTERSHOCK:
            return f"Aftershock felt near {_cell(data)}"
        case EventType.FLOOD_RISE:
            return "The river gauge reports that the water rose"
        case EventType.WEATHER_CHANGE:
            return f"Wind now {data['wind_mps']:.1f} m/s from {data['wind_deg']:.0f} degrees"
        case EventType.COMMS_LOSS:
            return f"Lost contact with {agent}"
        case EventType.COMMS_RESTORED:
            return f"{agent} is back in contact after {data['silent_s']:.0f} s"
        case EventType.BATTERY_FAULT:
            return f"{agent} lost {100 * data['drop']:.0f} % of its battery, {100 * data['battery']:.0f} % left"
        case EventType.AGENT_FAILURE:
            return f"{agent} reports a propulsion failure"
        case EventType.AGENT_LOST:
            return f"{agent} is presumed lost after {data['silent_s']:.0f} s of silence"
        case EventType.LEASE_EXPIRED:
            return f"The lease of {agent} ran out"
        case EventType.BLOCKAGE:
            return f"{agent} found the way blocked at {_cell(data)}"
        case EventType.TASK_DONE:
            return f"{agent} finished {data['task']}"
        case EventType.DUPLICATE_WORK:
            return f"{agent} repeated {data['task']}, already done"
        case EventType.MISSION_STARTED:
            return "Mission started"
        case EventType.MISSION_ENDED:
            return "Mission ended"
