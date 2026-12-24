import { useCallback, useEffect, useRef, useState } from "react";
import type { Cell, ClientMessage, MapAction, MissionPlan, Preview } from "../types";
import { useConsole } from "../lib/useConsole";
import { clock } from "../lib/format";
import { type Link, planOf, writeLink } from "../lib/link";
import { setLight, useLight } from "../lib/theme";
import type { Transport } from "../lib/transport";
import { BriefStage } from "./BriefStage";
import { CompareStage } from "./CompareStage";
import { BootStage } from "./Headline";
import { ControlRow } from "./ControlRow";
import { EscalationDialog } from "./EscalationDialog";
import { Header, SPEEDS, type Stage } from "./Header";
import { KpiLine } from "./KpiLine";
import { OperateStage } from "./OperateStage";
import { ReviewStage } from "./ReviewStage";
import { ShortcutSheet } from "./ShortcutSheet";
import { Walkthrough } from "./Walkthrough";

const STAGE_OF = {
  awaiting: "brief",
  proposed: "brief",
  running: "operate",
  paused: "operate",
  ended: "review",
} as const;

const SOURCE_TEXT = { server: "", browser: "Running in this browser", recording: "Recording" };

interface ConsoleProps {
  transport: Transport;
  link: Link;
  onRecordings: () => void;
}

export function Console({ transport, link, onRecordings }: ConsoleProps) {
  const { state, send, clearNotice } = useConsole(transport);
  const { scenario, mission, history, escalation } = state;
  const phase = mission?.phase ?? "awaiting";
  const [stage, setStage] = useState<Stage>(link.view === "results" ? "review" : "brief");
  const light = useLight();
  const [selected, setSelected] = useState<string | null>(null);
  const [record, setRecord] = useState<number | null>(null);
  const [focus, setFocus] = useState<Cell | null>(null);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [action, setAction] = useState<MapAction | null>(null);
  const [backTo, setBackTo] = useState<number | null>(null);
  const [keys, setKeys] = useState(false);
  const [guided, setGuided] = useState(link.view === "walkthrough");
  const [draft, setDraft] = useState<MissionPlan | null>(null);
  const [asked, setAsked] = useState(false);
  const [copied, setCopied] = useState<string | null>(null);

  const load = useCallback(
    (plan: MissionPlan) => {
      setDraft(plan);
      send({ type: "SIM_CONTROL", action: "reset", ...plan });
    },
    [send],
  );
  // A link asks for its mission once, as soon as there is something to ask.
  useEffect(() => {
    if (asked || !scenario) return;
    setAsked(true);
    if (link.plan && transport.kind !== "recording" && link.view !== "walkthrough") {
      load(link.plan);
      if (link.speed) send({ type: "SIM_CONTROL", action: "speed", speed: link.speed });
    }
  }, [asked, link, load, scenario, send, transport.kind]);

  const stageOfPhase = STAGE_OF[phase];
  const compare = link.view === "compare";
  // A link to the results opens them, also during a mission. Later the review opens on the mission.
  const [toResults, setToResults] = useState(link.view === "results");
  if (toResults && stage !== "review") setToResults(false);
  useEffect(() => {
    if (!scenario) return;
    setStage((now) => {
      if (link.view === "results" && now === "review") return now;
      if (stageOfPhase === "operate") return (compare || now === "compare") && scenario.rival ? "compare" : "operate";
      return stageOfPhase;
    });
    if (stageOfPhase === "brief") {
      setSelected(null);
      setRecord(null);
      setFocus(null);
      setAction(null);
    }
  }, [compare, link.view, stageOfPhase, scenario]);
  useEffect(() => {
    if (phase !== "paused") setBackTo(null);
  }, [phase]);

  const togglePlay = useCallback(
    () => send({ type: "SIM_CONTROL", action: phase === "running" ? "pause" : "play" }),
    [phase, send],
  );
  // Space plays and pauses, also straight after a click on a button. A button reached with Tab keeps its Space.
  const clicked = useRef<Element | null>(null);
  useEffect(() => {
    const onClick = (e: PointerEvent) => {
      clicked.current = e.target instanceof Element ? e.target.closest("button, a, summary") : null;
    };
    const onFocus = (e: FocusEvent) => {
      if (e.target !== clicked.current) clicked.current = null;
    };
    window.addEventListener("pointerdown", onClick);
    window.addEventListener("focusin", onFocus);
    return () => {
      window.removeEventListener("pointerdown", onClick);
      window.removeEventListener("focusin", onFocus);
    };
  }, []);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setAction(null);
        setSelected(null);
        setFocus(null);
        return;
      }
      const typing = e.target instanceof HTMLElement && e.target.closest("input, textarea, select");
      if (typing || e.ctrlKey || e.metaKey || e.altKey) return;
      if (e.key === "?") return setKeys((open) => !open);
      const control = e.target instanceof HTMLElement ? e.target.closest<HTMLElement>("button, a, summary") : null;
      const onControl = control !== null && control !== clicked.current;
      if (stageOfPhase !== "operate") return;
      const speed = SPEEDS[Number(e.key) - 1];
      if (e.key === " " && !onControl) {
        e.preventDefault();
        control?.blur();
        togglePlay();
      } else if (speed !== undefined) send({ type: "SIM_CONTROL", action: "speed", speed });
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [send, stageOfPhase, togglePlay]);

  const share = () => {
    if (!scenario || !mission) return;
    const view = stage === "compare" ? "compare" : "console";
    const address = `${window.location.origin}${window.location.pathname}${writeLink(planOf(scenario, mission), view, mission.speed)}`;
    navigator.clipboard.writeText(address).then(
      () => setCopied("Link copied. It starts this mission again and repeats every input at its time."),
      () => setCopied(address), // No permission to copy, so show it
    );
  };
  useEffect(() => {
    if (copied === null) return;
    const timer = setTimeout(() => setCopied(null), 8000);
    return () => clearTimeout(timer);
  }, [copied]);

  const live = state.frame;
  const frame = (backTo === null ? null : history.find((f) => f.t >= backTo)) ?? live;
  const t = frame?.t ?? 0;
  const answer = (option: string) =>
    escalation && send({ type: "ESCALATION_RESPONSE", escalation_id: escalation.escalation_id, chosen_option: option });
  const mapClick = (cell: Cell) => {
    if (action === null) return;
    const [message, next] = carryOut(action, cell);
    if (message) send(message);
    setAction(next);
  };
  const source = state.connected
    ? SOURCE_TEXT[transport.kind]
    : transport.kind === "server" && scenario
      ? "Server not reachable. Reconnecting."
      : "";

  return (
    <div className="flex h-screen flex-col overflow-hidden">
      <Header
        scenario={scenario}
        mission={mission}
        t={t}
        connected={state.connected}
        source={source}
        stage={stage}
        light={light}
        onStage={setStage}
        onPlay={togglePlay}
        onSpeed={(speed) => send({ type: "SIM_CONTROL", action: "speed", speed })}
        onEnd={() => send({ type: "MISSION_END" })}
        onTheme={() => setLight(!light)}
        onShare={share}
        onKeys={() => setKeys(true)}
      />
      {keys && <ShortcutSheet onClose={() => setKeys(false)} />}
      {copied && (
        <p role="status" className="border-b border-rule bg-surface-raised px-4 py-2 text-sm text-ink-2">
          {copied}
        </p>
      )}
      {guided && scenario && (
        <Walkthrough
          state={state}
          send={send}
          onStage={setStage}
          onLookBack={setBackTo}
          onLeave={() => setGuided(false)}
        />
      )}
      {!scenario || !mission || !frame ? (
        stage === "review" ? (
          <ReviewStage transport={transport} ended={false} evaluation />
        ) : (
          <BootStage
            progress={state.progress ?? "Waiting for the mission"}
            onRecordings={transport.kind === "recording" ? undefined : onRecordings}
          />
        )
      ) : stage === "brief" ? (
        <>
          <BriefStage
            scenario={scenario}
            mission={mission}
            frame={frame}
            plan={draft ?? { ...planOf(scenario, mission), inputs: [] }}
            optimiser={transport.kind === "server"}
            onPlan={setDraft}
            onLoad={load}
            onReturn={() => setStage("operate")}
            onWalkthrough={() => {
              setDraft(null);
              setGuided(true);
            }}
            send={send}
          />
          {state.notice && (
            <p role="alert" className="border-t border-rule bg-surface px-6 py-2 text-sm text-safety">
              {state.notice}
            </p>
          )}
        </>
      ) : stage === "review" ? (
        <ReviewStage
          key={scenario.scenario_id}
          transport={transport}
          ended={phase === "ended"}
          evaluation={toResults}
        />
      ) : (
        <>
          {stage === "operate" && <KpiLine kpis={frame.kpis} />}
          {stage === "operate" && phase === "paused" && !guided && history.length > 1 && (
            <div className="flex h-11 shrink-0 items-center gap-4 border-b border-rule bg-surface px-4 text-sm">
              <label htmlFor="back" className="font-medium">
                Paused. Look back
              </label>
              <input
                id="back"
                type="range"
                className="flex-1"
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
          <div className="relative flex min-h-0 flex-1 flex-col">
            {stage === "compare" && state.rival && live ? (
              <CompareStage
                scenario={scenario}
                frame={live}
                rival={state.rival}
                race={state.race}
                duration={mission.duration_s}
                decisions={state.decisions}
                events={state.events}
                selected={selected}
                preview={preview}
                draft={action?.kind === "no_fly" ? action.corners : []}
                picking={action !== null}
                glideMs={phase === "running" ? 900 / mission.speed : 0}
                onCell={mapClick}
                onAgent={setSelected}
              />
            ) : (
              <OperateStage
                state={state}
                scenario={scenario}
                mission={mission}
                frame={frame}
                past={backTo !== null}
                selected={selected}
                onSelect={setSelected}
                record={record}
                onRecord={setRecord}
                focus={focus}
                onFocus={setFocus}
                preview={preview}
                action={action}
                onAction={setAction}
                send={send}
              />
            )}
            {escalation && (
              <EscalationDialog
                key={escalation.escalation_id}
                escalation={escalation}
                t={live?.t ?? 0}
                onPreview={setPreview}
                onChoose={answer}
              />
            )}
          </div>
          {transport.kind === "recording" ? (
            <p className="flex h-12 shrink-0 items-center gap-3 border-t border-rule bg-surface px-4 text-sm text-ink-2">
              {state.notice ?? "A recorded mission. Every choice in it was made when it was recorded."}
              <button type="button" className="text-button" onClick={onRecordings}>
                Other recordings
              </button>
            </p>
          ) : (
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
          )}
        </>
      )}
    </div>
  );
}

/** What a click on a cell does for the action in hand, and what is in hand afterwards. */
function carryOut(action: MapAction, cell: Cell): [ClientMessage | null, MapAction | null] {
  if (action.kind === "inject") return [{ type: "INJECT_EVENT", event_type: action.event, cell }, null];
  if (action.kind === "order") return [{ type: "OPERATOR_COMMAND", agent_id: action.agent, target_cell: cell }, null];
  return [null, { kind: "no_fly", corners: [...action.corners, cell] }];
}
