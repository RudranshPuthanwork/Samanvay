import { useState } from "react";
import type { ClientMessage, Frame, MissionState, Scenario } from "../types";
import { compass, typeName } from "../lib/format";
import { PolicyControl } from "./PolicyControl";
import { PlateMap } from "./PlateMap";

const EXAMPLE =
  "Assess the whole area, then search sectors B and C, deliver medkits to anyone found, keep everyone in contact, avoid the smoke.";
const LAYERS = { belief: true, smoke: true, forecast: false, radio: false, routes: false };
const nothing = () => undefined;

interface BriefStageProps {
  scenario: Scenario;
  mission: MissionState;
  frame: Frame;
  send: (message: ClientMessage) => void;
}

const AREAS = [
  ["vile_parle_west", "Vile Parle West"],
  ["andheri", "Andheri"],
  ["bandra", "Bandra"],
  ["dharavi", "Dharavi"],
  ["colaba", "Colaba"],
  ["practice", "Practice grid"],
] as const;

export function BriefStage({ scenario, mission, frame, send }: BriefStageProps) {
  const [objective, setObjective] = useState(mission.objective || EXAMPLE);
  const [zone, setZone] = useState(scenario.zone);
  const [seed, setSeed] = useState(String(scenario.seed));
  const locked = mission.phase === "running" || mission.phase === "paused";
  const checked = mission.phase === "proposed" && mission.objective === objective.trim();
  const reset = () =>
    send({ type: "SIM_CONTROL", action: "reset", seed: Number(seed) || 0, family: scenario.family, zone });

  return (
    <main className="flex min-h-0 flex-1">
      <section className="flex w-[54%] flex-col gap-5 overflow-y-auto border-r border-rule p-6">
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
            Read by a fixed grammar, not a language model. It knows assess, search, deliver, sectors A to E, contact and
            smoke. Anything else is handed back to you.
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
            <p className="mt-2 text-sm text-attention">Not understood, and ignored: {mission.unparsed.join("; ")}</p>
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
          <PolicyControl detailed policy={mission.policy} onChange={(policy) => send({ type: "POLICY_SET", policy })} />
        </div>
      </section>

      <section className="flex min-w-0 flex-1 flex-col gap-4 overflow-y-auto p-6">
        <div>
          <h2 className="text-base font-medium">
            Urban earthquake in {scenario.zone_mapped ? scenario.zone_name : "the practice grid"}, seed {scenario.seed}
          </h2>
          <p className="mt-1 text-sm text-ink-2">
            A simulated disaster over <span className="figure">640 × 480 m</span>.{" "}
            {scenario.zone_mapped
              ? "The streets and buildings are real, from OpenStreetMap. The base, the damage and the survivors are not."
              : "The street grid is invented too, for practice."}{" "}
            The map below is what is known before the mission: streets from the old map, smoke from one fire, and
            shading where survivors are more likely. Wind {frame.wind.mps.toFixed(1)} m/s from the{" "}
            {compass(frame.wind.deg)}.
          </p>
          <form
            className="mt-3 flex items-center gap-2 text-sm"
            onSubmit={(e) => {
              e.preventDefault();
              reset();
            }}
          >
            <label htmlFor="zone" className="text-ink-2">
              Area
            </label>
            <select id="zone" value={zone} onChange={(e) => setZone(e.target.value)} className="field px-2 py-1">
              {AREAS.map(([id, name]) => (
                <option key={id} value={id}>
                  {name}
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
              value={seed}
              onChange={(e) => setSeed(e.target.value)}
              className="field figure w-24 px-2 py-1"
            />
            <button type="submit" className="button">
              {locked ? "Abandon and load" : "Load scenario"}
            </button>
          </form>
        </div>
        <div className="aspect-[4/3] w-full max-w-[560px] border border-rule">
          <PlateMap
            frame={frame}
            scenario={scenario}
            layers={LAYERS}
            selected={null}
            trails={{}}
            preview={[]}
            draft={[]}
            focus={null}
            picking={false}
            glideMs={0}
            onCell={nothing}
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
                <td>{typeName(row.type)}</td>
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
