import { useState } from "react";
import { percent } from "../lib/format";
import { Choice, Figure } from "./Figure";
import type { Search } from "./openings";
import { useFigure } from "./python";

const share = (p: number) => (p < 0.0995 ? `${(100 * p).toFixed(1)}\u00a0%` : percent(p));

/** Look at the cells of a small patch and watch what the planner believes. */
export function SearchFigure({ opening }: { opening: Search }) {
  const { value, run, note } = useFigure("search", opening);
  const [looks, setLooks] = useState<number[][]>([]);
  const [pass, setPass] = useState<"high" | "low">("high");
  const [truth, setTruth] = useState(false);
  const change = (next: number[][]) => {
    setLooks(next);
    run(next);
  };
  const last = value.looks.at(-1);
  const [detects, invents] = value[pass];
  return (
    <Figure
      number={2}
      title="What a look is worth"
      note={note}
      caption={
        <>
          Every cell starts at <span className="figure">2 %</span>. A cell above{" "}
          <span className="figure">{percent(value.threshold)}</span> gets an amber outline: the planner would send
          someone to check it. Two cells hold a survivor. One other cell is set up to give a false alarm on its first
          look, so that you can find one without waiting for bad luck.
        </>
      }
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <Choice
          label="How the scout flies"
          value={pass}
          onChange={setPass}
          options={[
            ["high", "High pass"],
            ["low", "Low pass"],
          ]}
        />
        <p className="text-xs text-ink-2">
          Sees a survivor <span className="figure">{percent(detects)}</span> of the time, invents one in{" "}
          <span className="figure">{(100 * invents).toFixed(1)}&nbsp;%</span> of empty cells
        </p>
      </div>
      <div className="mt-2 grid grid-cols-8 gap-px border border-rule bg-rule">
        {value.grid.flatMap((row, y) =>
          row.map((p, x) => {
            const here = truth && value.survivors.some(([sx, sy]) => sx === x && sy === y);
            const seen = value.looks.some((l) => l.x === x && l.y === y);
            return (
              <button
                key={`${x}-${y}`}
                type="button"
                aria-label={`Look at column ${x + 1}, row ${y + 1}. Now ${share(p)}${here ? ", a survivor is here" : ""}`}
                className={`figure relative h-11 text-xs hover:bg-surface-raised ${
                  p >= value.threshold ? "bg-surface-raised text-ink" : "bg-surface"
                } ${seen ? "text-ink" : "text-ink-3"}`}
                style={p >= value.threshold ? { outline: "1px solid var(--color-attention)", outlineOffset: -2 } : {}}
                onClick={() => change([...looks, [x, y, pass === "low" ? 1 : 0]])}
              >
                {(100 * p).toFixed(p < 0.0995 ? 1 : 0)}
                {here && <span className="absolute left-1 top-1 h-2 w-2 bg-attention" />}
              </button>
            );
          }),
        )}
      </div>
      <p className="mt-2 min-h-[40px] text-sm" aria-live="polite">
        {last ? (
          <>
            {last.low ? "Low" : "High"} pass, {last.seen ? "something seen" : "nothing seen"}. The chance of a survivor
            in that cell goes from <span className="figure">{share(last.before)}</span> to{" "}
            <span className="figure">{share(last.after)}</span>.
          </>
        ) : (
          "Choose a cell to fly over it. The numbers are chances in per cent."
        )}
      </p>
      <div className="mt-2 flex flex-wrap items-center gap-3">
        <button type="button" className="button" disabled={looks.length === 0} onClick={() => change([])}>
          Start over
        </button>
        <label className="flex items-center gap-2 text-xs text-ink-2">
          <input type="checkbox" checked={truth} onChange={(e) => setTruth(e.target.checked)} />
          Show the survivors, which the planner never sees
        </label>
      </div>
    </Figure>
  );
}
