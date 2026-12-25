# 4. Keep every version of the data we see

**Status:** Accepted, December 2026

## Context

Sources revise figures after publishing them, and their files hold only the latest version. The weekly load replaced each table, so the earlier figures were lost. A backtest on revised figures looks better than a live forecast would have, and lost versions cannot be recovered later.

## Decision

Keep the rebuilt tables as they are, and add an append-only history table for FEMA declarations, unemployment claims and SNAP households. Each load records the rows that are new, changed or no longer listed, with the time it saw them.

## Consequences

- What was known on any date since recording began can be rebuilt exactly.
- Only changes are stored, so the tables grow slowly.
- Versions from before recording began are lost, so older backtests still use revised figures.
- Dates are when we loaded a version, up to a week after it was published.
- The history cannot be rebuilt from the sources, so it must not be dropped.
- This changes one consequence of [decision 3](0003-load-databricks-from-github-actions.md), which said earlier versions are not kept.
