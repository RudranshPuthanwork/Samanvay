import type { Comms } from "../types";
import { plain } from "../lib/format";

const SHOWN = 4;

export function CommsQueue({ comms }: { comms: Comms | null }) {
  const waiting = comms?.queue ?? [];
  return (
    <section aria-labelledby="comms-title" className="border-t border-rule">
      <div className="panel-head">
        <h2 id="comms-title">Base radio link</h2>
        <span className="text-xs font-normal text-ink-2">
          up to <span className="figure">{comms?.budget ?? 0}</span> messages a second, urgent first
        </span>
      </div>
      <p className="min-h-[44px] px-4 pb-3 text-xs text-ink-2">
        {comms === null
          ? "Awaiting mission"
          : `Delivered: ${comms.sent_this_tick.map((m) => `${m.sender} ${plain(m.type)}`).join(", ") || "none"}. Waiting: ${
              waiting
                .slice(0, SHOWN)
                .map((m) => `${m.sender} ${plain(m.type)} (${m.waited_s.toFixed(0)} s)`)
                .join(", ") || "none"
            }${waiting.length > SHOWN ? `, and ${waiting.length - SHOWN} more` : ""}.`}
      </p>
    </section>
  );
}
