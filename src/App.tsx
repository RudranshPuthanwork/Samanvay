import { useCallback, useEffect, useMemo, useState } from "react";
import type { Cell, Frame, MapAction } from "./types";
import { useConsole } from "./lib/useConsole";
import { clock } from "./lib/format";
import { AgentTable } from "./components/AgentTable";
import { BriefStage } from "./components/BriefStage";
import { CommsQueue } from "./components/CommsQueue";
import { ControlRow } from "./components/ControlRow";
import { EscalationDialog } from "./components/EscalationDialog";
import { ForesightChart } from "./components/ForesightChart";
import { Header, SPEEDS, type Stage } from "./components/Header";
import { KpiLine } from "./components/KpiLine";
import { MapPanel } from "./components/MapPanel";
import { MissionLog } from "./components/MissionLog";
import { ReviewStage } from "./components/ReviewStage";

const TRAIL_S = 20;
const STAGE_OF = {
  awaiting: "brief",
  proposed: "brief",
  running: "operate",
  paused: "operate",
  ended: "review",
} as const;

function trailsAt(history: Frame[], t: number): Record<string, Cell[]> {
  const recent = history.filter((f) => f.t <= t && f.t >= t - TRAIL_S);
  const trails: Record<string, Cell[]> = {};
  for (const frame of recent) {
    for (const agent of Object.values(frame.agents)) (trails[agent.id] ??= []).push(agent.pos);
  }
  return trails;
}

export function App() {
  const { state, send, clearNotice } = useConsole();
  const { scenario, mission, history, decisions, events, escalation } = state;
  const phase = mission?.phase ?? "awaiting";
  const [stage, setStage] = useState<Stage>("brief");
  const [light, setLight] = useState(false);
  const [selected, setSelected] = useState<string | null>(null);
  const [record, setRecord] = useState<number | null>(null);
  const [focus, setFocus] = useState<Cell | null>(null);
  const [preview, setPreview] = useState<Cell[][]>([]);
  const [action, setAction] = useState<MapAction | null>(null);
  const [backTo, setBackTo] = useState<number | null>(null);

  useEffect(() => {
    document.documentElement.dataset.theme = light ? "light" : "dark";
  }, [light]);

  const stageOfPhase = STAGE_OF[phase];
  useEffect(() => {
    setStage(stageOfPhase);
    if (stageOfPhase === "brief") {
      setSelected(null);
      setRecord(null);
      setFocus(null);
      setAction(null);
    }
  }, [stageOfPhase, scenario]);
  useEffect(() => {
    if (phase !== "paused") setBackTo(null);
  }, [phase]);

  const togglePlay = useCallback(
    () => send({ type: "SIM_CONTROL", action: phase === "running" ? "pause" : "play" }),
    [phase, send],
  );
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setAction(null);
        setSelected(null);
        setFocus(null);
        return;
      }
      const typing = e.target instanceof HTMLElement && e.target.closest("input, textarea, select, button, a");
      if (typing || e.ctrlKey || e.metaKey || e.altKey || stageOfPhase !== "operate") return;
      const speed = SPEEDS[Number(e.key) - 1];
      if (e.key === " ") {
        e.preventDefault();
        togglePlay();
      } else if (speed !== undefined) send({ type: "SIM_CONTROL", action: "speed", speed });
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [send, stageOfPhase, togglePlay]);

  const live = state.frame;
  const frame = (backTo === null ? null : history.find((f) => f.t >= backTo)) ?? live;
  const t = frame?.t ?? 0;
  const trails = useMemo(() => trailsAt(history, t), [history, t]);
  const reduced = useMemo(() => window.matchMedia("(prefers-reduced-motion: reduce)").matches, []);
  const glideMs = reduced || phase !== "running" ? 0 : 900 / (mission?.speed ?? 1);

  return (
    <div className="flex h-screen flex-col overflow-hidden">
      <Header
        scenario={scenario}
        mission={mission}
        t={t}
        connected={state.connected}
        stage={stage}
        light={light}
        onStage={setStage}
        onPlay={togglePlay}
        onSpeed={(speed) => send({ type: "SIM_CONTROL", action: "speed", speed })}
        onEnd={() => send({ type: "MISSION_END" })}
        onTheme={() => setLight((l) => !l)}
      />
      {!scenario || !mission || !frame ? (
        <main className="p-6 text-sm text-ink-2">
          Waiting for the server. Start it with <span className="figure">python -m samanvay serve</span>.
        </main>
      ) : stage === "brief" ? (
        <>
          <BriefStage key={scenario.scenario_id} scenario={scenario} mission={mission} frame={frame} send={send} />
          {state.notice && (
            <p role="alert" className="border-t border-rule bg-surface px-6 py-2 text-sm text-safety">
              {state.notice}
            </p>
          )}
        </>
      ) : stage === "review" ? (
        <ReviewStage key={scenario.scenario_id} />
      ) : (
        <>
          <KpiLine kpis={frame.kpis} />
          {phase === "paused" && history.length > 1 && (
            <div className="flex h-8 shrink-0 items-center gap-3 border-b border-rule bg-surface px-3 text-xs">
              <label htmlFor="back" className="text-attention">
                Paused. Look back
              </label>
              <input
                id="back"
                type="range"
                className="w-80"
                min={history[0]?.t ?? 0}
                max={live?.t ?? 0}
                step={1}
                value={t}
                onChange={(e) => setBackTo(Number(e.target.value))}
              />
              <span className="figure text-ink-2">{clock(t)}</span>
              {backTo !== null && (
                <button type="button" className="text-button" onClick={() => setBackTo(null)}>
                  Back to now
                </button>
              )}
            </div>
          )}
          <main className="relative flex min-h-0 flex-1">
            <div className="h-full w-[66%] min-w-0">
              <MapPanel
                frame={frame}
                scenario={scenario}
                selected={selected}
                trails={trails}
                preview={preview}
                focus={focus}
                glideMs={glideMs}
                action={action}
                onAction={setAction}
                onSelect={setSelected}
                send={send}
              />
            </div>
            <div className="flex h-full min-w-0 flex-1 flex-col border-l border-rule bg-surface">
              <AgentTable frame={frame} selected={selected} onSelect={setSelected} />
              <ForesightChart forecast={state.forecast} />
              <MissionLog
                decisions={backTo === null ? decisions : decisions.filter((d) => d.t <= t)}
                events={backTo === null ? events : events.filter((e) => e.t <= t)}
                selected={record}
                onSelect={(d) => {
                  setRecord(d.id);
                  setSelected(d.agents[0] ?? null);
                  setFocus(d.cells[0] ?? null);
                }}
                onEvent={(e) => {
                  const cell = e.data.cell;
                  setFocus(Array.isArray(cell) ? (cell as Cell) : null);
                }}
              />
              <CommsQueue comms={state.comms} />
            </div>
            {escalation && (
              <EscalationDialog
                key={escalation.escalation_id}
                escalation={escalation}
                t={live?.t ?? 0}
                onPreview={setPreview}
                onChoose={(option) =>
                  send({
                    type: "ESCALATION_RESPONSE",
                    escalation_id: escalation.escalation_id,
                    chosen_option: option,
                  })
                }
              />
            )}
          </main>
          <ControlRow
            frame={frame}
            policy={mission.policy}
            selected={selected}
            action={action}
            onAction={setAction}
            notice={state.notice}
            onDismiss={clearNotice}
            send={send}
          />
        </>
      )}
    </div>
  );
}
