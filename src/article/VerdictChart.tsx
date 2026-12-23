import { useState } from "react";
import { percent } from "../lib/format";
import { Choice, Figure, Slider, Wide } from "./Figure";
import type { Verdict, Verdicts } from "./openings";
import { useFigure } from "./python";

const MEANING: Record<Verdict, [string, string, number]> = {
  ask: ["Ask the commander: each plan is credibly better on one count.", "var(--color-attention)", 0.45],
  fact_switch: ["Switch: the other plan is no worse on anything and better on something.", "var(--color-fact)", 0.45],
  fact_keep: ["Keep the current plan: nothing here is a credible improvement.", "var(--color-ink-3)", 0.12],
  policy_switch: ["Switch, by the commander's standing policy.", "var(--color-policy)", 0.5],
  policy_keep: ["Keep the current plan, by the commander's standing policy.", "var(--color-policy)", 0.2],
};
const H = 300;
const PAD = { left: 40, bottom: 38 };

/** Move the other plan around and see who gets to decide. */
export function VerdictChart({ opening }: { opening: Verdicts }) {
  const { value, run, note } = useFigure("verdicts", opening);
  const [row, setRow] = useState(12);
  const [column, setColumn] = useState(14);
  const verdict = value.map[row]?.[column] ?? "fact_keep";
  const kinds = [...new Set(value.map.flat())];
  const [aid, risk] = [value.aids[row] ?? 0, value.risks[column] ?? 0];
  return (
    <Figure
      number={5}
      title="Fact or value"
      note={note}
      caption={
        <>
          Two invented plans with <span className="figure">64</span> futures each, judged by the rule the planner uses.
          The outlined square is the plan in use. Drag the solid one, or use the sliders. The colours show the answer
          for every place it could be.
        </>
      }
    >
      <Choice
        label="Standing policy"
        value={value.rate === null ? "none" : "rate"}
        onChange={(next) => run(next === "none" ? null : 0.02)}
        options={[
          ["none", "No standing policy"],
          ["rate", "One point of risk is worth 0.02 aid"],
        ]}
      />
      <Wide>
        {(width) => {
          const [w, h] = [(width - PAD.left) / value.risks.length, (H - PAD.bottom) / value.aids.length];
          const x = (r: number) => PAD.left + (r * 64 + 0.5) * w;
          const y = (a: number) => H - PAD.bottom - ((a - (value.aids[0] ?? 0)) / 0.075 + 0.5) * h;
          const move = (event: React.PointerEvent<SVGSVGElement>) => {
            if (event.type === "pointermove" && event.buttons === 0) return;
            const box = event.currentTarget.getBoundingClientRect();
            const limit = (v: number, top: number) => Math.max(0, Math.min(top, v));
            setColumn(limit(Math.floor((event.clientX - box.left - PAD.left) / w), value.risks.length - 1));
            setRow(limit(Math.floor((H - PAD.bottom - (event.clientY - box.top)) / h), value.aids.length - 1));
          };
          return (
            <svg
              width={width}
              height={H}
              className="mt-2 cursor-pointer touch-pan-y"
              role="img"
              aria-label="Expected aid against risk, coloured by who decides"
              onPointerDown={move}
              onPointerMove={move}
            >
              {value.map.map((line, i) =>
                line.map((kind, j) => (
                  <rect
                    key={`${i}-${j}`}
                    x={PAD.left + j * w}
                    y={H - PAD.bottom - (i + 1) * h}
                    width={w}
                    height={h}
                    fill={MEANING[kind][1]}
                    fillOpacity={MEANING[kind][2]}
                    shapeRendering="crispEdges"
                  />
                )),
              )}
              <rect
                x={x(value.current[1]) - 7}
                y={y(value.current[0]) - 7}
                width={14}
                height={14}
                fill="none"
                stroke="var(--color-ink)"
                strokeWidth={2}
              />
              <rect x={x(risk) - 6} y={y(aid) - 6} width={12} height={12} fill="var(--color-ink)" />
              <g className="figure" fontSize={12} fill="var(--color-ink-3)">
                {[0, 8, 16].map((j) => (
                  <text key={j} x={x(j / 64)} y={H - PAD.bottom + 15} textAnchor="middle">
                    {percent(j / 64)}
                  </text>
                ))}
                {[0, 8, 16].map((i) => (
                  <text key={i} x={PAD.left - 6} y={y(value.aids[i] ?? 0) + 4} textAnchor="end">
                    {(value.aids[i] ?? 0).toFixed(1)}
                  </text>
                ))}
              </g>
              <g fontSize={12} fill="var(--color-ink-3)">
                <text x={width} y={H - 4} textAnchor="end">
                  Risk of losing an agent
                </text>
                <text x={0} y={H - 4}>
                  Up: expected aid
                </text>
              </g>
            </svg>
          );
        }}
      </Wide>
      <p className="mt-2 min-h-[40px] text-sm font-medium" aria-live="polite">
        {MEANING[verdict][0]}
      </p>
      <div className="mt-2 flex flex-wrap gap-4">
        <Slider
          label="Aid of the other plan"
          value={row}
          shown={aid.toFixed(2)}
          min={0}
          max={value.aids.length - 1}
          onChange={setRow}
        />
        <Slider
          label="Its risk"
          value={column}
          shown={percent(risk)}
          min={0}
          max={value.risks.length - 1}
          onChange={setColumn}
        />
      </div>
      <ul className="mt-3 text-xs text-ink-2">
        {kinds.map((kind) => (
          <li key={kind} className="flex items-baseline gap-2">
            <span
              className="inline-block h-2.5 w-2.5 flex-none"
              style={{ backgroundColor: MEANING[kind][1], opacity: Math.min(1, 1.8 * MEANING[kind][2]) }}
            />
            {MEANING[kind][0]}
          </li>
        ))}
      </ul>
    </Figure>
  );
}
