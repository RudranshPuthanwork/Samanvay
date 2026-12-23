import type { MissionState, Scenario } from "../types";
import { clock } from "../lib/format";

export type Stage = "brief" | "operate" | "compare" | "review";
const STAGES: { id: Stage; name: string }[] = [
  { id: "brief", name: "Brief" },
  { id: "operate", name: "Operate" },
  { id: "compare", name: "Compare" },
  { id: "review", name: "Review" },
];
export const SPEEDS = [1, 2, 5, 10, 20];

interface HeaderProps {
  scenario: Scenario | null;
  mission: MissionState | null;
  t: number;
  connected: boolean;
  source: string;
  stage: Stage;
  light: boolean;
  onStage: (stage: Stage) => void;
  onPlay: () => void;
  onSpeed: (speed: number) => void;
  onEnd: () => void;
  onTheme: () => void;
  onShare: () => void;
  onKeys: () => void;
}

export function Header({
  scenario,
  mission,
  t,
  connected,
  source,
  stage,
  light,
  onStage,
  onPlay,
  onSpeed,
  onEnd,
  onTheme,
  onShare,
  onKeys,
}: HeaderProps) {
  const phase = mission?.phase ?? "awaiting";
  const active = phase === "running" || phase === "paused";
  const started = active || phase === "ended";
  const open: Record<Stage, boolean> = { brief: true, operate: started, compare: started, review: true };
  const shown = STAGES.filter(({ id }) => id !== "compare" || scenario?.rival);
  return (
    <header className="flex h-14 shrink-0 items-center gap-6 border-b border-rule bg-surface px-4">
      <h1 className="flex items-baseline gap-2 text-xl font-semibold">
        SAMANVAY
        <span lang="hi" className="font-devanagari text-base font-normal text-ink-3">
          समन्वय
        </span>
      </h1>
      <nav aria-label="Stage" className="flex gap-1">
        {shown.map(({ id, name }) => (
          <button
            key={id}
            type="button"
            disabled={!open[id]}
            aria-current={stage === id ? "page" : undefined}
            onClick={() => onStage(id)}
            className={`text-button ${stage === id ? "is-on" : ""}`}
          >
            {name}
          </button>
        ))}
      </nav>
      <div className="ml-auto flex items-center gap-3 whitespace-nowrap text-sm text-ink-2">
        {source && <span className={connected ? "text-ink-3 max-[1340px]:hidden" : "text-safety"}>{source}</span>}
        {scenario && started && (
          <span title={scenario.scenario_id} className="max-[1500px]:hidden">
            {scenario.zone_mapped ? scenario.zone_name : "Practice grid"}, seed{" "}
            <span className="figure">{scenario.seed}</span>
          </span>
        )}
        {started && (
          <span className="figure text-xl font-medium text-ink" aria-label="Mission clock">
            {clock(t)}
            <span className="text-sm font-normal text-ink-3"> / {clock(mission?.duration_s ?? 0)}</span>
          </span>
        )}
        {active && (
          <>
            <button type="button" className="button w-20" onClick={onPlay}>
              {phase === "running" ? "Pause" : "Play"}
            </button>
            <span role="group" aria-label="Speed" className="flex">
              {SPEEDS.map((speed) => (
                <button
                  key={speed}
                  type="button"
                  aria-pressed={mission?.speed === speed}
                  onClick={() => onSpeed(speed)}
                  className={`text-button figure ${mission?.speed === speed ? "is-on" : ""}`}
                >
                  {speed}×
                </button>
              ))}
            </span>
            <button type="button" className="button" onClick={onEnd}>
              End mission
            </button>
          </>
        )}
        <button type="button" className="text-button" disabled={scenario === null} onClick={onShare}>
          Copy link
        </button>
        <button type="button" className="text-button" aria-keyshortcuts="?" onClick={onKeys}>
          Keys
        </button>
        <button type="button" className="text-button" onClick={onTheme}>
          {light ? "Dark" : "Light"}
        </button>
      </div>
    </header>
  );
}
