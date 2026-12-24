import type { Forecast, ForecastCandidate } from "../types";
import { TAG_COLOUR, percent, planName } from "../lib/format";

const WIDTH = 300;
const ROW = 40;
const MARGIN = 0.04; // Free space either side of the axis, as a share of it
const BINS = 24;

const REASONS: Record<string, string> = {
  no_credible_gain: "No other plan is credibly better, so the current one stays.",
  trade_off: "More aid costs more risk here. That is a judgement, so it goes to the commander.",
  mission_at_risk: "Every good plan is likely to lose a rescue. The commander decides.",
};

function reasonText(forecast: Forecast): string {
  const known = REASONS[forecast.reason];
  if (known) return known;
  const name = planName(forecast.recommended).toLowerCase();
  return forecast.classification === "POLICY"
    ? `The commander's standing policy picks the ${name}.`
    : `The ${name} is at least as good on aid and risk, and credibly better on one.`;
}

type Axis = [number, number];

/** Counts of rollouts per bin, drawn as a flat step outline. */
function histogram(samples: number[], [low, high]: Axis): string {
  const counts = new Array<number>(BINS).fill(0);
  for (const value of samples) {
    const bin = Math.max(0, Math.min(BINS - 1, Math.floor(((value - low) / (high - low)) * BINS)));
    counts[bin] = (counts[bin] ?? 0) + 1;
  }
  const peak = Math.max(...counts, 1);
  const step = WIDTH / BINS;
  const points = counts.map((n, i) => {
    const y = ROW - 10 - (n / peak) * (ROW - 16);
    return `L${i * step},${y} L${(i + 1) * step},${y}`;
  });
  return `M0,${ROW - 10} ${points.join(" ")} L${WIDTH},${ROW - 10} Z`;
}

function Row({ plan, axis, chosen }: { plan: ForecastCandidate; axis: Axis; chosen: boolean }) {
  const [low, high] = axis;
  const x = (value: number) => ((Math.min(value, high) - low) / (high - low)) * WIDTH;
  return (
    <li className={`px-4 py-2 ${chosen ? "bg-surface-raised" : ""}`} title={plan.summary}>
      <div className="flex items-baseline justify-between gap-2 text-sm">
        <span className={chosen ? "font-semibold text-ink" : "text-ink-2"}>
          {planName(plan.plan_id)}
          {chosen && " (in use)"}
        </span>
        <span className="whitespace-nowrap text-xs text-ink-3">
          aid <span className="figure text-base font-medium text-ink">{plan.esa_mean.toFixed(2)}</span>, agent loss{" "}
          <span className="figure text-ink-2">{percent(plan.p_agent_loss)}</span>, rescue failure{" "}
          <span className="figure text-ink-2">{percent(plan.p_p1_fail)}</span>
        </span>
      </div>
      <svg
        viewBox={`0 0 ${WIDTH} ${ROW}`}
        preserveAspectRatio="none"
        className="mt-1 h-[34px] w-full"
        role="img"
        aria-label={`${planName(plan.plan_id)}: mean ${plan.esa_mean.toFixed(2)}, 95 % interval ${plan.esa_ci95[0].toFixed(2)} to ${plan.esa_ci95[1].toFixed(2)}`}
      >
        <path
          className="shifts"
          style={{ d: `path("${histogram(plan.esa_samples, axis)}")` }}
          d={histogram(plan.esa_samples, axis)}
          fill={chosen ? "var(--color-policy)" : "var(--color-rule-strong)"}
        />
        <g stroke="var(--color-ink)" strokeWidth={1} vectorEffect="non-scaling-stroke">
          <line x1={x(plan.esa_ci95[0])} x2={x(plan.esa_ci95[1])} y1={ROW - 5} y2={ROW - 5} />
          <line x1={x(plan.esa_ci95[0])} x2={x(plan.esa_ci95[0])} y1={ROW - 8} y2={ROW - 2} />
          <line x1={x(plan.esa_ci95[1])} x2={x(plan.esa_ci95[1])} y1={ROW - 8} y2={ROW - 2} />
          <line x1={x(plan.esa_mean)} x2={x(plan.esa_mean)} y1={2} y2={ROW - 5} />
        </g>
      </svg>
    </li>
  );
}

/** Spread of simulated futures for each candidate plan, on one shared axis. */
export function ForesightChart({ forecast }: { forecast: Forecast | null }) {
  if (!forecast) {
    return (
      <section className="border-b border-rule">
        <div className="panel-head">
          <h2>Foresight</h2>
        </div>
        <p className="px-4 pb-4 text-sm text-ink-3">Awaiting the first forecast</p>
      </section>
    );
  }
  const samples = forecast.candidates.flatMap((c) => c.esa_samples);
  const [least, most] = [Math.min(...samples), Math.max(...samples)];
  const spare = MARGIN * Math.max(0.5, most - least);
  const axis: Axis = [Math.max(0, least - spare), most + spare];
  const chosen = forecast.recommended || "P-current";
  return (
    <section aria-labelledby="foresight-title" className="border-b border-rule">
      <div className="panel-head">
        <h2 id="foresight-title">
          Foresight{" "}
          <span className={`text-xs font-normal ${TAG_COLOUR[forecast.classification]}`}>
            {forecast.classification.toLowerCase()}
          </span>
        </h2>
        <span className="text-xs font-normal text-ink-3">
          <span className="figure">{forecast.n_rollouts}</span> shared futures,{" "}
          <span className="figure">{(forecast.horizon_s / 60).toFixed(0)}</span> min ahead
        </span>
      </div>
      <ul>
        {forecast.candidates.map((plan) => (
          <Row key={plan.plan_id} plan={plan} axis={axis} chosen={plan.plan_id === chosen} />
        ))}
      </ul>
      <p className="px-4 pb-3 pt-1 text-sm text-ink-2">
        {reasonText(forecast)}{" "}
        <span className="block text-xs text-ink-3">
          Axis: expected aid, <span className="figure">{axis[0].toFixed(1)}</span> to{" "}
          <span className="figure">{axis[1].toFixed(1)}</span>. Whisker: 95 % interval of the mean.
        </span>
      </p>
    </section>
  );
}
