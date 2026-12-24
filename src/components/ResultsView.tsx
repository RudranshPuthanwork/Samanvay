import { useEvidence } from "../lib/evidence";
import { percent, signed } from "../lib/format";
import { EvidenceChart } from "./EvidenceChart";

const share = (value: number | null, digits = 0) =>
  value === null ? "none asked" : `${(100 * value).toFixed(digits)}\u00a0%`;

const MET = {
  true: ["met", "!text-fact font-medium"],
  false: ["missed", "!text-safety font-medium"],
  null: ["no target", "text-ink-3"],
} as const;

/** A result for each kind of disaster, "F1 +2.36 [...], F2 ...", as one line for each, with its name. */
const byFamily = (result: string, families: { id: string; name: string }[]) =>
  result.split(/, (?=F\d )/).map((part) => {
    const family = families.find((f) => part.startsWith(`${f.id} `));
    return family ? `${family.name} ${part.slice(family.id.length + 1)}` : part;
  });

function How({ children }: { children: React.ReactNode }) {
  return (
    <details className="mt-3 text-sm text-ink-2">
      <summary className="cursor-pointer text-ink-3">How this was computed</summary>
      <p className="mt-1 max-w-[90ch]">{children}</p>
    </details>
  );
}

/** The preregistered evaluation, drawn from evidence.json and nothing else. */
export function ResultsView() {
  const loaded = useEvidence();
  if (loaded === null) return <p className="text-sm text-ink-3">Reading the evaluation</p>;
  if ("failure" in loaded) {
    return <p className="text-sm text-ink-2">No evaluation is installed here ({loaded.failure}).</p>;
  }
  const { evidence } = loaded;
  const missed = evidence.targets.filter((t) => t.met === false).length;
  const set = evidence.targets.filter((t) => t.met !== null).length;
  return (
    <div className="max-w-[1240px] space-y-12 pb-10">
      <section>
        <h2 className="text-3xl font-semibold">
          <span className="figure">{set - missed}</span> of <span className="figure">{set}</span> targets met
        </h2>
        <p className="mt-1 max-w-[90ch] text-sm text-ink-2">
          The targets were written down, and the planner frozen, before any of these{" "}
          <span className="figure">{evidence.missions.toLocaleString("en-IN")}</span> simulated missions ran.{" "}
          {evidence.errors === 0 ? "None stopped on an error." : `${evidence.errors} stopped on an error.`} Commit{" "}
          <span className="code">{evidence.commit.slice(0, 12)}</span>, registry{" "}
          <span className="code">{evidence.checksum}</span>.{" "}
          <a href="/evidence.csv" download className="underline underline-offset-2">
            Every mission as CSV
          </a>
        </p>
        <table className="table mt-3 w-full text-sm">
          <thead>
            <tr>
              <th>Measure</th>
              <th>Target</th>
              <th>Result</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {evidence.targets.map((row) => {
              const [word, colour] = MET[String(row.met) as keyof typeof MET];
              return (
                <tr key={row.n} className="align-top">
                  <td>{row.measure}</td>
                  <td>{row.target}</td>
                  <td className="figure">
                    {byFamily(row.result, evidence.families).map((line) => (
                      <span key={line} className="block">
                        {line}
                      </span>
                    ))}
                  </td>
                  <td className={`whitespace-nowrap ${colour}`}>{word}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </section>

      <section>
        <h2 className="text-xl font-semibold">Aid delivered, against four other planners</h2>
        <p className="mb-2 mt-1 max-w-[90ch] text-sm text-ink-2">
          A grey bar crosses zero: the missions do not show a difference. A red one means the other planner did better.
        </p>
        <EvidenceChart
          label="Paired differences in aid for each family and baseline. The table below holds the averages."
          groups={evidence.families.map((f) => ({ name: f.name, rows: f.against }))}
        />
        <How>
          Aid adds up a weight for every survivor who got a kit, falling with time and faster for the more urgent. Each
          pair of missions shares its disaster, its random events and its sensor draws. The square is the mean
          difference, the bar its 95 % interval from 10,000 bootstrap rounds. Everything uses the true survivors, which
          no planner sees.
        </How>
      </section>

      <section>
        <h2 className="mb-2 text-xl font-semibold">Each planner, per mission</h2>
        <table className="table w-full text-sm">
          <thead>
            <tr>
              <th>Planner</th>
              <th className="text-right">Aid</th>
              <th className="text-right">Survivors aided</th>
              <th className="text-right">Rescues missed</th>
              <th className="text-right">Agents lost</th>
              <th className="text-right">Done twice</th>
              <th className="text-right">Tasks moved</th>
              <th className="text-right">Questions</th>
            </tr>
          </thead>
          {evidence.families.map((family) => (
            <tbody key={family.id}>
              <tr>
                <th scope="rowgroup" colSpan={8} className="!pt-3 !text-ink">
                  {family.name}
                </th>
              </tr>
              {family.profiles.map((row) => (
                <tr key={row.planner} className={row.planner === "S" ? "font-medium" : ""}>
                  <td>{row.name}</td>
                  <td className="figure text-right">{row.esa.toFixed(2)}</td>
                  <td className="figure text-right">{percent(row.aided_share)}</td>
                  <td className="figure text-right">{row.rescues_failed.toFixed(2)}</td>
                  <td className="figure text-right">{row.agents_lost.toFixed(2)}</td>
                  <td className="figure text-right">{row.duplicates.toFixed(2)}</td>
                  <td className="figure text-right">{row.churn.toFixed(2)}</td>
                  <td className="figure text-right">{row.questions.toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          ))}
        </table>
      </section>

      <section>
        <h2 className="text-xl font-semibold">When to ask a person</h2>
        <table className="table mt-2 w-full text-sm">
          <thead>
            <tr>
              <th>Rule</th>
              <th className="text-right">Questions per hour</th>
              <th className="text-right">Worth asking</th>
              <th className="text-right">Wrongly taken alone</th>
              <th className="text-right">Aid</th>
              <th className="text-right">Agents lost</th>
            </tr>
          </thead>
          <tbody>
            {evidence.asking.map((row) => (
              <tr key={row.planner}>
                <td>{row.planner === "S" ? "SAMANVAY: ask when no plan is better on everything" : row.name}</td>
                <td className="figure text-right">{row.per_hour.toFixed(1)}</td>
                <td className="figure text-right">{share(row.precision)}</td>
                <td className="figure text-right">{share(row.alone_wrongly_share, 1)}</td>
                <td className="figure text-right">{row.esa.toFixed(2)}</td>
                <td className="figure text-right">{row.agents_lost.toFixed(2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <How>
          Three imagined commanders value an agent differently: they would give up 0.05, 0.02 or 0.005 aid to avoid one
          point of risk. A question was worth asking when they would not all pick the same plan from the numbers shown.
          A decision was wrongly taken alone when, with the true survivors in place, the three would disagree and one of
          them loses more than 0.05 aid. That second check plays the plans in the forecast&apos;s own simple world, not
          in the full simulator.
        </How>
      </section>

      <section>
        <h2 className="text-xl font-semibold">When the world is not what the planner assumes</h2>
        <EvidenceChart
          label="Paired differences in aid when the simulated world differs from the planner's model"
          groups={[
            ...evidence.stress.map((s) => ({ name: s.name, rows: s.against })),
            ...(evidence.crawler
              ? [{ name: "One scout swapped for the declared crawler", rows: evidence.crawler.against }]
              : []),
          ]}
        />
        <How>
          The simulator changes one thing and nobody tells the planners. Earthquake missions on 50 unseen seeds for each
          change, and 50 industrial fires for the crawler.
        </How>
      </section>

      <section>
        <h2 className="text-xl font-semibold">Agents lost</h2>
        <table className="table mt-1 w-full max-w-[720px] text-sm">
          <thead>
            <tr>
              <th>Against</th>
              <th className="text-right">Their losses per mission</th>
              <th className="text-right">SAMANVAY minus theirs</th>
              <th className="text-right">95 % interval</th>
            </tr>
          </thead>
          <tbody>
            {evidence.losses.map((row) => (
              <tr key={row.planner}>
                <td>{row.name}</td>
                <td className="figure text-right">{row.theirs.toFixed(2)}</td>
                <td className="figure text-right">{signed(row.mean)}</td>
                <td className="figure text-right">
                  {signed(row.low)} to {signed(row.high)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <How>
          All disasters together, paired by seed. This comparison was made after the runs and is not one of the targets,
          so treat it as something to test again.
        </How>
      </section>

      <section>
        <h2 className="text-xl font-semibold">Where another planner did better</h2>
        {evidence.behind.length === 0 ? (
          <p className="mt-1 text-sm text-ink-2">On average, nowhere in these runs.</p>
        ) : (
          <ul className="mt-1 text-sm text-ink-2">
            {evidence.behind.map((row) => (
              <li key={`${row.where}-${row.planner}`} className="border-b border-rule py-1.5">
                {row.where}: {row.name} brought <span className="figure">{(-row.mean).toFixed(2)}</span> more aid on
                average, and was ahead in <span className="figure">{row.behind}</span> of{" "}
                <span className="figure">{row.n}</span> missions.
                {row.high < 0 ? " The interval excludes zero." : " The interval includes zero."}
              </li>
            ))}
          </ul>
        )}
        <p className="mt-3 max-w-[90ch] text-xs text-ink-3">
          All of this is simulation. The disasters, sensors and batteries follow stated assumptions, and nothing here
          shows how real drones would do.
        </p>
      </section>
    </div>
  );
}
