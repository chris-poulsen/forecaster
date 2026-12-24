# 2. Backtest on public data first

**Status:** Accepted, December 2026

## Context

Food banks are the intended first users, but we found no consistent, long-running public dataset of weekly food bank visits.

## Decision

Test the method first on FEMA disasters and weekly state unemployment claims. Move to SNAP participation next, which is closer to food need. Ask organizations for their own data once there are results to show.

## Consequences

- Disasters repeat often enough to test whether similar past events predict impact.
- A good result on unemployment claims does not prove the method works for food bank demand.
- Any outcome in the weekly format can replace the public one.
