# ADR 0016: MapLibre and deck.gl draw the map

Status: accepted, December 2026.

**Decision.** MapLibre draws the city from vector tiles, and deck.gl draws agents, routes, smoke and beliefs on top. Both are open source and need no key.

**Why.** The map has to work offline and to be styled to `DESIGN.md`. Services with keys allow neither.

**What follows.** The map is the largest part of the download, about 550 kB compressed, and loads after the rest of the console.
