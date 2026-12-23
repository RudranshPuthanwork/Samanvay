# ADR 0003: no language model in the system

Status: accepted, December 2026. Specification section 3, RD-3, narrowed further.

**Decision.** The specification allowed a language model to turn an objective into a mission. It was left out. A grammar reads the objective, and explanations come from templates filled with the numbers of the decision.

**Why.** An explanation that a model rephrases can contradict the decision it explains. A test can check a template. The system also has to work without a network.

**What follows.** The grammar understands a limited set of sentences and says which words it did not use.
