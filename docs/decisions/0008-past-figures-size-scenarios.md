# 8. Past figures set the size of a scenario, and AI only suggests it

**Status:** Proposed, December 2026. "The base case never includes a scenario" is replaced by [decision 15](0015-approved-assumptions-enter-the-base.md), which is not built yet

## Context

A scenario needs an idea and a size. AI is good at ideas, but a size it makes up cannot be checked.

## Decision

- AI writes the idea, the reasons and the limits, and names the past cases.
- Code measures the size from those cases. The effect is applied once and never repeats by itself.
- A person answers each suggestion. Answers, including refusals and reasons, are kept.
- The base case never includes a scenario.

## Consequences

- Every size can be traced to published figures.
- An event with no past case cannot be a scenario yet.
- With one to three cases, ranges are rough. For one case the range is an assumption.
- Every state gets the same percentage, though real effects would differ.
