import { useCallback, useEffect, useRef, useState } from "react";
import type { Escalation, LossPoint, Preview } from "../types";
import { agentName, clock, percent, unbroken } from "../lib/format";
import { ParetoChart } from "./ParetoChart";

/** The agent that is lost in the largest share of the futures. */
function mostLost(losses: LossPoint[]): string {
  const shares = new Map<string, number>();
  for (const { agent_id, share } of losses) shares.set(agent_id, (shares.get(agent_id) ?? 0) + share);
  return [...shares].sort((a, b) => b[1] - a[1])[0]?.[0] ?? "";
}

interface EscalationDialogProps {
  escalation: Escalation;
  t: number;
  onChoose: (option: string) => void;
  onPreview: (preview: Preview | null) => void;
}

export function EscalationDialog({ escalation, t, onChoose, onPreview }: EscalationDialogProps) {
  const { options, default_option_id } = escalation;
  const [selected, setSelected] = useState(() =>
    Math.max(
      0,
      options.findIndex((o) => o.id === default_option_id),
    ),
  );
  const list = useRef<HTMLDivElement | null>(null);
  const option = options[selected];

  useEffect(() => list.current?.focus({ preventScroll: true }), [escalation.escalation_id]);
  useEffect(() => {
    onPreview(option ? { routes: Object.values(option.routes), losses: option.losses } : null);
    return () => onPreview(null);
  }, [option, onPreview]);

  const move = useCallback(
    (by: number) => setSelected((i) => (i + by + options.length) % options.length),
    [options.length],
  );

  return (
    <div
      role="dialog"
      aria-modal="false"
      aria-labelledby="question-title"
      className="dialog absolute bottom-0 right-0 top-0 z-30 flex w-[32%] min-w-[420px] max-w-[600px] flex-col overflow-y-auto border-l-4 border-attention bg-surface px-6 pt-5"
    >
      <div className="flex items-baseline justify-between gap-4">
        <h2 id="question-title" className="text-xl font-semibold text-attention min-[1500px]:text-2xl">
          {escalation.mission_at_risk ? "A rescue is at risk. Which plan?" : "More aid or less risk?"}
        </h2>
        <p className="shrink-0 text-right text-xs text-ink-2" title="Counted at normal speed">
          Default in <span className="figure text-xl font-semibold text-ink">{clock(escalation.deadline_t - t)}</span>
        </p>
      </div>
      <p className="mt-2 text-sm text-ink-2">{unbroken(escalation.trigger_reason)}</p>
      <div className="my-2 max-w-[520px] [@media(max-height:800px)]:order-1">
        <ParetoChart options={options} selected={selected} onSelect={setSelected} />
      </div>
      <div
        ref={list}
        role="listbox"
        tabIndex={0}
        aria-label="Plans"
        aria-activedescendant={option ? `option-${option.id}` : undefined}
        className="border-y border-rule [@media(max-height:800px)]:mt-3"
        onKeyDown={(e) => {
          if (e.key === "ArrowDown") move(1);
          else if (e.key === "ArrowUp") move(-1);
          else if (e.key === "Enter" && option) onChoose(option.id);
          else return;
          e.preventDefault();
          e.stopPropagation();
        }}
      >
        {options.map((o, i) => (
          <div
            key={o.id}
            id={`option-${o.id}`}
            role="option"
            aria-selected={i === selected}
            onClick={() => setSelected(i)}
            className={`cursor-pointer border-b border-l-4 border-b-rule px-4 py-3 last:border-b-0 ${
              i === selected ? "border-l-accent bg-surface-raised" : "border-l-transparent hover:bg-surface-raised"
            }`}
          >
            <div className="flex flex-wrap items-baseline justify-between gap-x-3">
              <span className="whitespace-nowrap text-base font-semibold">
                <span className="figure text-ink-3">{i + 1}</span> {o.title}
              </span>
              <span className="whitespace-nowrap text-xs text-ink-3">
                aid <span className="figure text-sm font-semibold text-ink">{o.esa_mean.toFixed(2)}</span>, loss{" "}
                <span className="figure text-sm font-semibold text-ink">{percent(o.p_agent_loss)}</span>, rescue failure{" "}
                <span className="figure text-sm font-semibold text-ink">{percent(o.p_p1_fail)}</span>
              </span>
            </div>
            <p className="mt-1 text-sm text-ink-2">
              {o.is_default && <span className="font-medium text-ink">The default. </span>}
              {o.tradeoff_summary}
            </p>
          </div>
        ))}
      </div>
      <div className="sticky bottom-0 order-2 mt-auto flex items-center justify-between gap-3 bg-surface pb-4 pt-3">
        <span className="text-xs text-ink-3">
          Arrow keys move, Enter chooses. The map shows the routes of the marked plan
          {option && option.losses.length > 0 && (
            <>
              {" "}
              and, as red crosses, where an agent is lost in some of the futures. Most often it is{" "}
              {agentName(mostLost(option.losses))}
            </>
          )}
          .
        </span>
        <button type="button" className="button is-primary" onClick={() => option && onChoose(option.id)}>
          Use plan {selected + 1}
        </button>
      </div>
    </div>
  );
}
