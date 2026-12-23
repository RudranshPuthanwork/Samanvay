import { useState } from "react";
import { Choice, Figure, Wide } from "./Figure";
import type { Auction, Auctions } from "./openings";
import { useFigure } from "./python";

const INK = ["var(--color-policy)", "var(--color-attention)"];
const SPAN = 50;

/** Give out five rescues round by round, by regret or by the highest bid. */
export function AuctionChart({ opening, many }: { opening: Auction; many: Auctions }) {
  const { value, run, busy, note } = useFigure("auction", opening);
  const [order, setOrder] = useState<"regret" | "greedy">("regret");
  const [step, setStep] = useState(0);
  const given = value[order];
  const last = given.rounds.length - 1;
  const at = Math.min(step, last);
  const round = given.rounds[at];
  const agents = value.agents.map((a) => a.id);
  const owner = new Map(given.rounds.slice(0, at + 1).map((r) => [r.task, r.agent]));
  return (
    <Figure
      number={3}
      title="Who takes which rescue"
      note={note}
      caption={
        <>
          Two rovers, five rescues of random urgency, open ground. A bid is the aid a rover would add by taking the
          rescue. This opening set was picked because the two orders differ most in it. Over{" "}
          <span className="figure">{many.count}</span> random sets, regret order brought more aid in{" "}
          <span className="figure">{many.better}</span>, less in <span className="figure">{many.worse}</span> and the
          same in <span className="figure">{many.count - many.better - many.worse}</span>.
        </>
      }
    >
      <Choice
        label="Order"
        value={order}
        onChange={(next) => setOrder(next)}
        options={[
          ["regret", "Largest regret first"],
          ["greedy", "Highest bid first"],
        ]}
      />
      <div className="mt-2 grid gap-4 sm:grid-cols-2">
        <Wide>
          {(width) => {
            const size = Math.min(width, 320);
            const p = ([x, y]: [number, number]) => [(x / SPAN) * size, (y / SPAN) * size] as const;
            return (
              <svg width={size} height={size} role="img" aria-label="Map of rovers, rescues and routes">
                <rect width={size} height={size} fill="none" stroke="var(--color-rule)" />
                {at === last &&
                  agents.map((id, i) => (
                    <polyline
                      key={id}
                      points={(given.routes[id] ?? []).map((c) => p(c).join(",")).join(" ")}
                      fill="none"
                      stroke={INK[i]}
                      strokeWidth={1.5}
                    />
                  ))}
                {value.tasks.map((task) => {
                  const [x, y] = p(task.at);
                  const by = agents.indexOf(owner.get(task.id) ?? "");
                  const now = round?.task === task.id;
                  return (
                    <g key={task.id}>
                      <rect
                        x={x - 5}
                        y={y - 5}
                        width={10}
                        height={10}
                        fill={by < 0 ? "var(--color-ground)" : INK[by]}
                        stroke={now ? "var(--color-ink)" : "var(--color-ink-3)"}
                        strokeWidth={now ? 2 : 1}
                      />
                      <text x={x + 9} y={y + 4} fontSize={12} className="figure" fill="var(--color-ink)">
                        {task.id}
                      </text>
                    </g>
                  );
                })}
                {value.agents.map((agent, i) => {
                  const [x, y] = p(agent.at);
                  return (
                    <g key={agent.id}>
                      <path d={`M${x},${y - 7} L${x + 7},${y + 6} L${x - 7},${y + 6} Z`} fill={INK[i]} />
                      <text x={x + 10} y={y + 5} fontSize={12} className="figure" fill={INK[i]}>
                        {agent.id}
                      </text>
                    </g>
                  );
                })}
                <rect
                  x={(1 / SPAN) * size}
                  y={(1 / SPAN) * size}
                  width={8}
                  height={8}
                  stroke="var(--color-ink-2)"
                  fill="none"
                />
                <text x={(1 / SPAN) * size + 12} y={(1 / SPAN) * size + 9} fontSize={12} fill="var(--color-ink-3)">
                  base
                </text>
              </svg>
            );
          }}
        </Wide>
        <div>
          <table className="table w-full text-sm">
            <thead>
              <tr>
                <th>Rescue</th>
                {agents.map((id) => (
                  <th key={id} className="text-right">
                    Bid of {id}
                  </th>
                ))}
                <th className="text-right">Regret</th>
              </tr>
            </thead>
            <tbody>
              {round?.rows.map((row) => (
                <tr key={row.task} className={row.task === round.task ? "bg-surface-raised" : ""}>
                  <td className="figure !text-ink">{row.task}</td>
                  {agents.map((id) => (
                    <td key={id} className={`figure text-right ${id === row.best ? "!text-ink" : ""}`}>
                      {row.bids[id]?.toFixed(2) ?? "none"}
                    </td>
                  ))}
                  <td className="figure text-right">{row.regret?.toFixed(2) ?? "only one"}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {round && (
            <p className="mt-2 text-sm" aria-live="polite">
              Round <span className="figure">{at + 1}</span> of <span className="figure">{last + 1}</span>:{" "}
              <span className="figure">{round.task}</span> goes to <span className="figure">{round.agent}</span>.
            </p>
          )}
          <div className="mt-2 flex flex-wrap gap-2">
            <button type="button" className="button" disabled={at === 0} onClick={() => setStep(at - 1)}>
              Back
            </button>
            <button type="button" className="button" disabled={at === last} onClick={() => setStep(at + 1)}>
              Next round
            </button>
            <button
              type="button"
              className="button"
              disabled={busy}
              onClick={() => {
                setStep(0);
                run((value.seed + 1) % 1000);
              }}
            >
              Another set
            </button>
          </div>
        </div>
      </div>
      <p className="mt-3 text-sm">
        Aid of the whole plan: <span className="figure">{value.regret.value.toFixed(2)}</span> with regret,{" "}
        <span className="figure">{value.greedy.value.toFixed(2)}</span> with the highest bid first.
      </p>
    </Figure>
  );
}
