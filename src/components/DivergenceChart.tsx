import type { RacePoint } from "../lib/useConsole";
import { clock } from "../lib/format";

const W = 1200;
const H = 118;
const PAD = { left: 44, right: 250, top: 10, bottom: 20 };

interface DivergenceChartProps {
  race: RacePoint[];
  duration: number;
  names: { ours: string; theirs: string };
  marked: number | null;
  onPick: (t: number) => void;
}

/** Aid achieved by both planners over the mission, on one axis. The gap between the lines is the difference. */
export function DivergenceChart({ race, duration, names, marked, onPick }: DivergenceChartProps) {
  const last = race.at(-1);
  const top = Math.max(1, ...race.map((p) => Math.max(p.ours.aid, p.theirs.aid))) * 1.1;
  const x = (t: number) => PAD.left + (t / duration) * (W - PAD.left - PAD.right);
  const y = (aid: number) => H - PAD.bottom - (aid / top) * (H - PAD.top - PAD.bottom);
  const steps = (side: "ours" | "theirs") =>
    race.map((p, i) => (i === 0 ? `M${x(p.t)},${y(p[side].aid)}` : `H${x(p.t)}V${y(p[side].aid)}`)).join("");
  const pick = (e: React.MouseEvent<SVGSVGElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    const t = ((((e.clientX - box.left) / box.width) * W - PAD.left) / (W - PAD.left - PAD.right)) * duration;
    if (last) onPick(Math.round(Math.max(0, Math.min(last.t, t))));
  };
  // Two labels at the same height would cover each other.
  const [oursY, theirsY] = [y(last?.ours.aid ?? 0), y(last?.theirs.aid ?? 0)];
  const apart = Math.max(0, 16 - Math.abs(oursY - theirsY)) / 2;
  const down = oursY > theirsY ? 1 : -1;
  // The lower label stays above the time axis.
  const lift = Math.max(0, Math.max(oursY, theirsY) + apart + 8 - (H - PAD.bottom));
  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      className="w-full cursor-pointer"
      role="img"
      aria-label={`Aid achieved so far. ${names.ours}: ${(last?.ours.aid ?? 0).toFixed(2)}. ${names.theirs}: ${(last?.theirs.aid ?? 0).toFixed(2)}.`}
      onClick={pick}
    >
      <g stroke="var(--color-rule-strong)">
        <line x1={PAD.left} x2={W - PAD.right} y1={H - PAD.bottom} y2={H - PAD.bottom} />
        <line x1={PAD.left} x2={PAD.left} y1={PAD.top} y2={H - PAD.bottom} />
      </g>
      <g className="figure" fontSize={12} fill="var(--color-ink-3)">
        {[0, 0.25, 0.5, 0.75, 1].map((share) => (
          <text key={share} x={x(share * duration)} y={H - 5} textAnchor={share === 0 ? "start" : "middle"}>
            {clock(share * duration)}
          </text>
        ))}
        {[0, top / 1.1].map((v) => (
          <text key={v} x={PAD.left - 6} y={y(v) + 4} textAnchor="end">
            {v.toFixed(1)}
          </text>
        ))}
      </g>
      <path d={steps("theirs")} fill="none" stroke="var(--color-ink-3)" strokeWidth={2.5} strokeDasharray="6 3" />
      <path d={steps("ours")} fill="none" stroke="var(--color-accent)" strokeWidth={2.5} />
      {last && (
        <g fontSize={12}>
          <text x={x(last.t) + 8} y={oursY + 4 + down * apart - lift} fill="var(--color-accent)" fontWeight={600}>
            {names.ours} {last.ours.aid.toFixed(2)}
          </text>
          <text x={x(last.t) + 8} y={theirsY + 4 - down * apart - lift} fill="var(--color-ink-3)">
            {names.theirs} {last.theirs.aid.toFixed(2)}
          </text>
        </g>
      )}
      {marked !== null && (
        <line
          x1={x(marked)}
          x2={x(marked)}
          y1={PAD.top}
          y2={H - PAD.bottom}
          stroke="var(--color-ink)"
          strokeWidth={2}
        />
      )}
    </svg>
  );
}
