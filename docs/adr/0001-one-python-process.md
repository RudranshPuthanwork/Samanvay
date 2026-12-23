# ADR 0001: one Python process runs the simulation and the planner

Status: accepted, December 2026. Specification section 3, RD-1.

**Decision.** The simulation, the planner and the forecasts run in one Python process, and the console only shows what it is told.

**Why.** The forecasts need NumPy, and the team knows Python best. With one process there is one clock and one order of events, which is what makes a replay exact.

**What follows.** One core does the work. A mission step that plans can take a few hundred milliseconds (see `bench/`). The browser version runs the same code in a Web Worker (ADR 0014).
