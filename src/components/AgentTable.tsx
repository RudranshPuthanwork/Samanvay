import type { AgentState, Frame, RosterRow } from "../types";
import { agentName, clock, percent, taskLabel, agentInk } from "../lib/format";

const STATUS: Record<AgentState["status"], string> = {
  idle: "idle",
  executing: "working",
  holding: "holding",
  rtb: "returning",
  charging: "on the pad",
  unknown: "out of contact",
  lost: "lost",
  failed: "failed",
};

function workOf(agent: AgentState, row: RosterRow | undefined): string {
  const task = agent.queue[0];
  if (!task) return row?.symbol === "relay" && agent.status === "executing" ? "relaying" : STATUS[agent.status];
  const more = agent.queue.length > 1 ? `, ${agent.queue.length - 1} more` : "";
  return `${STATUS[agent.status]}: ${taskLabel(task)}${more}`;
}

interface AgentTableProps {
  frame: Frame;
  roster: RosterRow[];
  selected: string | null;
  onSelect: (id: string | null) => void;
}

export function AgentTable({ frame, roster, selected, onSelect }: AgentTableProps) {
  const agents = Object.values(frame.agents);
  const out = agents.filter((a) => a.status === "lost" || a.status === "failed").length;
  const silent = agents.filter((a) => !a.connected).length - out;
  return (
    <section aria-labelledby="agents-title" className="border-b border-rule">
      <div className="panel-head">
        <h2 id="agents-title">Agents</h2>
        <span className="text-sm font-normal text-ink-2">
          <span className="figure">{agents.length - out - Math.max(0, silent)}</span> in contact
          {silent > 0 && (
            <span className="text-attention">
              , <span className="figure">{silent}</span> silent
            </span>
          )}
          {out > 0 && (
            <span className="text-safety">
              , <span className="figure">{out}</span> out of action
            </span>
          )}
        </span>
      </div>
      <ul>
        {agents.map((agent) => {
          const row = roster.find((r) => r.agent_id === agent.id);
          const gone = agent.status === "lost" || agent.status === "failed";
          const low = agent.battery <= agent.reserve_required + 0.05;
          const lease = agent.lease ? agent.lease.expires_t - frame.t : null;
          return (
            <li key={agent.id}>
              <button
                type="button"
                aria-pressed={selected === agent.id}
                title={row?.name}
                onClick={() => onSelect(selected === agent.id ? null : agent.id)}
                className={`grid min-h-[50px] py-1 w-full grid-cols-[72px_1fr_72px_52px] items-center gap-3 border-t border-rule px-4 text-left text-sm ${
                  selected === agent.id ? "bg-surface-raised" : "hover:bg-surface-raised"
                }`}
              >
                <span className="figure text-base font-semibold" style={{ color: agentInk(agent.id) }}>
                  {agentName(agent.id)}
                </span>
                <span className={gone ? "text-safety" : "text-ink-2"}>
                  {workOf(agent, row)}
                  {!agent.connected && !gone && (
                    <span className="block text-xs text-attention">
                      last heard <span className="figure">{clock(agent.last_heard_t)}</span>
                      {lease !== null && (
                        <>
                          , {lease > 0 ? "task held " : "lease run out "}
                          {lease > 0 && <span className="figure">{clock(lease)}</span>}
                        </>
                      )}
                    </span>
                  )}
                </span>
                <span
                  className="relative h-3 bg-rule"
                  title={`Reserve to get home ${percent(agent.reserve_required)}`}
                  aria-hidden="true"
                >
                  <span
                    className={`absolute inset-y-0 left-0 ${low ? "bg-safety" : "bg-ink-2"}`}
                    style={{ width: `${100 * agent.battery}%` }}
                  />
                  <span
                    className="absolute -inset-y-1 w-0.5 bg-attention"
                    style={{ left: `${Math.min(100, 100 * agent.reserve_required)}%` }}
                  />
                </span>
                <span className={`figure text-right text-base font-medium ${low ? "text-safety" : ""}`}>
                  {percent(agent.battery)}
                </span>
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
