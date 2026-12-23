import { Suspense, lazy, useState } from "react";
import type {
  Cell,
  ClientMessage,
  Detection,
  Frame,
  MapAction,
  MapLayers,
  MapProps,
  Preview,
  Scenario,
} from "../types";
import { agentName, compass, percent } from "../lib/format";
import { PlateMap } from "./PlateMap";
import type { Camera } from "./MumbaiMap";

// The 3D libraries are large, so they load after the rest of the console.
const MumbaiMap = lazy(() => import("./MumbaiMap").then((module) => ({ default: module.MumbaiMap })));

const LAYER_NAMES: { key: keyof MapLayers; name: string; title: string }[] = [
  {
    key: "belief",
    name: "Belief",
    title: "Where an undetected survivor is more likely, shaded relative to the highest cell",
  },
  { key: "smoke", name: "Smoke", title: "Smoke as last measured. The solid line is where drones are kept out." },
  { key: "forecast", name: "Forecast", title: "Where that line is expected to be in one minute if the wind holds" },
  { key: "radio", name: "Radio", title: "Links in the radio mesh" },
  { key: "routes", name: "Routes", title: "Planned routes. Selecting an agent shows only its own." },
];

const ARROWS: Record<string, Cell> = {
  ArrowLeft: [-1, 0],
  ArrowRight: [1, 0],
  ArrowUp: [0, -1],
  ArrowDown: [0, 1],
};

function hasWebGl(): boolean {
  return document.createElement("canvas").getContext("webgl2") !== null;
}

interface MapPanelProps {
  frame: Frame;
  scenario: Scenario;
  selected: string | null;
  trails: Record<string, Cell[]>;
  preview: Preview | null;
  focus: Cell | null;
  glideMs: number;
  action: MapAction | null;
  onAction: (action: MapAction | null) => void;
  onSelect: (id: string | null) => void;
  send: (message: ClientMessage) => void;
}

export function MapPanel(props: MapPanelProps) {
  const { frame, scenario, selected, trails, preview, focus, glideMs, action, onAction, onSelect, send } = props;
  const [failure, setFailure] = useState<string | null>(() =>
    hasWebGl() ? null : "This browser has no WebGL 2, so the flat map is shown.",
  );
  const [flat, setFlat] = useState(failure !== null);
  const [camera, setCamera] = useState<Camera>("oblique");
  const [follow, setFollow] = useState(false);
  const [layers, setLayers] = useState<MapLayers>({
    belief: true,
    smoke: true,
    forecast: true,
    radio: true,
    routes: true,
  });
  const [hover, setHover] = useState<Cell | null>(null);
  const [spot, setSpot] = useState<string | null>(null);
  const [cursor, setCursor] = useState<Cell | null>(null);
  const [cols, rows] = scenario.grid_size;
  const onKey = (e: React.KeyboardEvent) => {
    const step = ARROWS[e.key];
    if (e.target !== e.currentTarget || (!step && e.key !== "Enter")) return;
    e.preventDefault();
    const [x, y] = cursor ?? focus ?? [cols / 2, rows / 2];
    const stride = e.shiftKey ? 5 : 1;
    if (step) {
      const next: Cell = [
        Math.max(0, Math.min(cols - 1, x + stride * step[0])),
        Math.max(0, Math.min(rows - 1, y + stride * step[1])),
      ];
      setCursor(next);
      setHover(next);
    } else if (cursor) cellClicked(cursor);
  };
  const detection = frame.detections.find((d) => d.id === spot) ?? null;

  const cellClicked = (cell: Cell) => {
    if (action?.kind === "inject") {
      send({ type: "INJECT_EVENT", event_type: action.event, cell });
      onAction(null);
    } else if (action?.kind === "order") {
      send({ type: "OPERATOR_COMMAND", agent_id: action.agent, target_cell: cell });
      onAction(null);
    } else if (action?.kind === "no_fly") {
      onAction({ kind: "no_fly", corners: [...action.corners, cell] });
    } else {
      const near = frame.detections.find(
        (d) => d.status !== "false_alarm" && Math.hypot(d.cell[0] - cell[0], d.cell[1] - cell[1]) <= 1.5,
      );
      setSpot(near?.id ?? null);
      if (!near) onSelect(null);
    }
  };
  const shared: MapProps = {
    frame,
    scenario,
    layers,
    selected,
    trails,
    preview,
    draft: action?.kind === "no_fly" ? action.corners : [],
    focus: cursor ?? focus,
    picking: action !== null,
    glideMs,
    onCell: cellClicked,
    onHover: setHover,
    onAgent: (id) => {
      setSpot(null);
      onSelect(id);
    },
  };

  return (
    <section aria-label="Map" className="flex h-full min-w-0 flex-col">
      <div className="flex h-8 shrink-0 items-center gap-1 border-b border-rule bg-surface px-2 text-xs">
        {(["oblique", "plan", "city"] as const).map((view) => (
          <button
            key={view}
            type="button"
            disabled={failure !== null}
            aria-pressed={!flat && camera === view}
            className={`text-button ${!flat && camera === view ? "is-on" : ""}`}
            onClick={() => {
              setFlat(false);
              setCamera(view);
              setFollow(false);
            }}
          >
            {{ oblique: "3D", plan: "From above", city: "City" }[view]}
          </button>
        ))}
        <button
          type="button"
          aria-pressed={flat}
          className={`text-button ${flat ? "is-on" : ""}`}
          onClick={() => setFlat(true)}
        >
          Flat plate
        </button>
        {!flat && camera !== "city" && (
          <button
            type="button"
            aria-pressed={follow}
            disabled={selected === null}
            className={`text-button ${follow ? "is-on" : ""}`}
            onClick={() => setFollow((f) => !f)}
          >
            Follow agent
          </button>
        )}
        <span className="ml-auto text-ink-2">
          Wind <span className="figure">{frame.wind.mps.toFixed(1)} m/s</span> from {compass(frame.wind.deg)}{" "}
          <span className="figure">{frame.wind.deg.toFixed(0)}°</span>
        </span>
      </div>
      <div
        className="map relative min-h-0 flex-1"
        role="application"
        aria-label="Map. Arrow keys move a cell marker, Shift moves it five cells, Enter acts on the cell."
        tabIndex={0}
        onKeyDown={onKey}
        onBlur={(e) => e.target === e.currentTarget && setCursor(null)}
      >
        {flat ? (
          <PlateMap {...shared} />
        ) : (
          <Suspense fallback={<p className="p-3 text-xs text-ink-3">Loading the 3D map</p>}>
            <MumbaiMap
              key={scenario.zone}
              {...shared}
              camera={camera}
              follow={follow}
              onFailure={(reason) => {
                setFailure(`${reason}. The flat map is shown instead.`);
                setFlat(true);
              }}
            />
          </Suspense>
        )}
        {failure && <p className="absolute left-2 top-2 bg-surface px-2 py-1 text-xs text-attention">{failure}</p>}
        {hover && camera !== "city" && (
          <p
            aria-live={cursor ? "polite" : "off"}
            className="figure pointer-events-none absolute bottom-7 left-2 bg-surface px-2 py-1 text-xs text-ink-2"
          >
            {hover.join(", ")} {frame.terrain[hover[1]]?.[hover[0]]}, smoke{" "}
            {(frame.plume[hover[1]]?.[hover[0]] ?? 0).toFixed(2)}, belief{" "}
            {(frame.belief_heatmap[hover[1]]?.[hover[0]] ?? 0).toFixed(3)}
          </p>
        )}
        {detection && <DetectionPanel detection={detection} frame={frame} send={send} onClose={() => setSpot(null)} />}
        <p className="pointer-events-none absolute bottom-1 left-2 bg-surface px-2 text-xs text-ink-2">
          © OpenStreetMap contributors (ODbL).{" "}
          {scenario.zone_mapped
            ? "The disaster inside the frame is simulated."
            : "Streets inside the frame are invented."}
        </p>
      </div>
      <div
        role="group"
        aria-label="Map layers"
        className="flex h-8 shrink-0 items-center gap-1 border-t border-rule bg-surface px-2 text-xs"
      >
        {LAYER_NAMES.map(({ key, name, title }) => (
          <button
            key={key}
            type="button"
            title={title}
            aria-pressed={layers[key]}
            className={`text-button ${layers[key] ? "is-on" : ""}`}
            onClick={() => setLayers((l) => ({ ...l, [key]: !l[key] }))}
          >
            {name}
          </button>
        ))}
      </div>
    </section>
  );
}

const DETECTION_STATUS: Record<string, string> = {
  unverified: "Not checked yet",
  confirmed: "Survivor confirmed",
  aided: "Survivor aided",
};

interface DetectionPanelProps {
  detection: Detection;
  frame: Frame;
  send: (message: ClientMessage) => void;
  onClose: () => void;
}

function DetectionPanel({ detection, frame, send, onClose }: DetectionPanelProps) {
  const task = detection.task_id ? frame.tasks[detection.task_id] : undefined;
  return (
    <div className="absolute right-2 top-2 w-64 border border-rule-strong bg-surface p-3 text-xs">
      <div className="flex justify-between">
        <h3 className="text-sm font-medium">{DETECTION_STATUS[detection.status] ?? detection.status}</h3>
        <button type="button" className="text-button" onClick={onClose}>
          Close
        </button>
      </div>
      <p className="mt-1 text-ink-2">
        Cell <span className="figure">{detection.cell.join(", ")}</span>, probability{" "}
        <span className="figure">{percent(detection.posterior)}</span>
        {detection.urgency && `, ${detection.urgency}`}.
        {task && ` Task ${task.id} is with ${task.assigned_to ? agentName(task.assigned_to) : "nobody"}.`}
      </p>
      {task && (
        <div className="mt-2 flex flex-wrap items-center gap-1 border-t border-rule pt-2">
          <span className="text-ink-3">Give it to</span>
          {Object.keys(frame.agents).map((id) => (
            <button
              key={id}
              type="button"
              className="text-button figure"
              disabled={task.assigned_to === id}
              onClick={() => send({ type: "TASK_OVERRIDE", task_id: task.id, agent_id: id })}
            >
              {id}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
