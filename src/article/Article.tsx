import { setLight, useLight } from "../lib/theme";
import { useEffect, useState } from "react";
import { useEvidence } from "../lib/evidence";
import { signed } from "../lib/format";
import { AuctionChart } from "./AuctionChart";
import { DecisionsChart } from "./DecisionsChart";
import { FuturesChart } from "./FuturesChart";
import { LeaseChart } from "./LeaseChart";
import { ResultsFigure } from "./ResultsFigure";
import { SearchFigure } from "./SearchFigure";
import { TamperFigure } from "./TamperFigure";
import { VerdictChart } from "./VerdictChart";
import type { Openings } from "./openings";

const SECTIONS = [
  ["question", "Arithmetic, and judgement"],
  ["belief", "The planner only knows what it has been told"],
  ["auction", "Rescues go to the rover that would be missed most"],
  ["futures", "Compare plans under the same luck"],
  ["fact", "A fact, or a judgement"],
  ["silence", "When an agent goes silent"],
  ["record", "A record that cannot be quietly changed"],
  ["results", "What the tests showed"],
  ["limits", "What this does not show"],
] as const;
type SectionId = (typeof SECTIONS)[number][0];

function Section({ id, children }: { id: SectionId; children: React.ReactNode }) {
  return (
    <section aria-labelledby={id}>
      <h2 id={id}>{SECTIONS.find(([name]) => name === id)?.[1]}</h2>
      {children}
    </section>
  );
}

function useOpenings(): Openings | string | null {
  const [loaded, setLoaded] = useState<Openings | string | null>(null);
  useEffect(() => {
    const stop = new AbortController();
    fetch("/article.json", { signal: stop.signal })
      .then((r) => (r.ok ? (r.json() as Promise<Openings>) : Promise.reject(new Error(`answer ${r.status}`))))
      .then(setLoaded)
      .catch((error: Error) => {
        if (!stop.signal.aborted)
          setLoaded(`The figures did not load (${error.message}). The text stands without them.`);
      });
    return () => stop.abort();
  }, []);
  return loaded;
}

function Results() {
  const loaded = useEvidence();
  if (loaded === null) return <p>Reading the evaluation.</p>;
  if ("failure" in loaded) return <p>No evaluation is installed here ({loaded.failure}).</p>;
  const { evidence } = loaded;
  const set = evidence.targets.filter((t) => t.met !== null);
  const missed = set.filter((t) => t.met === false);
  const plain = evidence.losses.find((r) => r.planner === "B2");
  return (
    <>
      <p>
        Twelve measures were written down, and the planner frozen, before the test missions ran. Then came{" "}
        <span className="figure">{evidence.missions.toLocaleString("en-IN")}</span> simulated missions on disasters
        nobody had run before. <span className="figure">{set.length - missed.length}</span> of{" "}
        <span className="figure">{set.length}</span> targets were met.
        {missed.length > 0 && " These were missed:"}
      </p>
      {missed.length > 0 && (
        <ul>
          {missed.map((t) => (
            <li key={t.n}>
              {t.measure}. The target was: {t.target.charAt(0).toLowerCase() + t.target.slice(1)}. The result was{" "}
              <span className="figure">{t.result}</span>.
            </li>
          ))}
        </ul>
      )}
      <ResultsFigure evidence={evidence} />
      {plain && (
        <p>
          Foresight adds little aid. What it changes is the losses. Without it, the same auction lost{" "}
          <span className="figure">{plain.theirs.toFixed(2)}</span> agents per mission, and SAMANVAY&apos;s average
          differs from that by <span className="figure">{signed(plain.mean)}</span>, with an interval from{" "}
          <span className="figure">{signed(plain.low)}</span> to <span className="figure">{signed(plain.high)}</span>.
          This was noticed after the runs, so it is a finding to test again.
        </p>
      )}
      <p>
        The four rivals are simple but not foolish. The first sends the nearest free agent and never looks back. The
        second does the same and plans again after every change. The third is SAMANVAY&apos;s own auction with Foresight
        and the questions taken out. The fourth hands the whole assignment to OR-Tools, a well-known routing optimiser.
        {evidence.behind.length > 0 &&
          ` In ${evidence.behind.length} of the comparisons, another planner brought more aid on average.`}{" "}
        <a href="/#view=results">The console lists every comparison</a>, and{" "}
        <a href="/evidence.csv" download>
          the missions are there as a file
        </a>
        . The method and the statistics are in <a href="/samanvay-report.pdf">the technical report</a>.
      </p>
    </>
  );
}

export function Article() {
  const openings = useOpenings();
  const light = useLight();
  const ready = openings !== null && typeof openings !== "string";
  return (
    <main className="article">
      <nav aria-label="Site" className="flex items-baseline justify-between text-sm">
        <a href="/">SAMANVAY console</a>
        <button type="button" className="text-button" onClick={() => setLight(!light)}>
          {light ? "Dark" : "Light"}
        </button>
      </nav>
      <h1>Which decisions should a rescue swarm take alone?</h1>
      <p className="byline">
        SAMANVAY plans search and rescue missions for a small team of drones and rovers. Everything below is simulated.
        The figures run the planner&apos;s own Python code in this page. It loads, about{" "}
        <span className="figure">24 MB</span>, when you first change something.
      </p>
      <div className="article-picture">
        <img
          src={light ? "/mission.webp" : "/mission-dark.webp"}
          width={1080}
          height={560}
          alt="Vile Parle West in 3D during a simulated earthquake. Fallen blocks are brown, smoke rises from a fire, survivors are marked, and the routes of one plan run between the blocks."
        />
        <p>
          Vile Parle West, two and a half minutes into a simulated earthquake. The planner has stopped to ask which of
          two plans to use.
        </p>
      </div>
      {typeof openings === "string" && <p role="alert">{openings}</p>}

      <Section id="question">
        <p>
          An earthquake has hit a few city blocks. Two scout drones look for people, a cargo drone and a rover carry
          medical kits, and a relay drone keeps them all in radio contact. The map is wrong in places, batteries run
          down, smoke drifts, and a new report can arrive at any second. Somebody has to decide, many times a minute,
          who goes where.
        </p>
        <p>
          A person cannot take all of those decisions. A machine should not take all of them either. Sending a rover the
          long way round a collapsed wall is arithmetic. Risking the rover to reach someone sooner is not: it depends on
          what a rover is worth against a few minutes of someone&apos;s life, and no calculation contains that number.
        </p>
        <p>
          So the planner sorts its own decisions. If one plan is better on every count that matters, it goes ahead. If
          two plans trade one good for another, it stops and asks. Most of this page is about how it can tell the two
          apart.
        </p>
        {ready && <DecisionsChart opening={openings.decisions} />}
        <p>
          The questions wait <span className="figure">45</span> seconds. If nobody answers, the planner takes the least
          risk to its agents that still keeps the promised rescues, and the log says that it was a default and not a
          choice.
        </p>
      </Section>

      <Section id="belief">
        <p>
          The planner never sees where the survivors are. It keeps a map of chances instead, one number for each cell of
          ten metres, and a scout&apos;s camera only moves those numbers. A camera misses people and sometimes sees
          people who are not there. Bayes&apos; rule says how far one look should move the number, given how often the
          camera is wrong.
        </p>
        <p>
          Try it. Fly over cells until one reacts, then look again from lower down. One look rarely settles anything,
          and an empty look leaves some chance behind, so an area that has been searched is never quite finished.
        </p>
        {ready && <SearchFigure opening={openings.search} />}
        <p>
          In the code this split is a hard wall. The simulator holds the truth, the planner holds the belief, and an
          automatic check fails the build if any planner module imports the truth.
        </p>
      </Section>

      <Section id="auction">
        <p>
          Once a few people have been found, somebody has to be sent. Each rover works out how much aid it would add by
          taking each rescue, given the rescues it already has. That number is its bid.
        </p>
        <p>
          The obvious way is to hand out the highest bid first. It has a weakness: a rescue that only one rover can
          reach in time may wait until that rover is busy. So the planner looks at the gap between the best bid and the
          second best, which is called regret. A large gap means that a lot is lost if the best rover goes elsewhere,
          and that rescue goes first.
        </p>
        {ready && <AuctionChart opening={openings.auction} many={openings.auctions} />}
        <p>
          The gain is real but modest, and on many sets the two orders end in the same plan. Regret costs nothing extra,
          because every bid has to be computed anyway.
        </p>
      </Section>

      <Section id="futures">
        <p>
          An auction gives a plan, not a guarantee. When something important changes, the planner builds a few
          candidates, among them keeping the current plan, repairing it locally and planning everything again. It then
          plays each of them through <span className="figure">64</span> possible futures: where the survivors might be,
          how fast batteries drain, which way the smoke turns, when something breaks.
        </p>
        <p>
          The futures differ far more from each other than the plans do. If each plan got its own set, the difference
          between plans would drown in the difference between futures. So every plan meets the same{" "}
          <span className="figure">64</span>, and what gets averaged is the difference inside each one.
        </p>
        {ready && <FuturesChart opening={openings.futures} />}
        <p>
          In that question, shared futures settle in <span className="figure">64</span> what separate ones often leave
          open: the full re-plan brings less aid. It is also the safer plan. That makes it a question and not a result.
        </p>
      </Section>

      <Section id="fact">
        <p>
          The planner compares plans on three counts: expected aid, the risk of losing an agent, and the risk of missing
          a rescue it has promised. One plan beats another when it is no worse on any of them and credibly better on at
          least one. Credibly means that the <span className="figure">95 %</span> interval of the difference stays on
          one side of zero.
        </p>
        <p>
          If a plan beats the current one, switching is a matter of fact. If two plans each beat the other on a
          different count, no further computing will help, and the commander gets both with their numbers. A commander
          who is tired of the same question can set a standing policy, such as how much aid one point of risk is worth.
          The planner then answers on their behalf and writes down that it did.
        </p>
        {ready && <VerdictChart opening={openings.verdicts} />}
        <p>
          The grey band between green and amber is the weak spot of this rule. There, the other plan brings clearly more
          aid, and its extra risk is too large to rule out but too uncertain to count as shown. The planner keeps the
          current plan and does not ask. A more careful rule would tell the commander that it cannot tell.
        </p>
      </Section>

      <Section id="silence">
        <p>
          Radio fails in ruined streets. When an agent goes silent, sending another one at once wastes it if the first
          is still at work, and waiting forever leaves someone without help if it is not.
        </p>
        <p>
          The planner settles this in advance, with a lease. An agent holds a rescue until a stated time. While the
          lease runs, nobody else is sent, even in silence. When it ends in silence, the rescue is open again. Nobody
          has to guess what the silent agent is doing.
        </p>
        {ready && <LeaseChart opening={openings.lease} />}
        <p>
          The two sides can still both go, if the silent agent finishes late. The lease does not remove that case. It
          puts a limit on it.
        </p>
      </Section>

      <Section id="record">
        <p>
          After a mission, someone will ask why a drone was lost, or why a street was reached so late. Every decision
          goes into a log with its reason, and every number in the reason is copied from the planner&apos;s own data. No
          language model writes any of it.
        </p>
        <p>
          The log is also hard to alter. Each entry carries a hash of itself and of the entry before, so a change breaks
          everything after it. Someone patient could recompute all of those hashes, which is why the whole log is signed
          with a key as well. Try both.
        </p>
        {ready && <TamperFigure opening={openings.tamper} />}
        <p>
          The signature shows that the log has not changed since it was signed. It cannot show that the planner recorded
          the truth in the first place. For that there is replay: the same seed and the same inputs must give the same
          decisions, hash for hash, and anyone with the code can check it.
        </p>
      </Section>

      <Section id="results">
        <Results />
      </Section>

      <Section id="limits">
        <p>
          None of this has flown. The sensors, batteries, radios and smoke follow assumptions that are written down with
          the code, and a simulator that shares its author with the planner is a friendly judge. The aid score is a
          priority model chosen for planning, not a medical estimate.
        </p>
        <p>
          The counts that make a decision a fact or a judgement are also a choice. Three were picked here. A mission
          that also cares about privacy, or about which neighbourhood is served first, would need more of them, and
          choosing them is again not a question for the planner.
        </p>
        <p>
          The commander in the tests was a formula with three different settings, not a person. Whether real commanders
          find the questions useful, or answer them well with <span className="figure">45</span> seconds on the clock,
          has not been tested.
        </p>
        <p>
          <a href="/">The console</a> runs the same planner on a map of Mumbai. Street and building shapes come from
          OpenStreetMap contributors.
        </p>
      </Section>
    </main>
  );
}
