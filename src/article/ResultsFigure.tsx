import { useState } from "react";
import { EvidenceChart } from "../components/EvidenceChart";
import type { Evidence } from "../lib/evidence";
import { percent } from "../lib/format";
import { Choice, Figure } from "./Figure";

/** The held-out missions, one disaster at a time. */
export function ResultsFigure({ evidence }: { evidence: Evidence }) {
  const families = evidence.families;
  const [picked, setPicked] = useState(families[0]?.id ?? "");
  const family = families.find((f) => f.id === picked) ?? families[0];
  if (!family) return null;
  return (
    <Figure
      number={8}
      title="Against four other planners"
      note={`Evaluation at commit ${evidence.commit.slice(0, 10)}`}
      caption={
        <>
          Pairs of missions with the same disaster, the same events and the same sensor draws. The square is the average
          difference in aid, the bar its <span className="figure">95 %</span> interval. A grey bar crosses zero. The
          rows of the table are averages per mission.
        </>
      }
    >
      <Choice label="Disaster" value={family.id} onChange={setPicked} options={families.map((f) => [f.id, f.name])} />
      <div className="mt-3 overflow-x-auto" tabIndex={0} role="group" aria-label="Chart, scrolls sideways">
        <div className="min-w-[620px]">
          <EvidenceChart
            label={`Paired differences in aid, ${family.name}. The table below holds the averages.`}
            groups={[{ name: family.name, rows: family.against }]}
          />
        </div>
      </div>
      <div className="mt-3 overflow-x-auto" tabIndex={0} role="group" aria-label="Table, scrolls sideways">
        <table className="table w-full min-w-[520px] text-xs">
          <thead>
            <tr>
              <th>Planner</th>
              <th className="text-right">Aid</th>
              <th className="text-right">Survivors aided</th>
              <th className="text-right">Rescues missed</th>
              <th className="text-right">Agents lost</th>
              <th className="text-right">Tasks moved</th>
            </tr>
          </thead>
          <tbody>
            {family.profiles.map((row) => (
              <tr key={row.planner} className={row.planner === "S" ? "font-medium" : ""}>
                <td>{row.name}</td>
                <td className="figure text-right">{row.esa.toFixed(2)}</td>
                <td className="figure text-right">{percent(row.aided_share)}</td>
                <td className="figure text-right">{row.rescues_failed.toFixed(2)}</td>
                <td className="figure text-right">{row.agents_lost.toFixed(2)}</td>
                <td className="figure text-right">{row.churn.toFixed(2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Figure>
  );
}
