import { useEffect, useRef, useState } from "react";
import type { ClientMessage } from "../types";
import type { ConsoleState } from "../lib/useConsole";
import { BEATS, type Mark, WALKTHROUGH_PLAN, WALKTHROUGH_SPEED, markOf } from "../lib/walkthrough";
import type { Stage } from "./Header";

interface WalkthroughProps {
  state: ConsoleState;
  send: (message: ClientMessage) => void;
  onStage: (stage: Stage) => void;
  onLookBack: (t: number | null) => void;
  onLeave: () => void;
}

/** Ten steps through a live mission. It only does what the operator could do with the same buttons. */
export function Walkthrough({ state, send, onStage, onLookBack, onLeave }: WalkthroughProps) {
  const [reached, setReached] = useState(0);
  const [shown, setShown] = useState(0);
  const [begun, setBegun] = useState<Mark[]>([]);
  const [ended, setEnded] = useState<(number | null)[]>([]);
  const loaded = useRef(false);
  const beat = BEATS[shown];
  const since = begun[shown] ?? { t: 0, event: -1, decision: -1 };
  const running = beat?.until !== undefined && ended[reached] === undefined && shown === reached;

  useEffect(() => {
    if (loaded.current) return;
    loaded.current = true;
    send({ type: "SIM_CONTROL", action: "reset", ...WALKTHROUGH_PLAN });
  }, [send]);

  const done = running && beat?.until?.(state, since) === true;
  useEffect(() => {
    if (!done) return;
    setEnded((list) => {
      const next = [...list];
      next[reached] = state.frame?.t ?? null;
      return next;
    });
    send({ type: "SIM_CONTROL", action: "pause" });
  }, [done, reached, send, state.frame]);

  const forward = () => {
    if (shown < reached) {
      const next = shown + 1;
      setShown(next);
      onLookBack(next === reached ? null : (ended[next] ?? null));
      return;
    }
    const index = reached + 1;
    const next = BEATS[index];
    if (!next) return onLeave();
    setBegun((list) => {
      const marks = [...list];
      marks[index] = markOf(state);
      return marks;
    });
    onLookBack(null);
    onStage(next.stage);
    next.act?.(state).forEach(send);
    if (next.until) {
      send({ type: "SIM_CONTROL", action: "speed", speed: WALKTHROUGH_SPEED });
      send({ type: "SIM_CONTROL", action: "play" });
    }
    setReached(index);
    setShown(index);
  };
  const back = () => {
    const next = Math.max(0, shown - 1);
    setShown(next);
    if (BEATS[next]?.stage === "operate") onLookBack(ended[next] ?? null);
  };

  if (!beat) return null;
  return (
    <section
      aria-labelledby="beat-title"
      className="flex min-h-[92px] shrink-0 items-center gap-8 border-b-2 border-attention bg-surface-raised px-4 py-3"
    >
      <div className="min-w-0 flex-1" aria-live="polite">
        <h2 id="beat-title" className="text-xl font-semibold">
          <span className="figure text-ink-3">
            {shown + 1} of {BEATS.length}
          </span>{" "}
          {beat.title}
        </h2>
        <p className="mt-1 max-w-[110ch] text-sm text-ink-2">{running ? beat.waiting : beat.text(state, since)}</p>
      </div>
      <div className="flex shrink-0 items-center gap-2">
        <button type="button" className="text-button" disabled={shown === 0} onClick={back}>
          Back
        </button>
        <button type="button" className="button is-primary" disabled={running} onClick={forward}>
          {shown === BEATS.length - 1 ? "Take over" : "Next"}
        </button>
        <button type="button" className="text-button" onClick={onLeave}>
          Leave
        </button>
      </div>
    </section>
  );
}
