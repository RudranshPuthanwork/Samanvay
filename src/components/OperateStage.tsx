import { useMemo } from "react";
import type { Cell, ClientMessage, Frame, MapAction, MissionState, Preview, Scenario } from "../types";
import type { ConsoleState } from "../lib/useConsole";
import { AgentTable } from "./AgentTable";
import { CommsQueue } from "./CommsQueue";
import { ForesightChart } from "./ForesightChart";
import { MapPanel } from "./MapPanel";
import { MissionLog } from "./MissionLog";
import { Panel } from "../lib/ErrorBoundary";

const TRAIL_S = 20;

function trailsAt(history: Frame[], t: number): Record<string, Cell[]> {
  const recent = history.filter((f) => f.t <= t && f.t >= t - TRAIL_S);
  const trails: Record<string, Cell[]> = {};
  for (const frame of recent) {
    for (const agent of Object.values(frame.agents)) (trails[agent.id] ??= []).push(agent.pos);
  }
  return trails;
}

interface OperateStageProps {
  state: ConsoleState;
  scenario: Scenario;
  mission: MissionState;
  frame: Frame;
  past: boolean;
  selected: string | null;
  onSelect: (id: string | null) => void;
  record: number | null;
  onRecord: (id: number) => void;
  focus: Cell | null;
  onFocus: (cell: Cell | null) => void;
  preview: Preview | null;
  action: MapAction | null;
  onAction: (action: MapAction | null) => void;
  send: (message: ClientMessage) => void;
}

/** The map, and beside it who is doing what, why, and what is on the radio. */
export function OperateStage(props: OperateStageProps) {
  const { state, scenario, mission, frame, past, selected, onSelect, record, onRecord, focus, onFocus, send } = props;
  const { t } = frame;
  const trails = useMemo(() => trailsAt(state.history, t), [state.history, t]);
  const reduced = useMemo(() => window.matchMedia("(prefers-reduced-motion: reduce)").matches, []);
  const glideMs = reduced || mission.phase !== "running" ? 0 : 900 / mission.speed;
  return (
    <main className="flex min-h-0 flex-1">
      <div className="h-full min-w-0 flex-1">
        <Panel name="map">
          <MapPanel
            frame={frame}
            scenario={scenario}
            selected={selected}
            trails={trails}
            preview={props.preview}
            focus={focus}
            glideMs={glideMs}
            action={props.action}
            onAction={props.onAction}
            onSelect={onSelect}
            send={send}
            events={state.events}
          />
        </Panel>
      </div>
      <div className="flex h-full w-[32%] min-w-[420px] max-w-[600px] shrink-0 flex-col overflow-y-auto border-l border-rule bg-surface">
        <Panel name="agent table">
          <AgentTable frame={frame} roster={scenario.roster} selected={selected} onSelect={onSelect} />
        </Panel>
        <Panel name="forecast">
          <ForesightChart forecast={state.forecast} />
        </Panel>
        <Panel name="log">
          <MissionLog
            decisions={past ? state.decisions.filter((d) => d.t <= t) : state.decisions}
            events={past ? state.events.filter((e) => e.t <= t) : state.events}
            selected={record}
            onSelect={(d) => {
              onRecord(d.id);
              onSelect(d.agents[0] ?? null);
              onFocus(d.cells[0] ?? null);
            }}
            onEvent={(e) => {
              const cell = e.data.cell;
              onFocus(Array.isArray(cell) ? (cell as Cell) : null);
            }}
          />
        </Panel>
        <CommsQueue comms={state.comms} />
      </div>
    </main>
  );
}
