import { useMemo, useState } from "react";
import type { DecisionRecord, SimEvent } from "../types";
import { TimeOnce } from "./TimeOnce";
import { TAG_COLOUR, originName, plain, unbroken } from "../lib/format";

type Row = { key: string; t: number } & ({ decision: DecisionRecord } | { event: SimEvent });

const SHOWN = 300;

interface MissionLogProps {
  decisions: DecisionRecord[];
  events: SimEvent[];
  selected: number | null;
  onSelect: (record: DecisionRecord) => void;
  onEvent: (event: SimEvent) => void;
}

/** Events and decisions in one timeline, newest first. */
export function MissionLog({ decisions, events, selected, onSelect, onEvent }: MissionLogProps) {
  const [show, setShow] = useState({ decisions: true, events: true });
  const rows = useMemo(() => {
    const all: Row[] = [
      ...(show.events ? events.map((event) => ({ key: `e${event.id}`, t: event.t, event })) : []),
      ...(show.decisions ? decisions.map((decision) => ({ key: `d${decision.id}`, t: decision.t, decision })) : []),
    ];
    // Same second: the event comes before the decision it caused, so newest first puts it below.
    return all
      .map((row, i) => ({ row, i }))
      .sort((a, b) => b.row.t - a.row.t || b.i - a.i)
      .slice(0, SHOWN)
      .map(({ row }) => row);
  }, [decisions, events, show]);

  return (
    <section aria-labelledby="log-title" className="flex min-h-[240px] flex-1 flex-col">
      <div className="panel-head border-b border-rule">
        <h2 id="log-title">Log</h2>
        <span className="flex gap-1">
          {(["decisions", "events"] as const).map((kind) => (
            <button
              key={kind}
              type="button"
              aria-pressed={show[kind]}
              onClick={() => setShow((s) => ({ ...s, [kind]: !s[kind] }))}
              className={`text-button ${show[kind] ? "is-on" : ""}`}
            >
              {kind === "decisions" ? `Decisions ${decisions.length}` : `Events ${events.length}`}
            </button>
          ))}
        </span>
      </div>
      <ul className="min-h-0 flex-1 overflow-y-auto text-sm">
        {rows.length === 0 && <li className="p-4 text-ink-3">Nothing logged yet</li>}
        {rows.map((row, i) => {
          const isDecision = "decision" in row;
          return (
            <li key={row.key} className="new-row border-b border-rule">
              <button
                type="button"
                onClick={() => (isDecision ? onSelect(row.decision) : onEvent(row.event))}
                className={`grid w-full grid-cols-[52px_1fr] gap-2 px-4 py-2.5 text-left hover:bg-surface-raised ${
                  isDecision && selected === row.decision.id ? "bg-surface-raised" : ""
                }`}
              >
                <TimeOnce t={row.t} before={rows[i - 1]?.t} />
                {isDecision ? (
                  <span>
                    <span className="text-sm leading-snug text-ink">{unbroken(row.decision.explanation)}</span>
                    <span className="mt-0.5 block text-xs text-ink-3">
                      <span className={TAG_COLOUR[row.decision.classification]}>
                        {row.decision.classification.toLowerCase()}
                      </span>
                      , {plain(row.decision.kind)},{" "}
                      <span className="code" title={`SHA-256 ${row.decision.hash}`}>
                        {row.decision.hash.slice(0, 8)}
                      </span>
                    </span>
                  </span>
                ) : (
                  <span className="text-ink-2">
                    {row.event.text} <span className="text-ink-3">({originName(row.event.origin)})</span>
                  </span>
                )}
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
