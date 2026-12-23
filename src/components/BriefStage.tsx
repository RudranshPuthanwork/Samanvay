import { useEffect, useState } from "react";
import type { Cell, ClientMessage, Family, Frame, MissionPlan, MissionState, Scenario } from "../types";
import { agentInk, agentName, compass } from "../lib/format";
import { OBJECTIVE } from "../lib/walkthrough";
import { LabPanel, type LabTool, pinsOf, place } from "./LabPanel";
import { PolicyControl } from "./PolicyControl";
import { CityMap } from "./CityMap";
import { PlateMap } from "./PlateMap";
import { Headline } from "./Headline";

const FAMILIES: { id: Family; name: string; short: string; known: string }[] = [
  {
    id: "F1",
    name: "Earthquake",
    short: "Blocked roads and one fire",
    known: "Known so far: the old street map, smoke from one fire, and where survivors are more likely, in amber.",
  },
  {
    id: "F2",
    name: "Flood",
    short: "Water that keeps rising",
    known: "Known so far: the first satellite outline of the water, and where survivors are more likely, in amber.",
  },
  {
    id: "F3",
    name: "Industrial fire",
    short: "Heavy smoke that turns with the wind",
    known: "Known so far: the old street map, heavy smoke, and where survivors are more likely, in amber.",
  },
  {
    id: "F4",
    name: "Earthquake at night",
    short: "Dark, and radio links that drop",
    known: "Known so far: the old street map and smoke from one fire. Cameras see less, and links drop more often.",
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
  onReturn: () => void;
  send: (message: ClientMessage) => void;
}

/** The first screen: what this is, the disaster to run, and one button that starts it. */
export function BriefStage(props: BriefStageProps) {
  const { scenario, mission, frame, plan, optimiser, onPlan, onLoad, onWalkthrough, onReturn, send } = props;
  const [objective, setObjective] = useState(mission.objective || OBJECTIVE);
  const [submitted, setSubmitted] = useState(mission.objective);
  const [starting, setStarting] = useState(false);
  const [details, setDetails] = useState(false);
  const [lab, setLab] = useState(false);
  const [tool, setTool] = useState<LabTool>("epicentre");
  const [marked, setMarked] = useState<Cell | null>(null);
  // An order can also come from the walkthrough. The box then shows it.
  if (mission.objective !== submitted) {
    setSubmitted(mission.objective);
    if (mission.objective) setObjective(mission.objective);
  }
  const locked = mission.phase === "running" || mission.phase === "paused";
  const ended = mission.phase === "ended";
  const checked = mission.phase === "proposed" && mission.objective === objective.trim();
  const unclear = mission.unparsed.length > 0 || mission.refusal !== null;
  const family = FAMILIES.find((f) => f.id === scenario.family);
  const stale = plan.family !== scenario.family || plan.zone !== scenario.zone || plan.seed !== scenario.seed;

  // Pressing start is the go-ahead for an order that was understood in full. Anything unclear comes back first.
  useEffect(() => {
    if (!starting) return;
    if (checked && !unclear) send({ type: "MISSION_CONFIRM" });
    if (checked || mission.refusal !== null) setStarting(false);
  }, [starting, checked, unclear, mission.refusal, send]);

  const change = (part: Partial<MissionPlan>) => {
    const next = { ...plan, ...part };
    onPlan(next);
    if (!locked) onLoad(next);
  };
  const submit = () => send({ type: "MISSION_SUBMIT", objective: objective.trim() });
  const begin = () => {
    if (ended) return onLoad(plan);
    if (checked) return send({ type: "MISSION_CONFIRM" });
    setStarting(true);
    submit();
  };
  const opened = details || mission.phase === "proposed" || unclear;

  return (
    <main className="flex min-h-0 flex-1">
      <section className="flex w-[34%] min-w-[430px] max-w-[580px] shrink-0 flex-col overflow-y-auto border-r border-rule bg-surface">
        {lab ? (
          <div className="flex flex-col gap-5 p-7">
            <button type="button" className="button self-start" onClick={() => setLab(false)}>
              Close the lab
            </button>
            <LabPanel
              plan={plan}
              onPlan={onPlan}
              tool={tool}
              onTool={setTool}
              marked={marked}
              agents={scenario.roster.map((r) => r.agent_id)}
              onLoad={() => {
                onLoad(plan);
                setLab(false); // The start button is on the first screen
              }}
            />
          </div>
        ) : (
          <div className="flex flex-col p-7">
            <Headline />

            <div role="radiogroup" aria-label="Disaster" className="mt-6 border border-rule">
              {FAMILIES.map(({ id, name, short }) => (
                <label
                  key={id}
                  className={`flex cursor-pointer items-baseline justify-between gap-3 border-b border-l-4 border-b-rule px-4 py-2.5 last:border-b-0 focus-within:bg-surface-raised ${
                    plan.family === id
                      ? "border-l-accent bg-surface-raised"
                      : "border-l-transparent hover:bg-surface-raised"
                  }`}
                >
                  <input
                    type="radio"
                    name="family"
                    className="sr-only"
                    checked={plan.family === id}
                    onChange={() => change({ family: id })}
                  />
                  <span className="whitespace-nowrap text-base font-semibold">{name}</span>
                  <span className="text-right text-sm text-ink-2">{short}</span>
                </label>
              ))}
            </div>

            <form
              className="mt-3 grid grid-cols-[1fr_120px] gap-3 text-sm"
              onSubmit={(e) => {
                e.preventDefault();
                onLoad(plan);
              }}
            >
              <label className="text-ink-2">
                Area
                <select
                  value={plan.zone}
                  onChange={(e) => change({ zone: e.target.value })}
                  className="field mt-1 block w-full px-3 py-2 text-base"
                >
                  {AREAS.map(([id, name]) => (
                    <option key={id} value={id}>
                      {name}
                    </option>
                  ))}
                </select>
              </label>
              <label className="text-ink-2" title="The same seed always gives the same disaster">
                Seed
                <input
                  inputMode="numeric"
                  pattern="[0-9]{1,6}"
                  required
                  value={plan.seed}
                  onChange={(e) => onPlan({ ...plan, seed: Number(e.target.value.replace(/\D/g, "").slice(0, 6)) })}
                  onBlur={() => stale && !locked && onLoad(plan)}
                  className="field figure mt-1 block w-full px-3 py-2 text-base"
                />
              </label>
              <button
                type="submit"
                className={locked && stale ? "button col-span-2" : "sr-only"}
                tabIndex={locked && stale ? 0 : -1}
              >
                {locked ? "Abandon the mission and load this" : "Load"}
              </button>
            </form>

            <div className="mt-5 flex items-center gap-3">
              {locked ? (
                <button type="button" className="button is-primary flex-1" onClick={onReturn}>
                  Back to the mission
                </button>
              ) : (
                <button
                  type="button"
                  className="button is-primary flex-1"
                  disabled={starting || objective.trim() === ""}
                  onClick={begin}
                >
                  {ended ? "Set up again" : checked && unclear ? "Start without that part" : "Start this mission"}
                </button>
              )}
              <button type="button" className="button px-5 py-2.5 text-base" onClick={onWalkthrough}>
                Take the tour
              </button>
            </div>

            <details
              className="mt-6 border-t border-rule pt-4"
              open={opened}
              onToggle={(e) => setDetails(e.currentTarget.open)}
            >
              <summary className="cursor-pointer text-base font-semibold">Orders, policy and rivals</summary>
              <form
                className="mt-4"
                onSubmit={(e) => {
                  e.preventDefault();
                  submit();
                }}
              >
                <label htmlFor="objective" className="text-sm font-medium">
                  Mission objective
                </label>
                <textarea
                  id="objective"
                  rows={4}
                  maxLength={2000}
                  disabled={locked || ended}
                  value={objective}
                  onChange={(e) => setObjective(e.target.value)}
                  className="field mt-1 w-full resize-none p-3 text-sm"
                />
                <p className="mt-1 text-xs text-ink-3">
                  Read by a fixed grammar, not a language model. It knows assess, search, deliver, sectors A to E,
                  contact and smoke. Anything else is handed back to you.
                </p>
                <button type="submit" className="button mt-2" disabled={locked || ended || objective.trim() === ""}>
                  Check the objective
                </button>
              </form>
              <div aria-live="polite" className="text-sm">
                {mission.refusal && <p className="mt-3 text-safety">{mission.refusal}</p>}
                {mission.phase_lines.length > 0 && (
                  <>
                    <h2 className="mt-4 font-medium">What the system understood</h2>
                    <ol className="mt-1 list-decimal space-y-1 pl-5 text-ink-2 marker:text-ink-3">
                      {mission.phase_lines.map((line) => (
                        <li key={line}>{line}</li>
                      ))}
                    </ol>
                  </>
                )}
                {mission.unparsed.length > 0 && (
                  <p className="mt-2 text-attention">Not understood, and ignored: {mission.unparsed.join("; ")}</p>
                )}
              </div>
              <h2 className="mb-1 mt-5 text-sm font-medium">Commander policy</h2>
              <PolicyControl
                detailed
                policy={mission.policy}
                onChange={(policy) => send({ type: "POLICY_SET", policy })}
              />
              <label className="mt-5 block text-sm font-medium">
                Compare with
                <select
                  value={plan.rival ?? ""}
                  onChange={(e) => change({ rival: e.target.value || null })}
                  className="field mt-1 block w-full px-3 py-2 text-sm font-normal"
                >
                  <option value="">Nobody</option>
                  {RIVALS.map(({ id, name }) => (
                    <option key={id} value={id} disabled={id === "B3" && !optimiser}>
                      {name}
                      {id === "B3" && !optimiser ? " (only on a computer)" : ""}
                    </option>
                  ))}
                </select>
              </label>
            </details>
            <div className="mt-4 flex items-center justify-between gap-3 border-t border-rule pt-4 text-sm text-ink-2">
              <span>Place the damage, survivors and fleet yourself.</span>
              <button type="button" className="button" onClick={() => setLab(true)}>
                Scenario lab
              </button>
            </div>
          </div>
        )}
      </section>

      <section aria-label="The area" className="relative min-w-0 flex-1 overflow-hidden">
        {lab ? (
          <PlateMap
            {...QUIET}
            frame={frame}
            scenario={scenario}
            picking
            pins={pinsOf(plan, scenario.centre, scenario.fire)}
            onCell={(cell) => {
              setMarked(cell);
              onPlan(place(plan, tool, cell));
            }}
          />
        ) : (
          <>
            <CityMap {...QUIET} frame={frame} scenario={scenario} tour />
            <div className="on-map bottom-5 left-5 right-5 max-w-[860px] flex-col !items-stretch px-5 py-4">
              <p className="text-base font-semibold">
                {scenario.zone_mapped ? `${scenario.zone_name}, Mumbai` : "Practice grid"}
                <span className="font-normal text-ink-2">
                  {" "}
                  640 by 480 m, wind {frame.wind.mps.toFixed(1)} m/s from the {compass(frame.wind.deg)}
                  {Object.keys(scenario.setup).length > 0 && ", changed in the lab"}
                </span>
              </p>
              <p className="mt-1 text-sm text-ink-2">
                {scenario.zone_mapped
                  ? "Real streets and buildings, © OpenStreetMap contributors (ODbL). A simulated disaster. "
                  : "An invented street grid. A simulated disaster. "}
                {family?.known}
              </p>
              <ul className="mt-3 grid grid-cols-5 [@media(max-height:760px)]:hidden gap-3 border-t border-rule pt-3 text-xs text-ink-2">
                {scenario.roster.slice(0, 5).map((row) => (
                  <li key={row.agent_id} title={`Search view: ${row.sensor}`}>
                    <span className="block text-sm font-semibold" style={{ color: agentInk(row.agent_id) }}>
                      {agentName(row.agent_id)}
                    </span>
                    <span className="figure block">
                      {row.speed_mps} m/s, {row.endurance_min.toFixed(0)} min
                    </span>
                    <span className="figure block">
                      {row.payload_capacity > 0
                        ? `${row.payload_capacity} ${row.payload_capacity === 1 ? "kit" : "kits"}`
                        : `radio ${row.radio_range_m} m`}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          </>
        )}
      </section>
    </main>
  );
}

const nothing = () => undefined;
const QUIET = {
  layers: { belief: true, smoke: true, forecast: false, radio: false, routes: false },
  selected: null,
  trails: {},
  preview: null,
  draft: [],
  focus: null,
  picking: false,
  glideMs: 0,
  onCell: nothing,
  onHover: nothing,
  onAgent: nothing,
};
