import type { Comparison } from "../lib/evidence";
import { signed } from "../lib/format";

const W = 760;
const ROW = 22;
const PAD = { left: 200, right: 170, top: 6, bottom: 34 };
const STEPS = [0.25, 0.5, 1, 2, 5];

export interface ComparisonGroup {
  name: string;
  rows: Comparison[];
}

/** Mean paired difference with its 95 % interval, one row per comparison. Right of zero, SAMANVAY is ahead. */
export function EvidenceChart({ groups, label }: { groups: ComparisonGroup[]; label: string }) {
  const all = groups.flatMap((g) => g.rows);
  const low = Math.min(0, ...all.map((r) => r.low));
  const high = Math.max(0.5, ...all.map((r) => r.high));
  const span = high - low;
  const from = low - 0.04 * span;
  const to = high + 0.04 * span;
  const x = (v: number) => PAD.left + ((v - from) / (to - from)) * (W - PAD.left - PAD.right);
  const step = STEPS.find((s) => span / s <= 8) ?? 10;
  const ticks: number[] = [];
  for (let v = Math.ceil(from / step) * step; v <= to; v += step) ticks.push(v);
  const height = PAD.top + groups.reduce((sum, g) => sum + ROW * (g.rows.length + 1), 0) + PAD.bottom;
  let y = PAD.top;
  return (
    <svg viewBox={`0 0 ${W} ${height}`} className="w-full max-w-[900px]" role="img" aria-label={label}>
      <g stroke="var(--color-rule)">
        {ticks.map((v) => (
          <line key={v} x1={x(v)} x2={x(v)} y1={PAD.top} y2={height - PAD.bottom} />
        ))}
      </g>
      <line x1={x(0)} x2={x(0)} y1={PAD.top} y2={height - PAD.bottom} stroke="var(--color-ink-3)" />
      {groups.map((group) => {
        const top = y;
        y += ROW * (group.rows.length + 1);
        return (
          <g key={group.name} fontSize={12}>
            <text x={0} y={top + 15} fill="var(--color-ink)" fontWeight={500}>
              {group.name}
            </text>
            {group.rows.map((row, i) => {
              const cy = top + ROW * (i + 1) + ROW / 2;
              const clear = row.low > 0 || row.high < 0;
              const colour = row.high < 0 ? "var(--color-safety)" : clear ? "var(--color-ink)" : "var(--color-ink-3)";
              return (
                <g key={row.planner}>
                  <text x={12} y={cy + 4} fill="var(--color-ink-2)">
                    {row.name}
                  </text>
                  <g stroke={colour} strokeWidth={2}>
                    <line
                      x1={x(row.low)}
                      x2={x(row.high)}
                      y1={cy}
                      y2={cy}
                      className="draws"
                      style={{ animationDelay: `${35 * i}ms` }}
                    />
                  </g>
                  <rect x={x(row.mean) - 4} y={cy - 4} width={8} height={8} fill={colour} />
                  <text className="figure" x={W} y={cy + 4} textAnchor="end" fill="var(--color-ink-2)">
                    {signed(row.mean)} [{signed(row.low)}, {signed(row.high)}]
                  </text>
                </g>
              );
            })}
          </g>
        );
      })}
      <g className="figure" fontSize={12} fill="var(--color-ink-3)">
        {ticks.map((v) => (
          <text key={v} x={x(v)} y={height - PAD.bottom + 14} textAnchor="middle">
            {v === 0 ? "0" : signed(v).replace(/\.?0+$/, "")}
          </text>
        ))}
      </g>
      <text x={x(0)} y={height - 4} fontSize={12} fill="var(--color-ink-3)" textAnchor="middle">
        Aid per mission, SAMANVAY minus the other planner
      </text>
    </svg>
  );
}
