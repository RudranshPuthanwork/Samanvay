import type { Report } from "../types";
import { clock } from "../lib/format";

const W = 640;
const ROW = 20;
const PAD = { left: 66, right: 14, top: 6, bottom: 24 };

/** One line for each survivor: grey until found, amber until helped, green afterwards. */
export function RescueChart({ survivors, duration }: { survivors: Report["survivors"]; duration: number }) {
  const rows = [...survivors].sort((a, b) => (a.detected_t ?? Infinity) - (b.detected_t ?? Infinity));
  const span = Math.max(duration, 1);
  const x = (t: number) => PAD.left + (Math.min(t, span) / span) * (W - PAD.left - PAD.right);
  const height = PAD.top + rows.length * ROW + PAD.bottom;
  const found = rows.filter((s) => s.detected_t !== null).length;
  const aided = rows.filter((s) => s.aided_t !== null).length;
  return (
    <>
      <p className="mb-2 text-xs text-ink-3">
        <span className="text-attention">Amber</span> is the wait between found and aided.{" "}
        <span className="text-fact">Green</span> is after the aid arrived. A thin line means not found yet.
      </p>
      <svg
        viewBox={`0 0 ${W} ${height}`}
        className="w-full"
        role="img"
        aria-label={`${found} of ${rows.length} survivors found and ${aided} aided. The table below has every time.`}
      >
        <g stroke="var(--color-rule)">
          {[0, 0.25, 0.5, 0.75, 1].map((share) => (
            <line key={share} x1={x(share * span)} x2={x(share * span)} y1={PAD.top} y2={height - PAD.bottom} />
          ))}
        </g>
        {rows.map((s, i) => {
          const y = PAD.top + i * ROW + ROW / 2;
          const seen = s.detected_t ?? span;
          const helped = s.aided_t ?? span;
          const late = { animationDelay: `${60 * i}ms` };
          return (
            <g key={s.id}>
              <text x={PAD.left - 8} y={y + 4} fontSize={12} textAnchor="end" fill="var(--color-ink-2)">
                {s.urgency}
              </text>
              <line
                x1={x(0)}
                x2={x(seen)}
                y1={y}
                y2={y}
                stroke="var(--color-rule-strong)"
                className="draws"
                style={late}
              />
              {s.detected_t !== null && (
                <rect
                  x={x(seen)}
                  y={y - 5}
                  width={Math.max(2, x(helped) - x(seen))}
                  height={10}
                  fill="var(--color-attention)"
                  className="draws"
                  style={{ animationDelay: `${60 * i + 250}ms` }}
                />
              )}
              {s.aided_t !== null && (
                <rect
                  x={x(helped)}
                  y={y - 5}
                  width={Math.max(2, x(span) - x(helped))}
                  height={10}
                  fill="var(--color-fact)"
                  className="draws"
                  style={{ animationDelay: `${60 * i + 500}ms` }}
                />
              )}
            </g>
          );
        })}
        <g className="figure" fontSize={12} fill="var(--color-ink-3)">
          {[0, 0.5, 1].map((share) => (
            <text
              key={share}
              x={x(share * span)}
              y={height - 6}
              textAnchor={share === 0 ? "start" : share === 1 ? "end" : "middle"}
            >
              {clock(share * span)}
            </text>
          ))}
        </g>
      </svg>
    </>
  );
}
