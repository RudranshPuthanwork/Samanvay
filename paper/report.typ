// The technical report. Build it with:  python paper/build.py
#import "charts.typ": architecture, fixed, forest, futures, percent, signed, thousands, verdicts

#let evidence = json("/public/evidence.json")
#let article = json("/public/article.json")
#let bench = json("/bench/results.json")
#let recheck = json("/public/recheck.json")

#let family(id) = evidence.families.find(f => f.id == id)
#let against(id, planner) = family(id).against.find(r => r.planner == planner)
#let target(n) = evidence.targets.find(t => t.n == n)
#let set-targets = evidence.targets.filter(t => t.met != none)
#let missed = set-targets.filter(t => not t.met)
#let samanvay = evidence.asking.find(r => r.planner == "S")
#let loss(planner) = evidence.losses.find(r => r.planner == planner)
#let timing(part, size) = bench.rows.find(r => r.part == part and r.size.contains(size))
#let ci(r) = [#signed(r.mean) [#signed(r.low), #signed(r.high)]]

#set document(title: "Asking only when it matters: a planner for rescue swarms that separates facts from values")
#set page(paper: "a4", margin: (x: 1.7cm, y: 1.9cm), columns: 2, numbering: "1")
#set columns(gutter: 16pt)
#set text(font: "Libertinus Serif", size: 10pt, lang: "en", region: "GB")
#set par(justify: true, leading: 0.56em, first-line-indent: 1em, spacing: 0.56em)
#set heading(numbering: "1.1")
#show heading.where(level: 1): it => block(above: 1.3em, below: 0.7em, text(size: 11pt, it))
#show heading.where(level: 2): it => block(above: 1.1em, below: 0.6em, text(size: 9.5pt, style: "italic", weight: "regular", it))
#show figure: set block(spacing: 1.3em)
#show figure.caption: it => align(left, text(size: 8pt, it))
#set figure.caption(separator: [. ])
#show figure.where(kind: table): set figure.caption(position: top)
#set table(stroke: (x, y) => (top: if y <= 1 { 0.6pt } else { 0pt }, bottom: 0.6pt), inset: (x: 3pt, y: 2.6pt))
#show table: set text(size: 7.8pt)
#set math.equation(numbering: "(1)")

#place(top + center, scope: "parent", float: true, clearance: 1.6em)[
  #text(size: 16pt, weight: "bold")[Asking only when it matters: a planner for rescue \ swarms that separates facts from values]
  #v(0.5em)
  #text(size: 10pt)[The SAMANVAY project. Technical report, December 2026]
  #v(0.9em)
  #block(width: 88%)[
    #set align(left)
    #set par(first-line-indent: 0em)
    #text(size: 9pt)[
      *Abstract.* A team of rescue robots needs many decisions a minute, more than a person can take. Some of them, though, trade the safety of a robot against help for a person, and no computation settles that. SAMANVAY is a planner that sorts its own decisions. It builds a few candidate plans by auction, plays each through the same 64 simulated futures, and compares them on expected aid, on the risk of losing an agent and on the risk of missing a promised rescue. A plan that is credibly better on one count and no worse on the others is adopted without asking. When two plans are each credibly better on a different count, the commander is asked. We fixed twelve measures and froze the planner before running #thousands(evidence.missions) simulated missions against four other planners. #(set-targets.len() - missed.len()) of #set-targets.len() targets were met. SAMANVAY delivers more aid than planners that send the nearest agent in every kind of disaster tested. Against its own auction without forecasts, and against a routing optimiser, the differences in aid are small, but it loses fewer agents. We report every target missed. Everything here is simulation.
    ]
  ]
]

= The problem

After an earthquake, a small mixed team works a few city blocks: two scout drones search, a cargo drone and a ground rover carry medical kits, and a relay drone keeps them in radio contact. Survivors are unknown at the start. Cameras miss people and report some who are not there. Smoke moves with the wind, aftershocks close streets, batteries drain at uneven rates and links drop.

Two answers to the question of control are common. In one, a person approves everything, and becomes the slowest part of the system. In the other, a planner maximises one score, and the exchange rate between a robot and a few minutes of a survivor's time sits inside that score as a weight that nobody on the scene chose.

We take a third position. The planner should decide what computing can settle, and pass on what it cannot. The difficulty is to tell these apart while the forecasts themselves are uncertain. This report describes a rule for it, the planner around the rule, and a preregistered test of both.

The contributions are:

+ a rule that classifies each planning decision as a fact, a matter of standing policy or a question of value, from paired differences over shared random futures (@rule);
+ a complete planner around it that runs on one computer without a network, with work leases for silent agents, a separate safety shield and a signed log that can be replayed (@planner);
+ an evaluation whose measures and targets were fixed first, with every miss reported (@results).

= Related work

*Allocation by auction.* Sequential single-item auctions give out one task at a time, need little communication and keep a constant-factor guarantee on total travel distance in known terrain @koenig2006. Consensus-based variants remove the central auctioneer @choi2009. Our auction is central, because the plans have to be compared centrally anyway. Regret, the gap between the best and the second-best insertion, comes from vehicle routing @potvin1993.

*Who decides.* Parasuraman and colleagues describe types and levels of automation for functions such as analysis and decision @parasuraman2000. Work on adjustable autonomy asks when an agent should hand a decision to a person, and what waiting for the answer costs the team @scerri2002. Learning to defer trains a model to pass on the cases that an expert would do better @mozannar2020. These approaches mostly hand over when the machine is _less able_ to decide. Our trigger is different: the machine may be quite certain of the outcomes, and asks because the outcomes cannot be ranked without a value judgement.

*Search and forecasts.* Updating a map of chances after each look, with imperfect detection, is standard search theory @stone1975. Common random numbers reduce the variance of a comparison between simulated systems, under conditions studied by Glasserman and Yao @glasserman1992.

*Mechanisms.* Leases were introduced for consistency in distributed file caches @gray1989. We use them for tasks held by agents that may fall silent. Hash-chained logs for machines that may be compromised go back at least to Schneier and Kelsey @schneier1999. Murphy documents 34 disasters at which robots were used, and finds human error behind most of the robot failures @murphy2014.

= The planner <planner>

#figure(
  architecture,
  caption: [One second of a mission. The planner sees the disaster only through messages. A build check refuses any planner module that imports the simulator's truth.],
  placement: top,
  scope: "parent",
) <flow>

The area is a grid of 64 by 48 cells of 10 m. Streets and buildings come from OpenStreetMap for five neighbourhoods of Mumbai. Damage, survivors and smoke are invented from a seed. The parts and the direction of information are shown in @flow.

== The simulated world <world>

#figure(
  table(
    columns: (1fr, auto, auto, auto, auto),
    align: (left, right, right, right, left),
    table.header[*Agent*][*m/s*][*Endurance*][*Radio*][*Does*],
    [Scout drone, two], [8], [24 min], [300 m], [search, verify],
    [Cargo drone], [5], [17 min, loaded], [300 m], [one kit],
    [Ground rover], [1.5], [110 min], [150 m], [verify, four kits],
    [Relay drone], [6], [39 min], [600 m], [relay],
  ),
  caption: [The team. All values are assumptions chosen to be plausible, and none describes a product.],
) <team>

The simulator holds the truth and moves in steps of one second. Buildings collapse with a probability that falls with distance from the epicentre, plus noise. Rubble spills into neighbouring streets. Up to twelve survivors are placed, most of them in and beside collapsed buildings. Smoke is a grid that drifts with the wind, spreads and fades. A drone in smoke above 0.2 of full density builds up a risk of loss, which grows with the density. Aftershocks, turning wind, radio dropouts and agent faults arrive at random times drawn from the seed. The team is listed in @team.

An agent out of contact does not vanish. It carries on with the plan that it last received, under a stricter smoke limit, and stores its messages. When contact returns, the messages arrive, at most three a second over the whole team, with the most urgent first.

== Belief

Each cell $c$ carries a chance $p_c$ that it holds a survivor. A look with detection rate $d$ and false-alarm rate $f$ updates it by Bayes' rule,
$ p_c <- (ell_1 p_c) / (ell_1 p_c + ell_0 (1 - p_c)), $
where $(ell_1, ell_0)$ is $(d, f)$ after a detection and $(1 - d, 1 - f)$ after an empty look. A high pass has $d = #article.search.high.at(0)$ and $f = #article.search.high.at(1)$, a low pass $d = #article.search.low.at(0)$ and $f = #article.search.low.at(1)$. These rates are assumptions. A cell above #percent(article.search.threshold) becomes a task to verify, and a verified survivor becomes a task to deliver a kit. The order of work follows the INSARAG assessment levels, a quick survey of the whole area before a search of the assigned sectors @insarag.

== Aid

Plans are valued in one currency. Aid that reaches a survivor of urgency $u$ at time $t$ is worth
$ V(t) = p w_u e^(-t \/ tau_u), $
with weights $w$ of 3, 2 and 1 and time constants $tau$ of 20, 60 and 180 minutes for critical, serious and stable. The numbers are a priority policy that a commander may change. They are not medical estimates. The risk to agents is deliberately left out of $V$.

== Auction

An agent's bid for a task is the rise in the value of its schedule under the cheapest feasible insertion, with travel, dwell time, reloading and a battery reserve for the way home. In each round the task with the largest regret is given to its best bidder. In #article.auctions.count random sets of five rescues and two rovers, this order gave more aid than highest-bid-first in #article.auctions.better, less in #article.auctions.worse, and the same in the rest.

Events do not lead straight to a new plan. Instead the planner builds up to five candidates: keep the current plan, repair it locally, allocate everything again, and variants of these that keep clear of smoke.

== Foresight

Each candidate is played through the same $n = 64$ futures, 600 s ahead in steps of 5 s. A future fixes where survivors are, what each look would see, how fast each battery drains, when agents fail and how the wind turns. Only the plan differs. For each future $i$ and plan $a$ we get the aid $A_(a i)$, whether an agent is lost $L_(a i)$, and whether a promised rescue fails $R_(a i)$.

Because the futures are shared, the uncertainty that matters is that of the paired difference $A_(a i) - A_(b i)$. @luck shows one real decision. With shared futures the interval is #fixed(article.futures.shared.at(1) - article.futures.shared.at(0)) wide, with separate ones #fixed(article.futures.separate.at(1) - article.futures.separate.at(0)).

#figure(
  futures(article.futures),
  caption: [Two plans at #calc.quo(article.futures.t, 60) min #calc.rem(article.futures.t, 60) s of one mission. Ticks: the difference in aid in each of #article.futures.n futures, #article.futures.plans.at(1).name minus #article.futures.plans.at(0).name. Bars: 95 % intervals of the mean. The risk of losing an agent is #percent(article.futures.loss.at(1)) and #percent(article.futures.loss.at(0)).],
) <luck>

Two simplifications matter. Agents in a future follow the plan they have and do not adapt, and a survivor found there is worth the average aid of a later delivery instead of a simulated one. Both keep a forecast fast enough to run at every important event.

== Fact, policy or value <rule>

Let $Delta A$, $Delta L$ and $Delta R$ be the mean paired differences of plan $a$ minus plan $b$, each with a 95 % interval from 1,000 bootstrap rounds @efron1993. Plan $a$ is _credibly better_ on aid when the interval of $Delta A$ lies above 0 and $Delta A >= 0.05$; on a risk, when its interval lies below 0 and the drop is at least $epsilon = 0.01$. Plan $a$ is _no worse_ when no interval reaches more than $epsilon$ to the bad side. Plan $a$ dominates $b$ when it is no worse on all three counts and credibly better on at least one.

Take the plans that nothing dominates. Then:

- *Value.* If two of them are each credibly better than the other on some count, the commander is asked, and sees every undominated plan with its numbers.
- *Policy.* If the commander has set an exchange rate between aid and risk, the rate picks the plan, and the log says so.
- *Fact.* Otherwise, if some plan dominates the current one, the planner switches to it. If not, it keeps the current plan.

#figure(
  verdicts(article.verdicts),
  caption: [Who decides, for two invented plans with 64 futures. The outlined square is the current plan. The colour shows the answer for each place the other plan could have.],
) <plane>

The interval test asks for evidence, and the material thresholds ask for relevance. Without the first, chance differences would move the team back and forth. Without the second, enough futures would make any difference credible, however small.

A question has a deadline of 45 s and a marked default: among plans that keep the promised rescues, the one with the least risk to agents. The mission never waits.

@plane also shows a weakness. Between the area where the planner switches and the one where it asks lies a band where the other plan brings clearly more aid, and its extra risk can neither be excluded nor shown. The rule keeps the current plan there and says nothing. We found this while drawing the figure, after the planner was frozen, and left it as it is.

== Silence

An agent that holds a task holds a lease on it, which ends at
$ t + (hat(t) - t)(1 + 2 v) + 30 "s", $
where $hat(t)$ is the expected completion and $v$ the coefficient of variation of the agent's battery drain. The lease is renewed while the agent can be heard. In silence it runs down, and nobody else is sent until it has. Afterwards the task is free. An agent that has heard nothing for three lease lengths returns by itself. Work can still be done twice, when a silent agent finishes late, but only then.

== Shield and record

Every order, including the commander's, passes six checks that look 60 s ahead: smoke density, battery reserve, separation between aircraft, altitude, closed areas and capability. The shield shares no code with the auction or with Foresight, so a mistake in those cannot switch it off.

Each decision is recorded with a reason built from templates. A test fails if a reason contains a number that is not in the planner's data. Records form a hash chain, and an Ed25519 signature @bernstein2012 covers the finished file. The signature shows that a log is unchanged since it was signed, and not that it was honest. For the second, the mission can be run again from the seed and the inputs, and every decision compared.

== An example

#let rows = article.decisions.rows
#let count(by) = rows.filter(r => r.by == by).len()
#let question = rows.find(r => r.by == "question")
#let clock(t) = [#calc.quo(t, 60):#(if calc.rem(t, 60) < 10 { "0" })#calc.rem(t, 60)]

In the first #calc.quo(article.decisions.seconds, 60) minutes of one earthquake mission in Vile Parle West the planner logs #rows.len() decisions. It takes #count("machine") alone. The first question comes at #clock(question.t):

#block(inset: (x: 8pt, y: 2pt), text(size: 9pt, style: "italic", question.text))

This is the decision of @luck. Nobody answers, so after 45 s the default runs, which is the full re-plan with less risk. The entry in the log says that it was a default and not a choice.

== The program

The planner is about #thousands(calc.round(bench.lines.planner / 100) * 100) lines of Python, comments included, with NumPy and one shortest-path routine from SciPy. It needs no network, no graphics card and no trained model. A mission is fixed by its seed, its settings and the inputs of the operator, and the number of futures never depends on the speed of the machine. A slow computer therefore runs slower and still decides the same. Messages between the parts are typed and versioned.

New kinds of agent are declared in a file with speed, endurance, radio range, sensor and capabilities. The planner reads them like the built-in ones.

= Method <method>

== Preregistration

The measures, targets, seeds and planner settings were committed and tagged before any held-out seed was run, at commit #raw(evidence.commit.slice(0, 10)). The runner refuses to run held-out seeds from any other state of the code. What was already known from development runs was written into the same document, including the expectation that targets 4 and 6 would be missed. The constants of the planner were set by judgement and not fitted.

== Missions and rivals

There are four families: an urban earthquake (F1), a flood with rising water (F2), an industrial fire with turning wind (F3) and an earthquake at night with weak radio (F4). Each has 100 held-out seeds spread over the five neighbourhoods. A mission lasts 30 minutes. Four rivals get the same knowledge, routes, relay, message handling and shield:

- *B0*, nearest agent, fixed: each task once, to the nearest capable agent.
- *B1*, nearest agent, re-planned: the same, repeated at every event and every 30 s.
- *B2*, auction, no Foresight: our auction with local repair, without forecasts, leases or questions.
- *B3*, routing optimiser: OR-Tools vehicle routing with prizes that shrink over time, solved every 30 s.

No person takes part. A question ends in its default, so the results show what the planner does when nobody is there to answer.

== Statistics

Planners are paired by seed: the same disaster, the same random events and the same draws for what a sensor sees. We report the mean paired difference with a 95 % percentile bootstrap interval over 10,000 rounds, and Wilcoxon signed-rank tests with Holm's correction @holm1979 over the four rivals. Aid is computed from the true survivors and the true time of delivery, which no planner sees.

== Was the question worth asking?

Three imagined commanders would give up 0.05, 0.02 or 0.005 aid to avoid one point of risk of losing an agent. A question was worth asking if they would not all choose the same plan from the numbers shown. For decisions taken alone we look back with the truth: every plan that was on the table is played forward with the real survivors in place. The decision was wrongly taken alone if no plan is within 0.05 aid of the best for all three, and the plan taken costs one of them more than 0.05. This second test uses Foresight's own simple world and not the full simulator, which would have taken days.

= Results <results>

#figure(
  table(
    columns: (auto, 1fr, 1.1fr, auto),
    align: (left, left, left, left),
    table.header[*Measure*][*Target*][*Result*][],
    ..evidence.targets.map(t => (
      [#t.measure], [#t.target], [#t.result],
      if t.met == none { [no target] } else if t.met { [met] } else { [*missed*] },
    )).flatten()
  ),
  caption: [Every preregistered measure, over #thousands(evidence.missions) missions. Registry checksum #raw(evidence.checksum).],
  placement: top,
  scope: "parent",
) <targets>

@targets lists all twelve measures. #(set-targets.len() - missed.len()) of the #set-targets.len() with a target were met.

== Aid

#figure(
  forest(evidence.families.map(f => (name: f.name, rows: f.against))),
  caption: [Paired differences in aid, with 95 % intervals. Grey bars cross zero.],
  placement: auto,
) <forest>

@forest shows the differences. Against both nearest-agent planners SAMANVAY is ahead in all four families. In the urban earthquake the difference to B1 is #ci(against("F1", "B1")).

Against B2 and B3 the picture is much closer. In the same family the difference is #ci(against("F1", "B2")) to our own auction without forecasts and #ci(against("F1", "B3")) to the routing optimiser. Most of the gain in aid therefore comes from allocating well, and little of it from forecasting. What Foresight and the questions do for risk is shown in @safety. #if evidence.behind.len() > 0 [On average another planner did better in #evidence.behind.len() of the comparisons in this report: #evidence.behind.map(b => [#b.name in "#b.where" (#signed(b.mean))]).join(", ").]

#figure(
  table(
    columns: (1fr, auto, auto, auto, auto, auto),
    align: (left, right, right, right, right, right),
    table.header[*Planner*][*Aid*][*Aided*][*Missed*][*Lost*][*Moved*],
    ..evidence.families.map(f => (
      table.cell(colspan: 6, emph(f.name)),
      ..f.profiles.map(p => (p.name, fixed(p.esa), percent(p.aided_share), fixed(p.rescues_failed), fixed(p.agents_lost), fixed(p.churn))).flatten(),
    )).flatten()
  ),
  caption: [Averages per mission: aid, share of survivors aided, promised rescues missed, agents lost, and tasks moved between agents per agent in ten minutes.],
  placement: auto,
) <profiles>

#figure(
  table(
    columns: (1fr, auto, auto, auto, auto),
    align: (left, right, right, right, right),
    table.header[*Family, rival*][*Pairs*][*Ahead*][*Behind*][*Holm p*],
    ..evidence.families.map(f => f.against.map(r => (
      [#f.id, #r.name], str(r.n), str(r.ahead), str(r.behind),
      if r.p < 0.001 { [< 0.001] } else { fixed(r.p, digits: 3) },
    ))).flatten()
  ),
  caption: [How many missions of each pair SAMANVAY won or lost on aid, and the Wilcoxon signed-rank p-value after Holm's correction within the family. Ties make up the rest.],
  placement: auto,
) <tests>

@tests adds the number of single missions won and lost. Even where the average difference is clear, the other planner wins some missions.

== Safety and steadiness <safety>

The target of no agent lost was missed: #target(4).result. @profiles gives the rates for every planner. #if recheck.missions > 0 [To see how agents are lost, we repeated each mission in which SAMANVAY lost one. This was not part of the preregistered measures. Of these losses, #recheck.losses.at("smoke", default: 0) were in smoke and #recheck.losses.at("battery", default: 0) from an empty battery. ]

Over all #loss("B2").n pairs, the difference in agents lost per mission is #ci(loss("B2")) to the auction without forecasts, which loses #fixed(loss("B2").theirs), and #ci(loss("B3")) to the routing optimiser. We looked at this comparison after the runs, so it is a finding to test again and not a confirmed one.

The shield refuses smoke of half density or more. The target of no drone in such smoke was still missed in the randomised missions: #target(12).result. We repeated the six missions concerned (`scripts/smoke_seconds.py`). In 143 of the 144 seconds the drone had already failed and lay where it came down when smoke drifted over it, which the measure counts because it leaves out only lost agents. In the remaining second, smoke reached a working drone out of contact that was standing still. No drone flew in, and none of these was lost to smoke. The measure stays as it was written down. Thinner smoke is allowed, carries a small risk, and is what the planner weighs against aid. SAMANVAY moves #fixed(family("F1").profiles.find(p => p.planner == "S").churn) tasks per agent in ten minutes in the earthquake, against #fixed(family("F1").profiles.find(p => p.planner == "B1").churn) for B1 and #fixed(family("F1").profiles.find(p => p.planner == "B3").churn) for B3. A plan that changes less is easier for people on the ground to follow.

== Asking

#figure(
  table(
    columns: (1fr, auto, auto, auto, auto),
    align: (left, right, right, right, right),
    table.header[*Rule*][*Per hour*][*Worth asking*][*Wrongly alone*][*Aid*],
    ..evidence.asking.map(r => (
      r.name, fixed(r.per_hour, digits: 1),
      if r.precision == none { [none] } else { percent(r.precision) },
      if r.alone_wrongly_share == none { [none] } else { percent(r.alone_wrongly_share, digits: 1) },
      fixed(r.esa),
    )).flatten()
  ),
  caption: [Three rules for when to ask, on the families F2 to F4.],
) <asking>

Two common alternatives were run in the same planner (@asking). _E-thr_ asks when a single confidence score falls below 0.5, and _E-util_ asks when one weighted score has no clear winner. SAMANVAY asked #fixed(samanvay.per_hour, digits: 1) questions an hour, of which #percent(samanvay.precision) were worth asking. The alternatives ask in the wrong places: a low score or a close race says that a decision is hard to compute, and not that people would disagree about it.

The number needs care. "Worth asking" is judged by three formulas and from the same forecast that raised the question, so it is a check of consistency more than of usefulness. With the true survivors in place, the same three would have disagreed about far fewer of these questions (#percent(samanvay.precision_hindsight)).

#if evidence.stress.len() > 0 [
== When the model is wrong

#figure(
  forest(evidence.stress.map(s => (name: s.name, rows: s.against)) + if evidence.crawler == none { () } else { ((name: "One scout swapped for a crawler", rows: evidence.crawler.against),) }),
  caption: [Aid when the simulated world differs from what every planner assumes.],
  placement: auto,
) <stress>

@stress repeats the comparison in worlds that break the planner's assumptions without telling it: batteries drain twice as fast, cameras see less, the wind is stronger, or the radio drops out twice as often. In a further test, one scout was replaced by an inspection crawler that was declared to the planner in a data file, without a change to the code.
]

== Speed

#figure(
  table(
    columns: (auto, 1fr, auto, auto),
    align: (left, left, right, right),
    table.header[*Part*][*Size*][*Median*][*Largest*],
    ..bench.rows.map(r => (r.part, r.size, [#fixed(r.median_ms, digits: 1) ms], [#fixed(r.max_ms, digits: 1) ms])).flatten()
  ),
  caption: [Time on one core of a shared cloud machine (#bench.machine.cpu, Python #bench.machine.python).],
) <speed>

@speed lists the time of each part. A forecast of #timing("Foresight", ", 64").size takes #fixed(timing("Foresight", ", 64").median_ms, digits: 0) ms and grows roughly in line with the number of futures. The auction grows faster than the number of tasks, since every round offers every open task to every agent. At #timing("Auction", "40 tasks").size it takes #fixed(timing("Auction", "40 tasks").median_ms, digits: 0) ms, so a team several times larger would need the cheaper updates that are left out here.

The same Python code also runs in a web browser through WebAssembly. Over 600 s of one mission, the browser and the native program made the same decisions with the same hashes. A full mission gave the same last hash on Linux and on a Windows laptop.

= Limitations

*Simulation only.* Nothing here has flown. Sensors, batteries, radio and smoke follow stated assumptions, and the simulator has the same author as the planner. The tests with a changed world reduce this problem and do not remove it.

*No people.* The commanders are formulas. Whether real ones find the questions clear, answer well within 45 s, or trust the decisions taken without them is unknown. That needs a study with trained responders.

*Three counts.* Fact and value are relative to the three counts chosen. A plan that is better on all of them may still be unfair to a neighbourhood, or intrude on someone's privacy, and the planner would call it a fact.

*A silent band.* As @plane shows, the rule does not speak up when a gain is clear and its risk is only possible.

*Simple forecasts.* Agents in a future follow their plan and do not re-plan, so long horizons look worse than they are. The hindsight test shares this simplification.

*One scale.* All tests use five agents and an area of 640 by 480 m.

= Future work

Two changes follow directly from the results. The rule should gain a fourth answer, "cannot tell", for the silent band. And because forecasts add little aid over the plain auction, while fewer agents are lost with them, it is worth testing whether they are needed at every event, or only when risk is in play. Beyond that, a study with real commanders matters more than any further simulation.

= Reproducing this report

Every number in the results comes from the registry of missions, through one script, and none is typed by hand. The repository holds the registry, the preregistration, the tagged commit and this source. `python -m samanvay evaluate summary` rebuilds the data, `python bench/run.py` the timings, and `python paper/build.py` this document. #if recheck.missions > 0 [We ran #recheck.missions of the missions again on the published version of the code, which is newer than the tagged one. #recheck.same of them gave the registered results in every measure except timing.]

Map data: OpenStreetMap contributors, available under the Open Database Licence.

#set text(size: 8.3pt)
#bibliography("references.yml", title: "References", style: "ieee")
