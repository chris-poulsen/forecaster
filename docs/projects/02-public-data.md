# 2. Public data pipeline

**Status:** Built

## What

Loaders for FEMA disaster declarations, weekly unemployment claims and monthly SNAP households,
and a weekly workflow that puts them into Databricks.

## Why

The idea has to be tested on real events and real demand. We found no long public record of
the demand we ultimately care about, so public outcomes stand in
([decision 2](../decisions/0002-backtest-on-public-data-first.md)). Free Edition limits internet
access, so GitHub Actions does the downloading
([decision 3](../decisions/0003-load-databricks-from-github-actions.md)).

## What happened

All on 24 December 2026.

- [#13](https://github.com/chris-poulsen/forecaster/pull/13): FEMA and claims loaders, giving
  4,808 events and 113,014 state weeks. FEMA declarations of unknown extent had been treated as
  statewide; this was fixed before merging.
- [#14](https://github.com/chris-poulsen/forecaster/pull/14): weekly load into Databricks. A first
  run stayed silent for 18 minutes and was cancelled. The cause is unknown; the load now reports
  each stage and has time limits. A later run succeeded.
- [#16](https://github.com/chris-poulsen/forecaster/pull/16): SNAP households, the outcome we
  intend to forecast. 24,115 rows loaded, and the September 2026 national total matched USDA's
  monthly file.

## Where it stands

All four tables have been loaded from test runs on feature branches. No scheduled run from `main`
had happened when this page was written. The load now keeps every version of a figure it sees
([decision 4](../decisions/0004-keep-every-version-seen.md)); versions from before the first
recorded load are lost.
