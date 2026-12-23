import { useState } from "react";
import { clock } from "../lib/format";
import { Figure, Slider, Wide } from "./Figure";
import type { LeaseStory } from "./openings";
import { useFigure } from "./python";

const STORY: Record<string, string> = {
  assigned: "The rover takes the rescue. While it can be heard, its lease is renewed every second.",
  silent: "Contact is lost. The lease is frozen where it stands.",
  resumed: "Contact returns with the lease still running. Nothing changes.",
  resumed_late: "Contact returns, but the rescue is no longer the rover's. It gets a new plan.",
  released: "The lease runs out in silence. The rescue is open for others again.",
  done: "The rover reports the rescue as done.",
  done_silent: "The rover finishes the rescue. Nobody can hear it say so.",
  reconciled: "Contact returns. The rover reports the rescue done, and nobody else was sent.",
  reconciled_late: "Contact returns. The rescue was already done, so whoever was sent after it is called back.",
};

/** What the planner does with the work of an agent it cannot hear. */
export function LeaseChart({ opening }: { opening: LeaseStory }) {
  const { value, run, note } = useFigure("lease", opening);
  const [work, setWork] = useState(opening.work_s);
  const [at, setAt] = useState(opening.silent_at);
  const [length, setLength] = useState(opening.silent_s);
  const back = value.silent_at + value.silent_s;
  const end = Math.max(back, value.expiry, value.work_s) + 40;
  const heard = value.silent_at < value.work_s;
  const held = value.released ?? value.work_s;
  return (
    <Figure
      number={6}
      title="A promise with an end time"
      note={note}
      caption={
        <>
          One rover, one rescue. The lease lasts for the expected time, plus room for a rover that is slower than
          expected, plus <span className="figure">{value.margin} s</span>.{" "}
          {heard && (
            <>
              A rover that hears nobody until <span className="figure">{clock(value.limit)}</span> turns back by itself.
            </>
          )}
        </>
      }
    >
      <Wide>
        {(width) => {
          const x = (t: number) => (t / end) * (width - 2) + 1;
          const lanes = [
            [
              "In contact",
              [
                [0, heard ? value.silent_at : end],
                [back, end],
              ],
              "var(--color-ink-2)",
            ],
            ["Working on the rescue", [[0, value.work_s]], "var(--color-fact)"],
            ["Nobody else may take it", [[0, held]], "var(--color-policy)"],
          ] as const;
          return (
            <svg width={width} height={160} role="img" aria-label="Time line of contact, work and lease">
              {lanes.map(([name, spans, colour], i) => (
                <g key={name}>
                  <text x={0} y={14 + i * 42} fontSize={12} fill="var(--color-ink-2)">
                    {name}
                  </text>
                  {spans.map(([from, to], k) =>
                    to > from && (k === 0 || heard) ? (
                      <rect key={k} x={x(from)} y={20 + i * 42} width={x(to) - x(from)} height={10} fill={colour} />
                    ) : null,
                  )}
                </g>
              ))}
              {heard && (
                <g>
                  <line x1={x(value.expiry)} x2={x(value.expiry)} y1={88} y2={136} stroke="var(--color-attention)" />
                  <text
                    x={x(value.expiry) + (x(value.expiry) > width - 130 ? -5 : 5)}
                    y={132}
                    fontSize={12}
                    fill="var(--color-attention)"
                    textAnchor={x(value.expiry) > width - 130 ? "end" : "start"}
                  >
                    lease ends {clock(value.expiry)}
                  </text>
                </g>
              )}
              <g className="figure" fontSize={12} fill="var(--color-ink-3)">
                <text x={0} y={154}>
                  00:00
                </text>
                <text x={width} y={154} textAnchor="end">
                  {clock(end)}
                </text>
              </g>
            </svg>
          );
        }}
      </Wide>
      <ol className="mt-1 min-h-[120px] text-sm" aria-live="polite">
        {value.rows.map((r) => (
          <li key={`${r.t}-${r.kind}`} className="flex gap-3 py-0.5">
            <span className="figure text-ink-3">{clock(r.t)}</span>
            <span>{STORY[r.kind]}</span>
          </li>
        ))}
      </ol>
      <div className="mt-2 flex flex-wrap gap-4">
        <Slider
          label="The rescue takes"
          value={work}
          shown={`${work} s`}
          min={30}
          max={300}
          step={10}
          onChange={(v) => {
            setWork(v);
            run(v, at, length);
          }}
        />
        <Slider
          label="Contact is lost at"
          value={at}
          shown={`${at} s`}
          min={10}
          max={300}
          step={10}
          onChange={(v) => {
            setAt(v);
            run(work, v, length);
          }}
        />
        <Slider
          label="For"
          value={length}
          shown={`${length} s`}
          min={10}
          max={400}
          step={10}
          onChange={(v) => {
            setLength(v);
            run(work, at, v);
          }}
        />
      </div>
    </Figure>
  );
}
