import { useState } from "react";
import { clock, percent } from "../lib/format";
import { Figure, Slider, Wide } from "./Figure";
import type { Futures } from "./openings";
import { useFigure } from "./python";

const COUNTS = [8, 16, 32, 64, 128, 256];
const signed = (v: number) => `${v < 0 ? "−" : "+"}${Math.abs(v).toFixed(2)}`;

/** One real question: two plans over the same futures, and over separate ones. */
export function FuturesChart({ opening }: { opening: Futures }) {
  const { value, run, busy, note } = useFigure("futures", opening);
  const [index, setIndex] = useState(COUNTS.indexOf(opening.n));
  const n = COUNTS[index] ?? 64;
  const differences = value.aid[1].map((a, i) => a - (value.aid[0][i] ?? 0));
  const [first, second] = value.plans;
  const bars = [
    ["Same futures for both plans", value.difference, value.shared, "var(--color-ink)"],
    ["Separate futures for each", value.separate_difference, value.separate, "var(--color-policy)"],
  ] as const;
  const reach = 1.08 * Math.max(...bars.flatMap(([, , ci]) => ci.map(Math.abs)), ...differences.map(Math.abs), 0.5);
  const step = [0.25, 0.5, 1, 2, 5].find((s) => reach / s <= 4) ?? 10;
  const ticks = [-3, -2, -1, 0, 1, 2, 3].map((i) => i * step).filter((v) => Math.abs(v) < reach);
  return (
    <Figure
      number={4}
      title="Two plans, the same luck"
      note={note}
      caption={
        <>
          The question the machine raised at <span className="figure">{clock(value.t)}</span> in Figure 1. Each small
          mark is one future: the aid of {second?.name} minus the aid of {first?.name}. Bars are{" "}
          <span className="figure">95 %</span> intervals of the average.
        </>
      }
    >
      <Wide>
        {(width) => {
          const x = (v: number) => width / 2 + (v / reach) * (width / 2);
          const inside = (v: number) => Math.max(0, Math.min(width, x(v)));
          return (
            <svg width={width} height={214} role="img" aria-label="Difference between two plans, future by future">
              {ticks.map((v) => (
                <g key={v}>
                  <line
                    x1={x(v)}
                    x2={x(v)}
                    y1={0}
                    y2={194}
                    stroke={v === 0 ? "var(--color-ink-3)" : "var(--color-rule)"}
                  />
                  <text x={x(v)} y={210} fontSize={12} className="figure" textAnchor="middle" fill="var(--color-ink-3)">
                    {v === 0 ? "0" : signed(v).replace(/\.?0+$/, "")}
                  </text>
                </g>
              ))}
              {differences.map((d, i) => (
                <rect key={i} x={x(d) - 1} y={4 + ((i * 37) % 64)} width={3} height={10} fill="var(--color-ink-2)" />
              ))}
              {bars.map(([name, mean, [low, high], colour], i) => (
                <g key={name}>
                  <text x={0} y={102 + 48 * i} fontSize={12} fill="var(--color-ink-2)">
                    {name}{" "}
                    <tspan className="figure" fill="var(--color-ink)">
                      {signed(mean)} [{signed(low)}, {signed(high)}]
                    </tspan>
                  </text>
                  <line
                    x1={inside(low)}
                    x2={inside(high)}
                    y1={118 + 48 * i}
                    y2={118 + 48 * i}
                    stroke={colour}
                    strokeWidth={3}
                  />
                  <rect x={x(mean) - 4} y={114 + 48 * i} width={8} height={8} fill={colour} />
                </g>
              ))}
            </svg>
          );
        }}
      </Wide>
      <p className="mt-2 text-sm">
        Risk of losing an agent: <span className="figure">{percent(value.loss[0])}</span> with {first?.name},{" "}
        <span className="figure">{percent(value.loss[1])}</span> with {second?.name}.
      </p>
      <div className="mt-3 flex flex-wrap items-end gap-4">
        <Slider
          label="Futures"
          value={index}
          shown={String(n)}
          min={0}
          max={COUNTS.length - 1}
          onChange={(next) => {
            setIndex(next);
            run(COUNTS[next] ?? 64, value.seed);
          }}
        />
        <button type="button" className="button" disabled={busy} onClick={() => run(n, value.seed + 1)}>
          Draw other futures
        </button>
      </div>
    </Figure>
  );
}
