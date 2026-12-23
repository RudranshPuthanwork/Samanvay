# ADR 0002: the console is a web page on 127.0.0.1

Status: accepted, December 2026. Specification section 3, RD-2.

**Decision.** The console is React, built once and served by the same process on the loopback address.

**Why.** A map, charts and dialogs are cheapest to build well in a browser, and nothing about the problem forbids a local listener.

**What follows.** There is no login, so the server must stay on 127.0.0.1. The same build became the public website.
