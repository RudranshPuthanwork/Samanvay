import { useEffect, useState } from "react";
import type { Report } from "../types";
import { TAG_COLOUR, agentName, clock, plain, unbroken } from "../lib/format";

type Loaded = { report: Report; evidence: string } | { failure: string } | null;

async function load(signal: AbortSignal): Promise<{ report: Report; evidence: string }> {
  const [report, evidence] = await Promise.all([fetch("/api/report", { signal }), fetch("/api/evidence", { signal })]);
  if (!report.ok || !evidence.ok) throw new Error(`the server answered ${report.ok ? evidence.status : report.status}`);
  return {
    report: (await report.json()) as Report,
    evidence: ((await evidence.json()) as { summary: string }).summary,
  };
}

const at = (t: number | null) => (t === null ? <span className="font-sans text-ink-3">never</span> : clock(t));

/** What happened, once the mission is over and the truth may be told. */
export function ReviewStage() {
  const [loaded, setLoaded] = useState<Loaded>(null);
  useEffect(() => {
    const stop = new AbortController();
    load(stop.signal)
      .then(setLoaded)
      .catch((error: Error) => {
        if (!stop.signal.aborted) setLoaded({ failure: error.message });
      });
    return () => stop.abort();
  }, []);

  if (loaded === null) return <main className="flex-1 p-6 text-sm text-ink-3">Reading the debrief</main>;
  if ("failure" in loaded) {
    return <main className="flex-1 p-6 text-sm text-safety">The debrief could not be read: {loaded.failure}.</main>;
  }
  const { report, evidence } = loaded;
  const found = report.survivors.filter((s) => s.detected_t !== null).length;
  const aided = report.survivors.filter((s) => s.aided_t !== null).length;
  const lost = report.agents.filter((a) => a.status === "lost" || a.status === "failed");

  return (
    <main className="flex min-h-0 flex-1">
      <section className="w-[46%] overflow-y-auto border-r border-rule p-6">
        <h2 className="text-2xl font-semibold">
          <span className="figure">{aided}</span> of <span className="figure">{report.survivors.length}</span> survivors
          aided
        </h2>
        <p className="mt-1 text-sm text-ink-2">
          {found} were found in {clock(report.duration_s)} of a planned {clock(report.planned_s)}. Aid achieved{" "}
          <span className="figure">{report.aid_achieved.toFixed(2)}</span>.{" "}
          {report.escalations === 1 ? "1 question" : `${report.escalations} questions`} went to the commander.{" "}
          {report.duplicate_tasks === 0 ? "No task" : report.duplicate_tasks} was done twice.{" "}
          {lost.length === 0
            ? "Every agent came through."
            : `Out of action: ${lost.map((a) => agentName(a.id)).join(", ")}.`}
        </p>
        <p className="mt-1 text-xs text-ink-3">{report.objective}</p>

        <h3 className="mb-1 mt-6 text-base font-medium">Survivors</h3>
        <p className="mb-2 text-xs text-ink-3">The true positions, shown only now. The planner never had them.</p>
        <table className="table w-full text-xs">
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
                <td className="figure">{s.aided_by}</td>
              </tr>
            ))}
          </tbody>
        </table>

        <h3 className="mb-1 mt-6 text-base font-medium">Run log</h3>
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
            <a href="/api/report/log" download className="button mt-3 inline-block">
              Download the signed log
            </a>
            <p className="mt-2 text-xs text-ink-3">
              The signature shows the file has not changed since this machine wrote it. It does not show who ran the
              machine.
            </p>
          </>
        ) : (
          <p className="text-sm text-safety">The log could not be saved, so there is nothing to verify.</p>
        )}

        <h3 className="mb-1 mt-6 text-base font-medium">Evaluation</h3>
        <p className="text-sm text-ink-2">
          {evidence}. One mission is an example, not evidence that this planner beats another.
        </p>
      </section>
      <section className="flex min-w-0 flex-1 flex-col p-6 pr-0">
        <h3 className="mb-2 text-base font-medium">
          Decisions <span className="figure text-ink-3">{report.decisions.length}</span>
        </h3>
        <ol className="min-h-0 flex-1 overflow-y-auto border-t border-rule pr-6">
          {report.decisions.map((d) => (
            <li key={d.id} className="grid grid-cols-[48px_1fr] gap-2 border-b border-rule py-2 text-sm">
              <span className="figure text-ink-3">{clock(d.t)}</span>
              <span>
                {unbroken(d.explanation)}
                <span className="block text-xs text-ink-3">
                  <span className={TAG_COLOUR[d.classification]}>{d.classification.toLowerCase()}</span>,{" "}
                  {plain(d.kind)},{" "}
                  <span className="figure" title={`SHA-256 ${d.hash}`}>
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
