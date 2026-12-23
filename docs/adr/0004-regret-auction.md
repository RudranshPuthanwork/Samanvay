# ADR 0004: allocation by regret auction

Status: accepted, December 2026. Specification section 3, RD-4.

**Decision.** Tasks are given out one at a time to the best bidder, in the order of largest regret, with cheapest insertion into the schedule.

**Why.** Every assignment has a runner-up and a margin, so it can be explained. The routing optimiser OR-Tools is kept as a rival (B3) and not as the core.

**What follows.** No guarantee of an optimal plan. The evaluation compares both, on the results page.
