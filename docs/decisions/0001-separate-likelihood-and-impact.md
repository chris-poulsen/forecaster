# 1. Model likelihood and impact separately

**Status:** Accepted, December 2026

## Context

We want to say what an upcoming event would mean for an organization. Prediction markets price how likely events are, but Kalshi only began operating in 2021, which is too short a history to learn what events do to demand.

## Decision

Take the probability from a market. Estimate impact on its own, from official records of similar past events. Combine the two only in the final scenario.

## Consequences

- Impact can be backtested over decades, without any market data.
- Each part gets its own score: Brier score for probabilities, forecast error for impact.
- A market can be swapped or dropped without changing the impact model.
- Demand that shifts before an event, because people expect it, is not captured.
