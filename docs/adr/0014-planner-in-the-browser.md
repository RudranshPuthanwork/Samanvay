# ADR 0014: the public website runs the planner in the browser

Status: accepted, December 2026.

**Decision.** The website is static. Pyodide runs the same Python package in a Web Worker. The runtime is served from our own origin, about 24 MB, with SciPy cut down to the one routine in use.

**Why.** A server for a public demonstration has to be paid for, kept alive and protected. A recording alone would not be the system. Serving the runtime ourselves keeps the content security policy to one origin.

**What follows.** The first visit loads 24 MB. `scripts/check-runtime.mjs` checks in CI that the browser and the local Python make the same decisions. Phones get a recorded mission. OR-Tools does not exist for the browser, so rival B3 is refused there.
