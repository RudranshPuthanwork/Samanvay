# ADR 0006: missions run on real neighbourhoods

Status: accepted, December 2026. Specification section 3, RD-6.

**Decision.** Five neighbourhoods of Mumbai are cut from OpenStreetMap at build time into grids of 10 m cells. A practice grid remains.

**Why.** Real streets make routes and blockages concrete. Cutting them at build time means that nothing is fetched during a mission.

**What follows.** Unmapped ground counts as open. The data is under the Open Database Licence (ADR 0017).
