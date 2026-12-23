import { useState } from "react";
import type {
  AgentTypeDeclaration,
  Cell,
  InjectableEvent,
  MissionPlan,
  MissionSetup,
  Pin,
  ScriptedInput,
} from "../types";
import { clock } from "../lib/format";

export type LabTool = "epicentre" | "fire" | "rubble" | "water" | "critical" | "serious" | "stable" | "clear";

const TOOLS: { id: LabTool; name: string }[] = [
  { id: "epicentre", name: "Epicentre" },
  { id: "fire", name: "Fire" },
  { id: "rubble", name: "Rubble" },
  { id: "water", name: "Water" },
  { id: "critical", name: "Critical survivor" },
  { id: "serious", name: "Serious survivor" },
  { id: "stable", name: "Stable survivor" },
  { id: "clear", name: "Take away" },
];

const TYPES = [
  { id: "scout_drone", name: "Scout drone" },
  { id: "cargo_drone", name: "Cargo drone" },
  { id: "ground_rover", name: "Ground rover" },
  { id: "relay_drone", name: "Relay drone" },
];
const STANDARD_FLEET = ["scout_drone", "scout_drone", "cargo_drone", "ground_rover", "relay_drone"];
const MAX_FLEET = 8;

/** The worked example of samanvay/core/registry.py. */
const CRAWLER: AgentTypeDeclaration = {
  id: "inspection_crawler",
  name: "Inspection crawler",
  moves: "ground",
  skills: ["verify"],
  crosses: ["road", "open", "rubble"],
  speed_mps: 0.8,
  endurance_min: 90,
  radio_range_m: 200,
  kits: 0,
  sensor: { footprint_radius: 1, p_detect: 0.97, p_false_alarm: 0.0005 },
};

const EVENTS: { id: InjectableEvent; name: string; needs: "cell" | "agent" | "wind" }[] = [
  { id: "AFTERSHOCK", name: "Aftershock", needs: "cell" },
  { id: "DETECTION", name: "Bystander report", needs: "cell" },
  { id: "WEATHER_CHANGE", name: "Wind change", needs: "wind" },
  { id: "COMMS_LOSS", name: "Comms loss", needs: "agent" },
  { id: "BATTERY_FAULT", name: "Battery fault", needs: "agent" },
  { id: "AGENT_FAILURE", name: "Agent failure", needs: "agent" },
];

const same = (a: Cell, b: Cell) => a[0] === b[0] && a[1] === b[1];
const without = (cells: Cell[] | undefined, cell: Cell) => (cells ?? []).filter((c) => !same(c, cell));

/** Drops what is empty, so an untouched plan stays the standard scenario. */
function tidy(plan: MissionPlan): MissionPlan {
  const kept = Object.entries(plan.setup).filter(
    ([, value]) => value !== undefined && !(Array.isArray(value) && value.length === 0),
  );
  return { ...plan, setup: Object.fromEntries(kept) };
}

/** What a click on the lab map does to the plan. */
export function place(plan: MissionPlan, tool: LabTool, cell: Cell): MissionPlan {
  const { setup } = plan;
  const cleared = {
    ...setup,
    rubble: without(setup.rubble, cell),
    water: without(setup.water, cell),
    survivors: (setup.survivors ?? []).filter((s) => !same(s.cell, cell)),
  };
  switch (tool) {
    case "epicentre":
      return tidy({ ...plan, setup: { ...setup, centre: cell } });
    case "fire":
      return tidy({ ...plan, setup: { ...setup, fire: cell } });
    case "rubble":
    case "water":
      return tidy({ ...plan, setup: { ...cleared, [tool]: [...cleared[tool], cell] } });
    case "clear":
      return tidy({ ...plan, setup: cleared });
    default:
      return tidy({ ...plan, setup: { ...cleared, survivors: [...cleared.survivors, { cell, urgency: tool }] } });
  }
}

export function pinsOf(plan: MissionPlan, centre: Cell, fire: Cell | null): Pin[] {
  const { setup } = plan;
  const source = setup.fire ?? fire;
  return [
    ...(setup.rubble ?? []).map((cell): Pin => ({ cell, kind: "rubble", label: "" })),
    ...(setup.water ?? []).map((cell): Pin => ({ cell, kind: "water", label: "" })),
    { cell: setup.centre ?? centre, kind: "epicentre", label: plan.family === "F2" ? "breach" : "epicentre" },
    ...(source ? [{ cell: source, kind: "fire", label: "fire" } satisfies Pin] : []),
    ...(setup.survivors ?? []).map((s): Pin => ({ cell: s.cell, kind: "survivor", label: s.urgency })),
  ];
}

interface LabPanelProps {
  plan: MissionPlan;
  onPlan: (plan: MissionPlan) => void;
  tool: LabTool;
  onTool: (tool: LabTool) => void;
  marked: Cell | null;
  agents: string[];
  onLoad: () => void;
}

/** Builds a scenario by hand. Everything goes through the same checks as a scenario file. */
export function LabPanel({ plan, onPlan, tool, onTool, marked, agents, onLoad }: LabPanelProps) {
  const { setup, inputs } = plan;
  const [typeText, setTypeText] = useState(JSON.stringify(CRAWLER, null, 2));
  const [problem, setProblem] = useState<string | null>(null);
  const [at, setAt] = useState("120");
  const [kind, setKind] = useState<InjectableEvent>("AFTERSHOCK");
  const [who, setWho] = useState(agents[0] ?? "scout-1");
  const fleet = setup.fleet ?? STANDARD_FLEET;
  const types = [...TYPES, ...(setup.declared ?? []).map(({ id, name }) => ({ id, name }))];
  const change = (part: { [K in keyof MissionSetup]: MissionSetup[K] | undefined }) =>
    onPlan(tidy({ ...plan, setup: { ...setup, ...part } as MissionSetup }));
  const event = EVENTS.find((e) => e.id === kind);

  const addType = () => {
    try {
      const declared = JSON.parse(typeText) as AgentTypeDeclaration;
      const others = (setup.declared ?? []).filter((d) => d.id !== declared.id);
      change({ declared: [...others, declared], fleet: [...fleet, declared.id].slice(0, MAX_FLEET) });
      setProblem(null);
    } catch (error) {
      setProblem(`This is not valid JSON: ${(error as Error).message}`);
    }
  };
  const addEvent = () => {
    const base: ScriptedInput = { t: Math.max(0, Math.min(1800, Number(at) || 0)), input: "inject", event_type: kind };
    if (event?.needs === "cell" && marked) onPlan({ ...plan, inputs: sorted([...inputs, { ...base, cell: marked }]) });
    if (event?.needs === "agent") onPlan({ ...plan, inputs: sorted([...inputs, { ...base, agent_id: who }]) });
    if (event?.needs === "wind") {
      const wind = { wind_deg: setup.wind_deg ?? 270, wind_mps: setup.wind_mps ?? 6.5 };
      onPlan({ ...plan, inputs: sorted([...inputs, { ...base, ...wind }]) });
    }
  };
  const save = () => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(plan, null, 2)], { type: "application/json" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `samanvay-${plan.family}-${plan.zone}-${plan.seed}.json`;
    link.click();
    URL.revokeObjectURL(url);
  };
  const open = async (file: File | undefined) => {
    if (!file) return;
    if (file.size > 200_000) return setProblem("This file is too large to be a scenario.");
    try {
      const read = JSON.parse(await file.text()) as MissionPlan;
      if (typeof read.family !== "string" || typeof read.setup !== "object") throw new Error("no scenario inside");
      onPlan({ ...plan, ...read, inputs: Array.isArray(read.inputs) ? read.inputs : [] });
      setProblem(null);
    } catch (error) {
      setProblem(`The file could not be read: ${(error as Error).message}`);
    }
  };

  return (
    <>
      <div>
        <h2 className="text-xl font-semibold">Scenario lab</h2>
        <p className="mt-1 text-sm text-ink-2">
          Pick what a click on the map puts down. Survivors, rubble and water placed here are the truth of the
          simulation. The planner is not told about them. Empty wind fields keep the standard wind.
        </p>
        <div role="group" aria-label="What a click puts down" className="mt-2 flex flex-wrap gap-1">
          {TOOLS.map(({ id, name }) => (
            <button
              key={id}
              type="button"
              aria-pressed={tool === id}
              className={`text-button ${tool === id ? "is-on" : ""}`}
              onClick={() => onTool(id)}
            >
              {name}
            </button>
          ))}
        </div>
        <p className="mt-4 flex flex-wrap items-center gap-2 text-sm">
          <label htmlFor="wind-deg" className="text-ink-2">
            Wind from
          </label>
          <input
            id="wind-deg"
            type="number"
            min={0}
            max={359}
            value={setup.wind_deg ?? ""}
            onChange={(e) => change({ wind_deg: e.target.value === "" ? undefined : Number(e.target.value) })}
            className="field figure w-20 px-2 py-1"
          />
          <span className="text-ink-3">degrees</span>
          <label htmlFor="wind-mps" className="ml-2 text-ink-2">
            Speed
          </label>
          <input
            id="wind-mps"
            type="number"
            min={0}
            max={12}
            step={0.5}
            value={setup.wind_mps ?? ""}
            onChange={(e) => change({ wind_mps: e.target.value === "" ? undefined : Number(e.target.value) })}
            className="field figure w-20 px-2 py-1"
          />
          <span className="text-ink-3">m/s</span>
        </p>
      </div>

      <div className="border-t border-rule pt-4">
        <h3 className="text-base font-semibold">
          Fleet <span className="figure text-ink-3">{fleet.length}</span>
        </h3>
        <ul className="mt-2 text-sm">
          {types.map(({ id, name }) => {
            const count = fleet.filter((t) => t === id).length;
            return (
              <li key={id} className="flex items-center gap-2 border-b border-rule py-1">
                <span className="flex-1 text-ink-2">{name}</span>
                <button
                  type="button"
                  className="button w-9 px-0"
                  aria-label={`One ${name} fewer`}
                  disabled={count === 0 || fleet.length === 1}
                  onClick={() => {
                    const at = fleet.lastIndexOf(id);
                    change({ fleet: fleet.filter((_, i) => i !== at) });
                  }}
                >
                  −
                </button>
                <span className="figure w-6 text-center text-base">{count}</span>
                <button
                  type="button"
                  className="button w-9 px-0"
                  aria-label={`One ${name} more`}
                  disabled={fleet.length >= MAX_FLEET}
                  onClick={() => change({ fleet: [...fleet, id] })}
                >
                  +
                </button>
              </li>
            );
          })}
        </ul>
        <details className="mt-3 text-sm">
          <summary className="cursor-pointer text-ink-2">Declare a new type of agent</summary>
          <p className="mt-1 text-xs text-ink-3">
            Plain data, checked before use. The planner asks what an agent can do, not what it is called, so a new type
            gets work without any change to the planner.
          </p>
          <textarea
            aria-label="Agent type as JSON"
            rows={9}
            spellCheck={false}
            value={typeText}
            onChange={(e) => setTypeText(e.target.value)}
            className="field code mt-2 w-full resize-y p-3 text-xs"
          />
          <button type="button" className="button mt-1" onClick={addType}>
            Add this type and one agent
          </button>
        </details>
      </div>

      <div className="border-t border-rule pt-4">
        <h3 className="text-base font-semibold">Planned events</h3>
        <ul className="mt-1 text-sm text-ink-2">
          {inputs.map((input, i) =>
            input.input === "inject" ? (
              <li key={`${input.t}-${i}`} className="flex items-center gap-3 border-b border-rule py-1">
                <span className="figure">{clock(input.t)}</span>
                <span className="flex-1">
                  {EVENTS.find((e) => e.id === input.event_type)?.name}{" "}
                  <span className="figure text-ink-3">
                    {input.cell?.join(", ") ?? input.agent_id ?? `${input.wind_deg ?? ""}°`}
                  </span>
                </span>
                <button
                  type="button"
                  className="text-button"
                  onClick={() => onPlan({ ...plan, inputs: inputs.filter((_, j) => j !== i) })}
                >
                  Remove
                </button>
              </li>
            ) : null,
          )}
        </ul>
        <p className="mt-2 flex flex-wrap items-center gap-2 text-sm">
          <label htmlFor="event-at" className="text-ink-2">
            At second
          </label>
          <input
            id="event-at"
            type="number"
            min={0}
            max={1800}
            value={at}
            onChange={(e) => setAt(e.target.value)}
            className="field figure w-20 px-2 py-1"
          />
          <select
            aria-label="Event"
            value={kind}
            onChange={(e) => setKind(e.target.value as InjectableEvent)}
            className="field px-2 py-1"
          >
            {EVENTS.map((e) => (
              <option key={e.id} value={e.id}>
                {e.name}
              </option>
            ))}
          </select>
          {event?.needs === "agent" && (
            <select
              aria-label="Agent"
              value={who}
              onChange={(e) => setWho(e.target.value)}
              className="field figure px-2 py-1"
            >
              {agents.map((id) => (
                <option key={id}>{id}</option>
              ))}
            </select>
          )}
          {event?.needs === "cell" && (
            <span className="text-xs text-ink-3">
              {marked ? `on the last cell clicked, ${marked.join(", ")}` : "click a cell on the map first"}
            </span>
          )}
          <button type="button" className="button" disabled={event?.needs === "cell" && !marked} onClick={addEvent}>
            Add
          </button>
        </p>
      </div>

      <div className="border-t border-rule pt-4">
        {problem && (
          <p role="alert" className="mb-2 text-sm text-safety">
            {problem}
          </p>
        )}
        <div className="flex flex-wrap items-center gap-2">
          <button type="button" className="button is-primary" onClick={onLoad}>
            Load this scenario
          </button>
          <button type="button" className="button" onClick={save}>
            Save as a file
          </button>
          <label className="button cursor-pointer">
            Open a file
            <input
              type="file"
              accept="application/json"
              className="sr-only"
              onChange={(e) => {
                void open(e.target.files?.[0]);
                e.target.value = "";
              }}
            />
          </label>
          <button type="button" className="text-button" onClick={() => onPlan({ ...plan, setup: {}, inputs: [] })}>
            Back to standard
          </button>
        </div>
      </div>
    </>
  );
}

const sorted = (inputs: ScriptedInput[]) => [...inputs].sort((a, b) => a.t - b.t);
