---
description: Add a new event, outcome or prediction-market data source to this repository. Use when asked to connect, download, load or ingest a dataset or API.
---

# Add a data source

If nobody asked for this particular source, use `suggest-data-source` instead, so that a person
approves it before it loads.

1. **Check the terms first.** Read the provider's current terms of use for automated access, machine learning and redistribution. If they prohibit our use or are unclear, stop and report the exact wording. Do not write the connector.
2. **Record the source** in `docs/data-sources.md` with a link to the terms, coverage, how often it updates and how late it publishes.
3. **Look at real data** before writing the parser. Note missing weeks, revised values, changed definitions and duplicate rows.
4. **Write the loader** in the matching module and return the shared format:
   - events: a list of `Event`, with a documented rule for turning the source into `severity` from 0 to 1
   - outcomes: a table that passes `outcomes.validate`
   - any other data series: describe it in `series/catalogue.py`, return a table that passes `series.validate`, and add the reader to `SOURCES` in `series/sources.py`. Prefer figures that are not seasonally adjusted, because adjusted ones are recalculated using later periods
   - markets: a class that follows `MarketSource` and never returns a quote later than `as_of`
5. **Keep download and parsing separate**, so parsing can be tested without the network.
6. **Handle publication delay.** State the `lag_days` callers should use. If values are revised after publication, say so in the docs, because a backtest on revised data looks better than it should.
7. **Test the parser** on a small sample file in `tests/`, including one malformed row. Commit a sample only if the terms allow redistribution.
8. Run the checks in `CLAUDE.md`.
