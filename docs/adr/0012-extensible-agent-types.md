# ADR 0012: agent types are declared as data

Status: accepted, December 2026.

A new agent type is a small JSON object: how it moves, what it can do, what it can cross, speed, endurance, radio and sensor. It is checked by a schema and by rules (a type that delivers needs room for a kit, a type that searches needs a sensor). It can never carry code.

The planner asks "can it verify?" and "what can it cross?", never "is it a rover?". So the `inspection_crawler` in `core/registry.py` receives checks without any change to the planner, which `tests/test_families.py` shows.

What a declaration cannot do: use a drain curve that depends on speed or load, or bring a new kind of task. Those need code and a review.
