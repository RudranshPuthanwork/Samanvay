import type { EscalationOption } from "../types";

const W = 420;
const H = 200;
const PAD = { left: 44, right: 16, top: 14, bottom: 34 };

interface ParetoChartProps {
  options: EscalationOption[];
  selected: number;
  onSelect: (index: number) => void;
}

function ticks(low: number, high: number): number[] {
  return [0, 0.5, 1].map((share) => low + share * (high - low));
}

/** Where the number of each point goes: the first of four corners that no other point or number has taken. */
function numberPlaces(points: { cx: number; cy: number }[]): { x: number; y: number }[] {
  const taken: { x: number; y: number }[] = [];
  for (const { cx, cy } of points) {
    const corners = [
      { x: cx + 12, y: cy - 9 },
      { x: cx + 12, y: cy + 21 },
      { x: cx - 22, y: cy - 9 },
      { x: cx - 22, y: cy + 21 },
    ];
    const free = corners.find(
      (c) =>
        c.x > PAD.left - 4 &&
        taken.every((t) => Math.abs(t.x - c.x) > 12 || Math.abs(t.y - c.y) > 15) &&
        points.every((p) => Math.abs(p.cx - c.x - 5) > 11 || Math.abs(p.cy - c.y + 6) > 12),
    );
    taken.push(free ?? { x: cx + 12 + 14 * taken.length, y: cy - 9 });
  }
  return taken;
}

/** Each option as a point: right is riskier for the agents, up is more expected aid. */
export function ParetoChart({ options, selected, onSelect }: ParetoChartProps) {
  const risks = options.flatMap((o) => o.p_agent_loss_ci95);
  const aids = options.flatMap((o) => o.esa_ci95);
  const maxRisk = Math.min(1, Math.max(0.05, ...risks) * 1.1);
  const spread = Math.max(0.2, Math.max(...aids) - Math.min(...aids));
  const lowAid = Math.max(0, Math.min(...aids) - 0.15 * spread);
  const highAid = Math.max(...aids) + 0.15 * spread;
  const x = (risk: number) => PAD.left + (risk / maxRisk) * (W - PAD.left - PAD.right);
  const y = (aid: number) => H - PAD.bottom - ((aid - lowAid) / (highAid - lowAid)) * (H - PAD.top - PAD.bottom);
  const points = options.map((o) => ({ cx: x(o.p_agent_loss), cy: y(o.esa_mean) }));
  const numbers = numberPlaces(points);
  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      className="max-h-[21vh] w-full"
      role="img"
      aria-label="Expected aid against agent-loss risk"
    >
      <g stroke="var(--color-rule-strong)">
        <line x1={PAD.left} x2={W - PAD.right} y1={H - PAD.bottom} y2={H - PAD.bottom} />
        <line x1={PAD.left} x2={PAD.left} y1={PAD.top} y2={H - PAD.bottom} />
      </g>
      <g className="figure" fontSize={13} fill="var(--color-ink-2)">
        {ticks(0, maxRisk).map((v) => (
          <text key={v} x={x(v)} y={H - PAD.bottom + 14} textAnchor="middle">
            {(100 * v).toFixed(0)} %
          </text>
        ))}
        {ticks(lowAid, highAid).map((v) => (
          <text key={v} x={PAD.left - 8} y={y(v) + 4} textAnchor="end">
            {v.toFixed(1)}
          </text>
        ))}
      </g>
      <g fontSize={13} fill="var(--color-ink-3)">
        <text x={W - PAD.right} y={H - 4} textAnchor="end">
          Risk of losing an agent
        </text>
        <text x={PAD.left + 6} y={PAD.top + 2}>
          Expected aid
        </text>
      </g>
      {options.map((o, i) => {
        const colour = i === selected ? "var(--color-accent)" : "var(--color-ink-2)";
        const [cx, cy] = [x(o.p_agent_loss), y(o.esa_mean)];
        return (
          <g
            key={o.id}
            strokeWidth={2}
            stroke={colour}
            fill={colour}
            onClick={() => onSelect(i)}
            className="cursor-pointer transition-colors duration-200"
          >
            <line
              x1={x(o.p_agent_loss_ci95[0])}
              x2={x(Math.min(maxRisk, o.p_agent_loss_ci95[1]))}
              y1={cy}
              y2={cy}
              className="draws"
            />
            <line x1={cx} x2={cx} y1={y(o.esa_ci95[0])} y2={y(o.esa_ci95[1])} />
            <rect x={cx - 7} y={cy - 7} width={14} height={14} />
            <text x={numbers[i]?.x} y={numbers[i]?.y} stroke="none" fontSize={16} fontWeight={600} className="figure">
              {i + 1}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
