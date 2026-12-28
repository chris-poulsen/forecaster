# 9. Forecast IDs

**Status:** Built. The first ID in Databricks comes with the first weekly load after merging
([issue #51](https://github.com/chris-poulsen/forecaster/issues/51),
[milestone](https://github.com/chris-poulsen/forecaster/milestone/4))

## What

Save forecasts under serial IDs, each with a base case and room for upside and downside
scenarios, and show them in the app. How it works: [saved forecasts](../forecasts.md).

## Why

Scenarios, the next project, need a saved base case to compare with. Saved forecasts also start a
track record on months nobody has seen.

## What happened

**28 December 2026, asked for as its own project before scenarios.** Base is the likeliest path,
upsides are higher and downsides lower, with as many of each as needed. The design is in
[decision 7](../decisions/0007-serial-ids-for-saved-forecasts.md).

**28 December 2026, built.** Three tables, a base case saved by the weekly load, and a Forecasts
page. On local data the first base case covers two years from October 2026. It was checked with
made-up scenarios, which were not kept.

**28 December 2026, versions.** Each version now has its own row with a description, type and who
ran it, listed on a Versions page.

## Where it stands

| Task | State |
| --- | --- |
| Tables, IDs and direction of scenarios | Built |
| Base case saved by the weekly load | Built, not yet run against Databricks |
| Forecasts and Versions pages | Built |
| Scores against real figures | Not started |
| Scenarios | [Project 10](10-scenarios.md) |
