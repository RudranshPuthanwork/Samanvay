import { useState } from "react";
import type { Cell, ClientMessage, Family, Frame, MissionPlan, MissionState, Scenario } from "../types";
import { compass } from "../lib/format";
import { OBJECTIVE } from "../lib/walkthrough";
import { LabPanel, type LabTool, pinsOf, place } from "./LabPanel";
import { PolicyControl } from "./PolicyControl";
import { PlateMap } from "./PlateMap";

const LAYERS = { belief: true, smoke: true, forecast: false, radio: false, routes: false };
const nothing = () => undefined;

const FAMILIES: { id: Family; name: string; known: string }[] = [
  {
    id: "F1",
    name: "Urban earthquake",
    known: "streets from the old map, smoke from one fire, and shading where survivors are more likely",
  },
  {
    id: "F2",
    name: "Flood",
    known: "the outline of the water on the first satellite picture, and shading where survivors are more likely",
  },
  {
    id: "F3",
    name: "Industrial fire",
    known:
      "streets from the old map, heavy smoke that turns with the wind, and shading where survivors are more likely",
  },
  {
    id: "F4",
    name: "Earthquake at night, weak radio",
    known: "streets from the old map and smoke from one fire. Cameras see less in the dark, and links drop more often",
  },
];

const RIVALS = [
  { id: "B0", name: "Nearest agent, fixed" },
  { id: "B1", name: "Nearest agent, re-planned" },
  { id: "B2", name: "Auction, no Foresight" },
  { id: "B3", name: "Routing optimiser" },
] as const;

const AREAS = [
  ["vile_parle_west", "Vile Parle West"],
  ["andheri", "Andheri"],
  ["bandra", "Bandra"],
  ["dharavi", "Dharavi"],
  ["colaba", "Colaba"],
  ["practice", "Practice grid"],
] as const;

interface BriefStageProps {
  scenario: Scenario;
  mission: MissionState;
  frame: Frame;
  plan: MissionPlan;
  optimiser: boolean; // The routing optimiser needs a library that only runs on a computer
  onPlan: (plan: MissionPlan) => void;
  onLoad: (plan: MissionPlan) => void;
  onWalkthrough: () => void;
  send: (message: ClientMessage) => void;
}

export function BriefStage(props: BriefStageProps) {
  const { scenario, mission, frame, plan, optimiser, onPlan, onLoad, onWalkthrough, send } = props;
  const [objective, setObjective] = useState(mission.objective || OBJECTIVE);
  const [lab, setLab] = useState(false);
  const [tool, setTool] = useState<LabTool>("epicentre");
  const [marked, setMarked] = useState<Cell | null>(null);
  const locked = mission.phase === "running" || mission.phase === "paused";
  const checked = mission.phase === "proposed" && mission.objective === objective.trim();
  const family = FAMILIES.find((f) => f.id === scenario.family);
  const custom = Object.keys(scenario.setup).length > 0;

  return (
    <main className="flex min-h-0 flex-1">
      <section className="flex w-[54%] flex-col gap-5 overflow-y-auto border-r border-rule p-6">
        {lab ? (
          <LabPanel
            plan={plan}
            onPlan={onPlan}
            tool={tool}
            onTool={setTool}
            marked={marked}
            agents={scenario.roster.map((r) => r.agent_id)}
            onLoad={() => onLoad(plan)}
          />
        ) : (
          <>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                send({ type: "MISSION_SUBMIT", objective: objective.trim() });
              }}
            >
              <label htmlFor="objective" className="text-base font-medium">
                Mission objective
              </label>
              <textarea
                id="objective"
                rows={3}
                maxLength={2000}
                disabled={locked || mission.phase === "ended"}
                value={objective}
                onChange={(e) => setObjective(e.target.value)}
                className="field mt-2 w-full resize-none p-3 text-sm"
              />
              <p className="mt-1 text-xs text-ink-3">
                Read by a fixed grammar, not a language model. It knows assess, search, deliver, sectors A to E, contact
                and smoke. Anything else is handed back to you.
              </p>
              <button
                type="submit"
                className="button mt-3"
                disabled={locked || mission.phase === "ended" || objective.trim() === ""}
              >
                Check the objective
              </button>
            </form>

            <div aria-live="polite" className="border-t border-rule pt-4">
              <h2 className="text-base font-medium">What the system understood</h2>
              {mission.refusal && <p className="mt-2 text-sm text-safety">{mission.refusal}</p>}
              {mission.phase_lines.length > 0 ? (
                <ol className="mt-2 list-decimal space-y-1 pl-5 text-sm text-ink-2 marker:text-ink-3">
                  {mission.phase_lines.map((line) => (
                    <li key={line}>{line}</li>
                  ))}
                </ol>
              ) : (
                !mission.refusal && <p className="mt-2 text-sm text-ink-3">Nothing checked yet</p>
              )}
              {mission.unparsed.length > 0 && (
                <p className="mt-2 text-sm text-attention">
                  Not understood, and ignored: {mission.unparsed.join("; ")}
                </p>
              )}
              {!locked && mission.phase !== "ended" && (
                <button
                  type="button"
                  disabled={!checked}
                  onClick={() => send({ type: "MISSION_CONFIRM" })}
                  className="button is-primary mt-4"
                >
                  Confirm and start
                </button>
              )}
              {locked && <p className="mt-3 text-sm text-ink-2">The mission is under way.</p>}
            </div>

            <div className="border-t border-rule pt-4">
              <h2 className="mb-2 text-base font-medium">Commander policy</h2>
              <PolicyControl
                detailed
                policy={mission.policy}
                onChange={(policy) => send({ type: "POLICY_SET", policy })}
              />
            </div>
          </>
        )}
      </section>

      <section className="flex min-w-0 flex-1 flex-col gap-4 overflow-y-auto p-6">
        <div>
          <h2 className="text-base font-medium">
            {scenario.family_name} in {scenario.zone_mapped ? scenario.zone_name : "the practice grid"}, seed{" "}
            {scenario.seed}
            {custom && ", changed in the lab"}
          </h2>
          <p className="mt-1 text-sm text-ink-2">
            A simulated disaster over <span className="figure">640 × 480 m</span>.{" "}
            {scenario.zone_mapped
              ? "The streets and buildings are real, from OpenStreetMap. The base, the damage and the survivors are not."
              : "The street grid is invented too, for practice."}{" "}
            The map below is what is known before the mission: {family?.known}. Wind {frame.wind.mps.toFixed(1)} m/s
            from the {compass(frame.wind.deg)}.
          </p>
          <form
            className="mt-3 grid max-w-[600px] grid-cols-[auto_1fr_auto_1fr] items-center gap-x-3 gap-y-2 text-sm"
            onSubmit={(e) => {
              e.preventDefault();
              onLoad(plan);
            }}
          >
            <label htmlFor="family" className="text-ink-2">
              Disaster
            </label>
            <select
              id="family"
              value={plan.family}
              onChange={(e) => onPlan({ ...plan, family: e.target.value as Family })}
              className="field min-w-0 px-2 py-1"
            >
              {FAMILIES.map(({ id, name }) => (
                <option key={id} value={id}>
                  {name}
                </option>
              ))}
            </select>
            <label htmlFor="zone" className="text-ink-2">
              Area
            </label>
            <select
              id="zone"
              value={plan.zone}
              onChange={(e) => onPlan({ ...plan, zone: e.target.value })}
              className="field min-w-0 px-2 py-1"
            >
              {AREAS.map(([id, name]) => (
                <option key={id} value={id}>
                  {name}
                </option>
              ))}
            </select>
            <label htmlFor="rival" className="text-ink-2">
              Compare with
            </label>
            <select
              id="rival"
              value={plan.rival ?? ""}
              onChange={(e) => onPlan({ ...plan, rival: e.target.value || null })}
              className="field min-w-0 px-2 py-1"
            >
              <option value="">Nobody</option>
              {RIVALS.map(({ id, name }) => (
                <option key={id} value={id} disabled={id === "B3" && !optimiser}>
                  {name}
                  {id === "B3" && !optimiser ? " (only on a computer)" : ""}
                </option>
              ))}
            </select>
            <label htmlFor="seed" className="text-ink-2">
              Seed
            </label>
            <input
              id="seed"
              inputMode="numeric"
              pattern="[0-9]{1,6}"
              required
              value={plan.seed}
              onChange={(e) => onPlan({ ...plan, seed: Number(e.target.value.replace(/\D/g, "").slice(0, 6)) })}
              className="field figure min-w-0 px-2 py-1"
            />
            <div className="col-span-4 flex items-center gap-2">
              <button type="submit" className="button">
                {locked ? "Abandon and load" : "Load scenario"}
              </button>
              <button type="button" className="button" aria-pressed={lab} onClick={() => setLab((on) => !on)}>
                {lab ? "Close the lab" : "Scenario lab"}
              </button>
              <button type="button" className="button" onClick={onWalkthrough}>
                Walk through a mission
              </button>
            </div>
          </form>
        </div>
        <div className="aspect-[4/3] w-full max-w-[560px] border border-rule">
          <PlateMap
            frame={frame}
            scenario={scenario}
            layers={LAYERS}
            selected={null}
            trails={{}}
            preview={null}
            draft={[]}
            focus={null}
            picking={lab}
            pins={lab ? pinsOf(plan, scenario.centre, scenario.fire) : []}
            glideMs={0}
            onCell={(cell) => {
              setMarked(cell);
              onPlan(place(plan, tool, cell));
            }}
            onHover={nothing}
            onAgent={nothing}
          />
        </div>
        <table className="table w-full text-xs">
          <thead>
            <tr>
              <th>Agent</th>
              <th>Type</th>
              <th className="text-right">Speed</th>
              <th className="text-right">Endurance</th>
              <th className="text-right">Radio</th>
              <th className="text-right">Kits</th>
              <th>Search view</th>
            </tr>
          </thead>
          <tbody>
            {scenario.roster.map((row) => (
              <tr key={row.agent_id}>
                <td className="figure">{row.agent_id}</td>
                <td>{row.name}</td>
                <td className="figure text-right">{row.speed_mps} m/s</td>
                <td className="figure text-right">{row.endurance_min.toFixed(0)} min</td>
                <td className="figure text-right">{row.radio_range_m} m</td>
                <td className="figure text-right">{row.payload_capacity}</td>
                <td>{row.sensor}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </main>
  );
}
