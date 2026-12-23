# Changelog

Versions follow Semantic Versioning. Version 3.0.0 is not released yet. The owner tags it after the checks in `docs/SESSIONS.md`.

## 3.0.0, unreleased

### Added

- Missions on five neighbourhoods of Mumbai, in four kinds of disaster: earthquake, flood, industrial fire and earthquake at night
- Agent types declared in a file, and hand-made scenarios with scripted events in the scenario lab
- Compare mode with a rival planner on the same disaster, a walkthrough in ten steps, links that open the same mission
- A website that runs the planner in the browser, and recorded missions for phones
- A preregistered evaluation against four rival planners, with its registry and results page
- A case study with figures that run the planner, and a technical report
- Signed run logs that can be verified and replayed
- Browser tests with accessibility checks, timing scripts, decision notes

### Changed

- The mission loop, the forecasts and the safety shield were rebuilt after the audit in `docs/audit-v3.md`

### Removed

- Results of the first version, which compared the system with stand-ins that shared its mistakes
- `bin/pmtiles.exe`. It is only needed to cut a new city map, and can be downloaded from the go-pmtiles project

## 2.0.0

The entry for the ELEVATE 1.0 hackathon.
