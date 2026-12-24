import { useEffect, useState } from "react";
import type { PlannerResult, Report } from "../types";
import type { Transport } from "../lib/transport";
import { TAG_COLOUR, agentName, clock, plain, unbroken } from "../lib/format";
import { TimeOnce } from "./TimeOnce";
import { RescueChart } from "./RescueChart";
import { ResultsView } from "./ResultsView";

type Loaded = { report: Report } | { failure: string } | null;

const at = (t: number | null) => (t === null ? <span className="font-sans text-ink-3">never</span> : clock(t));

interface ReviewStageProps {
  transport: Transport;
  ended: boolean;
  evaluation: boolean; // Open on the evaluation, also when a mission has ended
}

/** What happened in this mission, and what all the evaluated missions say. */
export function ReviewStage({ transport, ended, evaluation }: ReviewStageProps) {
  const [page, setPage] = useState<"mission" | "evaluation">(ended && !evaluation ? "mission" : "evaluation");
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <nav aria-label="Review" className="flex h-12 shrink-0 items-center gap-1 border-b border-rule bg-surface px-4">
        <button
          type="button"
          disabled={!ended}
          title={ended ? undefined : "Opens when a mission has ended"}
          aria-current={page === "mission" ? "page" : undefined}
          className={`text-button ${page === "mission" ? "is-on" : ""}`}
          onClick={() => setPage("mission")}
        >
          This mission
        </button>
        <button
          type="button"
          aria-current={page === "evaluation" ? "page" : undefined}
          className={`text-button ${page === "evaluation" ? "is-on" : ""}`}
          onClick={() => setPage("evaluation")}
        >
          Evaluation
        </button>
        <a href="/case-study/" className="text-button ml-auto underline underline-offset-4">
          How it works
        </a>
      </nav>
      {page === "mission" ? (
        <Debrief transport={transport} />
      ) : (
        <main className="min-h-0 flex-1 overflow-y-auto p-6">
          <ResultsView />
        </main>
      )}
    </div>
  );
}

const COLUMNS: { name: string; value: (r: PlannerResult) => string }[] = [
  { name: "Survivors aided", value: (r) => `${r.aided} of ${r.survivors}` },
  { name: "Aid", value: (r) => r.aid.toFixed(2) },
  { name: "Agents out", value: (r) => String(r.agents_out) },
  { name: "Done twice", value: (r) => String(r.duplicate_tasks) },
  { name: "Questions", value: (r) => String(r.questions) },
];

async function saveLog(transport: Transport, name: string) {
  const url = URL.createObjectURL(await transport.log());
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  URL.revokeObjectURL(url);
}

/** The debrief. The truth may be told once a mission is over. */
function Debrief({ transport }: { transport: Transport }) {
  const [loaded, setLoaded] = useState<Loaded>(null);
  useEffect(() => {
    let left = false;
    transport
      .report()
      .then((report) => !left && setLoaded({ report }))
      .catch((error: Error) => !left && setLoaded({ failure: error.message }));
    return () => {
      left = true;
    };
  }, [transport]);

  if (loaded === null) return <main className="flex-1 p-6 text-sm text-ink-3">Reading the debrief</main>;
  if ("failure" in loaded) {
    return <main className="flex-1 p-6 text-sm text-safety">The debrief could not be read: {loaded.failure}.</main>;
  }
  const { report } = loaded;
  const { result, rival } = report;
  const found = report.survivors.filter((s) => s.detected_t !== null).length;
  const lost = report.agents.filter((a) => a.status === "lost" || a.status === "failed");

  return (
    <main className="flex min-h-0 flex-1">
      <section className="w-[46%] overflow-y-auto border-r border-rule p-6">
        <h2 className="text-3xl font-semibold">
          <span className="figure">{result.aided}</span> of <span className="figure">{report.survivors.length}</span>{" "}
          survivors aided
        </h2>
        <p className="mt-3 text-base text-ink-2">
          {found} were found in {clock(report.duration_s)} of a planned {clock(report.planned_s)}. Aid achieved{" "}
          <span className="figure">{result.aid.toFixed(2)}</span>.{" "}
          {result.questions === 1 ? "1 question" : `${result.questions} questions`} went to the commander.{" "}
          {result.duplicate_tasks === 0 ? "No task was done twice." : `Tasks done twice: ${result.duplicate_tasks}.`}{" "}
          {lost.length === 0
            ? "Every agent came through."
            : `Out of action: ${lost.map((a) => agentName(a.id)).join(", ")}.`}
        </p>
        <p className="mt-1 text-xs text-ink-3">{report.objective}</p>

        {rival && (
          <>
            <h3 className="mb-1 mt-8 text-xl font-semibold">Against {rival.name}</h3>
            <table className="table w-full text-sm">
              <thead>
                <tr>
                  <th></th>
                  <th className="text-right">{result.name}</th>
                  <th className="text-right">{rival.name}</th>
                </tr>
              </thead>
              <tbody>
                {COLUMNS.map(({ name, value }) => (
                  <tr key={name}>
                    <td>{name}</td>
                    <td className="figure text-right">{value(result)}</td>
                    <td className="figure text-right">{value(rival)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="mt-1 text-xs text-ink-3">One mission is an example. The evaluation has the averages.</p>
          </>
        )}

        <h3 className="mb-1 mt-8 text-xl font-semibold">Rescues over time</h3>
        <RescueChart survivors={report.survivors} duration={report.duration_s} />

        <h3 className="mb-1 mt-8 text-xl font-semibold">Survivors</h3>
        <p className="mb-2 text-xs text-ink-3">The true positions, shown only now. The planner never had them.</p>
        <table className="table w-full text-sm">
          <thead>
            <tr>
              <th>Urgency</th>
              <th>Cell</th>
              <th className="text-right">Found</th>
              <th className="text-right">Aided</th>
              <th>By</th>
            </tr>
          </thead>
          <tbody>
            {report.survivors.map((s) => (
              <tr key={s.id}>
                <td>{s.urgency}</td>
                <td className="figure">{s.cell.join(", ")}</td>
                <td className="figure text-right">{at(s.detected_t)}</td>
                <td className="figure text-right">{at(s.aided_t)}</td>
                <td>{s.aided_by && agentName(s.aided_by)}</td>
              </tr>
            ))}
          </tbody>
        </table>

        <h3 className="mb-1 mt-8 text-xl font-semibold">Run log</h3>
        {report.log.saved ? (
          <>
            <ul className="space-y-1 text-sm">
              {report.log.checks.map((check) => (
                <li key={check.name}>
                  <span className={check.ok ? "text-fact" : "text-safety"}>{check.ok ? "Passed" : "Failed"}</span>{" "}
                  <span className="text-ink-2">
                    {check.name}: {check.detail}
                  </span>
                </li>
              ))}
            </ul>
            <button
              type="button"
              className="button mt-3"
              onClick={() => void saveLog(transport, report.log.file ?? "run.jsonl")}
            >
              Download the signed log
            </button>
            <p className="mt-2 text-xs text-ink-3">
              The signature shows the file has not changed since this machine wrote it. It does not show who ran the
              machine.
            </p>
          </>
        ) : (
          <p className="text-sm text-safety">The log could not be saved, so there is nothing to verify.</p>
        )}
      </section>
      <section className="flex min-w-0 flex-1 flex-col p-6 pr-0">
        <h3 className="mb-2 text-xl font-semibold">
          Decisions <span className="figure text-ink-3">{report.decisions.length}</span>
        </h3>
        <ol tabIndex={0} aria-label="Decisions" className="min-h-0 flex-1 overflow-y-auto border-t border-rule pr-6">
          {report.decisions.map((d, i) => (
            <li
              key={d.id}
              className={`grid grid-cols-[56px_1fr] gap-2 py-2.5 text-sm ${
                i > 0 && clock(d.t) !== clock(report.decisions[i - 1]?.t ?? 0) ? "border-t border-rule" : ""
              }`}
            >
              <TimeOnce t={d.t} before={report.decisions[i - 1]?.t} />
              <span>
                {unbroken(d.explanation)}
                <span className="block text-xs text-ink-3">
                  <span className={TAG_COLOUR[d.classification]}>{d.classification.toLowerCase()}</span>,{" "}
                  {plain(d.kind)},{" "}
                  <span className="code" title={`SHA-256 ${d.hash}`}>
                    {d.hash.slice(0, 8)}
                  </span>
                </span>
              </span>
            </li>
          ))}
        </ol>
      </section>
    </main>
  );
}
