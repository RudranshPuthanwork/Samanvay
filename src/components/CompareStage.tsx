import { useState } from "react";
import type { Cell, DecisionRecord, Frame, MapLayers, Preview, Rival, Scenario, SimEvent } from "../types";
import type { RacePoint } from "../lib/useConsole";
import { TAG_COLOUR, clock, compass, unbroken } from "../lib/format";
import { hasWebGl } from "../map/city";
import { CityMap } from "./CityMap";
import { DivergenceChart } from "./DivergenceChart";

const LAYERS: MapLayers = { belief: true, smoke: true, forecast: false, radio: false, routes: true };
const NO_TRAILS = {};
const nothing = () => undefined;
const aboutRival = (planner: string) =>
  planner.startsWith("E-") ? "Asks a person by another rule." : "Never asks. Same routes, messages and shield.";

function Counters({ frame }: { frame: Frame }) {
  const { kpis } = frame;
  const rows: [string, string, boolean][] = [
    ["Survivors aided", String(kpis.survivors_aided), false],
    ["Aid achieved", kpis.aid_achieved.toFixed(2), false],
    ["Open rescues", String(kpis.p1_open), false],
    ["Agents out", String(kpis.agents_lost), kpis.agents_lost > 0],
    ["Done twice", String(kpis.duplicate_tasks), kpis.duplicate_tasks > 0],
    ["Questions", String(kpis.escalations), false],
  ];
  return (
    <dl className="grid h-[68px] shrink-0 grid-cols-6 divide-x divide-rule border-b border-rule bg-surface">
      {rows.map(([label, value, alarm]) => (
        <div key={label} className="flex min-w-0 flex-col justify-center overflow-hidden whitespace-nowrap px-3">
          <dt className="text-xs text-ink-2">{label}</dt>
          <dd className={`figure text-xl font-semibold ${alarm ? "text-safety" : ""}`}>{value}</dd>
        </div>
      ))}
    </dl>
  );
}

interface CompareStageProps {
  scenario: Scenario;
  frame: Frame;
  rival: Rival;
  race: RacePoint[];
  duration: number;
  decisions: DecisionRecord[];
  selected: string | null;
  preview: Preview | null;
  draft: Cell[];
  picking: boolean;
  events: SimEvent[];
  glideMs: number;
  onCell: (cell: Cell) => void;
  onAgent: (id: string | null) => void;
}

/** The same disaster under two planners, in step. */
export function CompareStage(props: CompareStageProps) {
  const { scenario, frame, rival, race, duration, decisions, selected, preview, draft, picking } = props;
  const [marked, setMarked] = useState<number | null>(null);
  const [solid, setSolid] = useState(hasWebGl);
  const cause =
    marked === null ? null : (decisions.filter((d) => d.t <= marked && d.kind !== "RELAY_MOVE").at(-1) ?? null);
  const sides = [
    { name: scenario.planner_name, frame, preview, about: "Asks a person when the plans trade aid for risk." },
    { name: rival.planner_name, frame: rival, preview: null, about: aboutRival(rival.planner) },
  ];
  return (
    <main className="flex min-h-0 flex-1 flex-col">
      <div className="flex min-h-0 flex-1 divide-x divide-rule-strong">
        {sides.map((side) => (
          <section key={side.name} aria-label={side.name} className="flex min-w-0 flex-1 flex-col">
            <div className="panel-head border-b border-rule bg-surface">
              <h2>{side.name}</h2>
              <span className="text-sm font-normal text-ink-3">{side.about}</span>
            </div>
            <Counters frame={side.frame} />
            <div className="relative min-h-0 flex-1">
              <CityMap
                flat={!solid}
                frame={side.frame}
                scenario={scenario}
                layers={LAYERS}
                selected={selected}
                trails={NO_TRAILS}
                preview={side.preview}
                draft={draft}
                focus={null}
                picking={picking}
                glideMs={props.glideMs}
                events={props.events}
                onCell={props.onCell}
                onHover={nothing}
                onAgent={props.onAgent}
              />
            </div>
          </section>
        ))}
      </div>
      <section aria-labelledby="race-title" className="shrink-0 border-t border-rule-strong bg-surface">
        <div className="panel-head">
          <h2 id="race-title">Aid achieved</h2>
          <span className="text-xs font-normal text-ink-3">
            <button
              type="button"
              className="text-button"
              aria-pressed={!solid}
              onClick={() => setSolid((on) => !on)}
              disabled={!solid && !hasWebGl()}
            >
              {solid ? "Flat maps" : "3D maps"}
            </button>{" "}
            Same seed, same events, wind {frame.wind.mps.toFixed(1)} m/s from the {compass(frame.wind.deg)}. One mission
            is an example, not evidence. Click the lines to see the decision behind a moment.
          </span>
        </div>
        <div className="px-4">
          <DivergenceChart
            race={race}
            duration={duration}
            names={{ ours: scenario.planner_name, theirs: rival.planner_name }}
            marked={marked}
            onPick={setMarked}
          />
        </div>
        <p aria-live="polite" className="h-12 overflow-hidden px-4 pb-2 text-sm text-ink-2">
          {cause && (
            <>
              <span className="figure text-ink-3">{clock(cause.t)}</span>{" "}
              <span className={TAG_COLOUR[cause.classification]}>{cause.classification.toLowerCase()}</span>{" "}
              {unbroken(cause.explanation)}
            </>
          )}
        </p>
      </section>
    </main>
  );
}
