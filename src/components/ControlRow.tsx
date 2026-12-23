import { useState } from "react";
import type { ClientMessage, Frame, MapAction, PolicyConfig } from "../types";
import { agentName, compass } from "../lib/format";
import { PolicyControl } from "./PolicyControl";

const AGENT_FAULTS = [
  { event: "COMMS_LOSS", name: "Comms loss" },
  { event: "BATTERY_FAULT", name: "Battery fault" },
  { event: "AGENT_FAILURE", name: "Agent failure" },
] as const;
const WIND_TURN = 45;
const WIND_GUST = 6.5;

interface ControlRowProps {
  frame: Frame;
  policy: PolicyConfig;
  selected: string | null;
  action: MapAction | null;
  onAction: (action: MapAction | null) => void;
  notice: string | null;
  onDismiss: () => void;
  send: (message: ClientMessage) => void;
}

/** Everything the operator can do to the mission: events, orders, closed zones and policy. */
export function ControlRow(props: ControlRowProps) {
  const { frame, policy, selected, action, onAction, notice, onDismiss, send } = props;
  const [picked, setPicked] = useState("scout-2");
  const target = selected ?? picked;
  const newWind = (Math.round(frame.wind.deg) + WIND_TURN) % 360;

  return (
    <footer className="shrink-0 border-t border-rule bg-surface text-sm">
      <div className="flex min-h-[56px] flex-wrap items-center gap-1.5 px-4 py-2">
        <span className="mr-1 text-ink-3">Inject</span>
        <button
          type="button"
          className="button is-small"
          onClick={() => onAction({ kind: "inject", event: "AFTERSHOCK" })}
        >
          Aftershock
        </button>
        <button
          type="button"
          className="button is-small"
          onClick={() => onAction({ kind: "inject", event: "DETECTION" })}
        >
          Detection
        </button>
        <button
          type="button"
          className="button is-small"
          title={`Wind from the ${compass(newWind)} at ${WIND_GUST} m/s`}
          onClick={() =>
            send({ type: "INJECT_EVENT", event_type: "WEATHER_CHANGE", wind_deg: newWind, wind_mps: WIND_GUST })
          }
        >
          Wind change
        </button>
        <span className="mx-2 h-5 w-px bg-rule" />
        <label htmlFor="target" className="text-ink-3">
          Agent
        </label>
        <select
          id="target"
          className="field figure px-2 py-1 text-xs"
          value={target}
          disabled={selected !== null}
          title={selected ? "The selected agent" : undefined}
          onChange={(e) => setPicked(e.target.value)}
        >
          {Object.keys(frame.agents).map((id) => (
            <option key={id}>{id}</option>
          ))}
        </select>
        {AGENT_FAULTS.map(({ event, name }) => (
          <button
            key={event}
            type="button"
            className="button is-small"
            onClick={() => send({ type: "INJECT_EVENT", event_type: event, agent_id: target })}
          >
            {name}
          </button>
        ))}
        <button type="button" className="button is-small" onClick={() => onAction({ kind: "order", agent: target })}>
          Send to a cell
        </button>
        <span className="mx-2 h-5 w-px bg-rule" />
        <button type="button" className="button is-small" onClick={() => onAction({ kind: "no_fly", corners: [] })}>
          Close a zone
        </button>
        <span className="ml-auto">
          <PolicyControl policy={policy} onChange={(p) => send({ type: "POLICY_SET", policy: p })} />
        </span>
      </div>
      <div aria-live="polite">
        {action && (
          <p className="flex min-h-[44px] items-center gap-3 border-t border-rule px-4 text-base text-attention">
            {action.kind === "inject" &&
              (action.event === "AFTERSHOCK"
                ? "Click the cell the aftershock hits."
                : "Click the cell where a bystander reports someone.")}
            {action.kind === "order" &&
              `Click the cell ${agentName(action.agent)} should go to. The shield may refuse.`}
            {action.kind === "no_fly" && `Click the corners of the zone. ${action.corners.length} placed.`}
            {action.kind === "no_fly" && (
              <button
                type="button"
                className="button is-small"
                disabled={action.corners.length < 3}
                onClick={() => {
                  send({ type: "SET_NO_FLY_POLYGON", polygon: action.corners });
                  onAction(null);
                }}
              >
                Close it
              </button>
            )}
            <button type="button" className="text-button" onClick={() => onAction(null)}>
              Cancel (Esc)
            </button>
          </p>
        )}
        {notice && (
          <p
            role="alert"
            className="flex min-h-[44px] items-center gap-3 border-t border-rule px-4 text-base text-safety"
          >
            {notice}
            <button type="button" className="text-button" onClick={onDismiss}>
              Dismiss
            </button>
          </p>
        )}
      </div>
    </footer>
  );
}
