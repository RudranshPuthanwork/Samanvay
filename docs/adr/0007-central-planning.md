# ADR 0007: central planning with leases

Status: accepted, December 2026. Specification section 3, RD-7.

**Decision.** One planner makes all plans. Agents that lose contact follow their last plan and two onboard rules, and leases decide when their work is free again.

**Why.** Decentralised auctions such as CBBA suit a field deployment better, and are harder to explain and to test. Leases solve the part that matters here, which is silence.

**What follows.** If the base fails, planning stops. That case is not handled.
