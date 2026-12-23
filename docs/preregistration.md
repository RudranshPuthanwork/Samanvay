# Preregistration of the evaluation

Written on 2026-12-23, before any held-out seed was run. The commit that contains this file is
tagged `eval-freeze`. Held-out seeds run only on that commit; the runner refuses otherwise. Every
result is reported, including every target missed and every comparison SAMANVAY loses.

## What is compared

SAMANVAY (`S`) against four planners that get the same knowledge, routes, relay, message handling and
safety shield (`samanvay/run/baselines.py`):

| Id | How it hands out work |
|---|---|
| B0 | Each task once to the nearest capable agent, never moved. Work of an agent known to be out of action goes back to the pool |
| B1 | Nearest capable agent; everything is handed out again at every event and every 30 s. A silent agent's work is freed at once |
| B2 | SAMANVAY's auction with local repair, without Foresight, without leases, without questions |
| B3 | OR-Tools vehicle routing with prizes that shrink over time, solved again every 30 s with up to 1 s per solve |

Two more variants change only the rule for asking a person: `E-thr` (ask when the lowest of three scores
is under 0.5) and `E-util` (ask when one weighted score has no clear winner).

There is no operator in these runs. A question that nobody answers ends in its safe default after 45 s.

## Scenarios

| Experiment | Scenarios | Planners | Missions |
|---|---|---|---|
| `main` | F1 seeds 1000 to 1099; F2, F3 and F4 seeds 2000 to 2099 | S, B0 to B3; also E-thr and E-util on F2 to F4 | 2,600 |
| `stress` | F1 seeds 1000 to 1049, with the world changed: battery drain × 2, detection × 0.8, wind × 1.5, radio dropouts × 2 | S, B2, B3 | 600 |
| `random` | 1,000 ten-minute missions, seeds 5000 to 5999, all families in turn, a random event every 30 to 120 s | S | 1,000 |
| `crawler` | F3 seeds 2000 to 2049, one scout replaced by the declared inspection crawler | S, B2, B3 | 150 |

Missions last 30 minutes unless stated. Seeds go round the five real neighbourhoods in turn. Planners are
paired by seed: the same disaster, the same random events, the same draws for what a sensor sees.

## Measures and targets

Expected survival-weighted aid (ESA) is computed with the true survivors and the true time of aid.

| # | Measure | Target |
|---|---|---|
| 1 | ESA, S minus B1, mean of paired differences | 95 % interval above 0 in every family |
| 2 | ESA, S minus B0, B2 and B3 | None set. Reported with interval, Wilcoxon p-value and Holm correction over the four baselines |
| 3 | Rescues missed: confirmed survivors whose aid came after their deadline or never | Not more than B3 |
| 4 | Agents lost | 0 in all runs of S |
| 5 | Work done twice | Fewer than B1 |
| 6 | Questions worth asking: three operators with different values (0.05, 0.02 and 0.005 aid per point of agent-loss risk) would not all pick the same plan from the numbers shown | At least 80 % |
| 7 | Decisions taken alone that hindsight says were a person's to take | At most 5 % |
| 8 | Questions per mission hour | At most 6 |
| 9 | Time from event to new plan, 95th percentile | Under 0.5 s |
| 10 | Tasks moved between agents, per agent per 10 minutes | Fewer than B1 |
| 11 | Randomised missions that finish without an error, and replay to the same decisions | All 1,000 |
| 12 | Seconds a drone spends in smoke above the no-fly density, in the randomised missions | 0 |

Intervals: paired bootstrap, 10,000 rounds, percentile method. Tests: Wilcoxon signed-rank, two-sided.

Measure 7 plays every plan that was on the table forward with the real survivors in place, 16 futures each,
in Foresight's own simple world model. A decision counts as wrongly taken alone when no plan is within
0.05 aid of the best for all three operators, and the plan taken is more than 0.05 below the best for one
of them.

## What was known when this was written

The planner's constants were set by judgement and have not been fitted. While building, missions were run on F1
seeds 0 to 49, and on F2, F3 and F4 seeds 5 and 14 to 17 to see that they work. From the F1 runs on seeds 14 to
37 it was already visible that:

- S is clearly ahead of B0 and B1, and close to B2 and B3 (about 0.2 ESA ahead, interval including 0)
- S loses an agent in roughly one mission in ten, so target 4 will probably be missed
- on four night missions (F4) S was behind B2 and B3; nothing was changed because of it
- about three quarters of the questions S asks are worth asking by measure 6, so target 6 will probably be missed

The targets come from the architecture document and were not lowered to match.

## Departures from the architecture document

- Section 10.5 asks for hindsight in the full simulator. That would take days, so the forecast model stands in.
- Section 10.4 (public vehicle-routing instances) was not done.
- B2 has no confidence-threshold questions. That rule is measured on its own, as E-thr.
- The timing in measure 9 is taken on a shared cloud machine with four missions running at once, not on the
  reference laptop.
- Section 10.3 limits tests on F2 to F4 to unseen seeds. The seeds listed above were used to check that these
  families run, not to set any constant.
