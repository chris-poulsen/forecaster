# 17. Every answer says what it rests on

**Status:** Accepted, December 2026

## Context

A person approving an assumption is rarely an expert in the field. A research agent will later look for evidence, and what we build now has to leave room for it.

## Decision

- An assumption is a list of questions with fixed answer types. A person, the forecasting agent or a research agent can answer each one in the same form.
- Every answer has a basis (measured, researched or judgment), its sources, and the first day the public could have known it.
- A person can approve, send for research or decline. Approving means wanting it in the forecast, not having checked it.
- Without a size, an assumption cannot enter the base.
- The research agent proposes answers and never approves them.

## Consequences

- The research agent can be added without changing how forecasts work.
- Assumptions take more effort to write than a sentence and a number.
- Backtests can leave out findings that were not public at the time.

Full design: [the research agent](../forecast-ecosystem.md#8-the-research-agent-later).
