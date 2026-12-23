import type { PolicyConfig } from "../types";

/** Expected aid given up to avoid one percentage point of agent-loss risk. */
const POLICIES: { name: string; rate: number | null; meaning: string }[] = [
  { name: "Ask me", rate: null, meaning: "Every trade between aid and risk comes to you." },
  { name: "Cautious", rate: 0.05, meaning: "Gives up 0.05 expected aid to avoid 1 point of agent-loss risk." },
  { name: "Balanced", rate: 0.02, meaning: "Gives up 0.02 expected aid to avoid 1 point of agent-loss risk." },
  { name: "Aggressive", rate: 0.005, meaning: "Gives up 0.005 expected aid to avoid 1 point of agent-loss risk." },
];

interface PolicyControlProps {
  policy: PolicyConfig;
  onChange: (policy: PolicyConfig) => void;
  detailed?: boolean;
}

export function PolicyControl({ policy, onChange, detailed = false }: PolicyControlProps) {
  const current = POLICIES.find((p) => p.rate === policy.exchange_rate_agent_loss_vs_esa);
  return (
    <div className={detailed ? "" : "flex items-center gap-2"}>
      {!detailed && <span className="text-xs text-ink-3">Policy</span>}
      <div role="group" aria-label="Commander policy" className="flex gap-1">
        {POLICIES.map((p) => (
          <button
            key={p.name}
            type="button"
            title={p.meaning}
            aria-pressed={p === current}
            className={`text-button ${p === current ? "is-on" : ""}`}
            onClick={() => onChange({ ...policy, exchange_rate_agent_loss_vs_esa: p.rate })}
          >
            {p.name}
          </button>
        ))}
      </div>
      {detailed && (
        <p className="mt-2 text-sm text-ink-2">
          {current?.meaning} A plan likely to lose a rescue always comes to you, whatever the policy.
        </p>
      )}
    </div>
  );
}
