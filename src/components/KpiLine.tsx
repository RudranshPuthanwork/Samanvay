import type { KPIData } from "../types";
import { clock } from "../lib/format";
import { useCount } from "../lib/useCount";

const NONE = "none yet";

export function KpiLine({ kpis }: { kpis: KPIData }) {
  const expected = useCount(kpis.expected_aid ?? 0);
  const achieved = useCount(kpis.aid_achieved);
  const figures: { label: string; value: string; note?: string; alarm?: boolean; title: string }[] = [
    {
      label: "Expected aid",
      value: kpis.expected_aid === null ? NONE : expected.toFixed(2),
      note: `achieved ${achieved.toFixed(2)}`,
      title:
        "Aid already delivered plus the forecast mean for the plan in use. Earlier and more urgent aid counts more.",
    },
    { label: "Survivors aided", value: String(kpis.survivors_aided), title: "Confirmed by the agent that delivered" },
    {
      label: "Rescues at risk",
      value: `${kpis.p1_at_risk} of ${kpis.p1_open}`,
      alarm: kpis.p1_at_risk > 0,
      title: "Open rescues whose forecast failure risk is above the commander's floor",
    },
    {
      label: "Time to infeasibility",
      value: kpis.tti_s === null ? "none" : clock(kpis.tti_s),
      alarm: kpis.tti_s !== null && kpis.tti_s < 120,
      title: "Time left before the plan in use is forecast to lose a rescue",
    },
    {
      label: "Escalations",
      value: String(kpis.escalations),
      ...(kpis.escalations_per_hour === null ? {} : { note: `${kpis.escalations_per_hour.toFixed(1)} per hour` }),
      title: "Questions put to the commander. The hourly rate appears after ten minutes.",
    },
    {
      label: "Agents out of action",
      value: String(kpis.agents_lost),
      alarm: kpis.agents_lost > 0,
      title: "Lost or failed",
    },
  ];
  return (
    <dl className="grid h-[72px] shrink-0 grid-cols-6 divide-x divide-rule border-b border-rule bg-surface">
      {figures.map(({ label, value, note, alarm, title }) => {
        const wordy = value === NONE || value === "none";
        return (
          <div key={label} title={title} className="flex min-w-0 flex-col justify-center overflow-hidden px-4">
            <dt className="whitespace-nowrap text-xs text-ink-2">{label}</dt>
            <dd className="flex items-baseline gap-2 whitespace-nowrap">
              <span
                key={label === "Expected aid" ? label : value}
                className={
                  wordy
                    ? "text-xl leading-[36px] text-ink-3"
                    : `figure text-2xl font-semibold leading-[36px] ${label === "Expected aid" ? "" : "changed"} ${alarm ? "text-safety" : ""}`
                }
              >
                {value}
              </span>
              {note && <span className="figure text-xs text-ink-2">{note}</span>}
            </dd>
          </div>
        );
      })}
    </dl>
  );
}
