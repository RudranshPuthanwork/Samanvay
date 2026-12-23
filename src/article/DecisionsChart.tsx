import { useState } from "react";
import { clock, unbroken } from "../lib/format";
import { Figure, Wide } from "./Figure";
import type { Decisions } from "./openings";
import { useFigure } from "./python";

const LANES = [
  ["machine", "The machine decided", "var(--color-fact)"],
  ["question", "The machine asked", "var(--color-attention)"],
  ["default", "Nobody answered, so the default ran", "var(--color-policy)"],
] as const;
const LANE = 44;

/** Every decision of one mission on a time line, by who took it. */
export function DecisionsChart({ opening }: { opening: Decisions }) {
  const { value, run, busy, note } = useFigure("decisions", opening);
  const question = value.rows.findIndex((r) => r.by === "question");
  const [picked, setPicked] = useState(Math.max(0, question));
  const row = value.rows[Math.min(picked, value.rows.length - 1)];
  const count = (by: string) => value.rows.filter((r) => r.by === by).length;
  const height = LANES.length * LANE + 20;
  return (
    <Figure
      number={1}
      title="One mission, every decision"
      note={note}
      caption={
        <>
          The first <span className="figure">{clock(value.seconds)}</span> of an earthquake mission in Vile Parle West,
          with nobody at the console. Each mark is one entry of the decision log. Running it again gives the same
          entries, because the seed fixes everything.
        </>
      }
    >
      <Wide>
        {(width) => {
          const x = (t: number) => 4 + (t / value.seconds) * (width - 8);
          return (
            <svg width={width} height={height} role="img" aria-label="Decisions over time, one lane for each decider">
              {LANES.map(([by, name, colour], lane) => (
                <g key={by}>
                  <text x={0} y={lane * LANE + 13} fontSize={12} fill="var(--color-ink-2)">
                    {name}: <tspan className="figure">{count(by)}</tspan>
                  </text>
                  <line x1={0} x2={width} y1={lane * LANE + 38} y2={lane * LANE + 38} stroke="var(--color-rule)" />
                  {value.rows.map(
                    (r, i) =>
                      r.by === by && (
                        <g key={r.id} onClick={() => setPicked(i)} className="cursor-pointer">
                          <rect x={x(r.t) - 5} y={lane * LANE + 18} width={10} height={20} fill="transparent" />
                          <rect
                            x={x(r.t) - (i === picked ? 2 : 1)}
                            y={lane * LANE + (i === picked ? 18 : 24)}
                            width={i === picked ? 4 : 2}
                            height={i === picked ? 20 : 14}
                            fill={i === picked ? "var(--color-ink)" : colour}
                          />
                        </g>
                      ),
                  )}
                </g>
              ))}
              <g className="figure" fontSize={12} fill="var(--color-ink-3)">
                <text x={0} y={height - 4}>
                  00:00
                </text>
                <text x={width} y={height - 4} textAnchor="end">
                  {clock(value.seconds)}
                </text>
              </g>
            </svg>
          );
        }}
      </Wide>
      {row && (
        <p className="mt-3 min-h-[84px] border-l border-rule-strong pl-3 text-sm" aria-live="polite">
          <span className="figure text-xs text-ink-3">
            {clock(row.t)}, decision {row.id}
          </span>
          <br />
          {unbroken(row.text)}
        </p>
      )}
      <div className="mt-2 flex flex-wrap gap-2">
        <button type="button" className="button" disabled={picked === 0} onClick={() => setPicked(picked - 1)}>
          Earlier
        </button>
        <button
          type="button"
          className="button"
          disabled={picked >= value.rows.length - 1}
          onClick={() => setPicked(picked + 1)}
        >
          Later
        </button>
        <button type="button" className="button" disabled={busy} onClick={() => run()}>
          Run this mission again
        </button>
      </div>
    </Figure>
  );
}
