# Architecture

## The system

```mermaid
flowchart LR
    subgraph Sources
        FEMA[FEMA declarations]
        DOL[Unemployment claims]
        USDA[SNAP households and waivers]
        OTHER[BLS, BEA and Medicaid]
    end
    subgraph GitHub
        CODE[Code and docs]
        LOAD[Weekly load workflow]
    end
    subgraph Databricks
        TABLES[(workspace.forecaster)]
    end
    APP[Streamlit app]

    FEMA --> LOAD
    DOL --> LOAD
    USDA --> LOAD
    OTHER --> LOAD
    CODE --> LOAD
    LOAD -->|rebuilds tables| TABLES
    LOAD -->|adds forecasts| TABLES
    TABLES --> APP
    APP -->|approvals, answers, scenarios| TABLES
```

Loaded data is not committed to GitHub. The exceptions are the saved test results in
`app/backtest/` and the hand-kept list of SNAP rule changes. The app can also run from files downloaded with
`python -m forecaster.pull`, without Databricks.

## The forecasts in the app

SNAP households, the unemployment rate, unemployment claims and personal income are forecast from their own past figures. The weekly
load tests simple methods, picks one and saves the result with a range
([how](forecasts.md#the-base-case)). The Your own numbers page uses the same method on an upload,
tests public series against it ([how](forecasts.md#public-series-against-a-persons-own-figures)) and
stores nothing. Events and market probabilities play no part in these forecasts. The
[agreed design](forecast-ecosystem.md) for how events will is not built yet.

## The event pipeline

An event forecast keeps two questions apart, then combines them: how likely is the event, and what
would it do?

```mermaid
flowchart LR
    M[Prediction market] -->|probability| S[Scenario]
    T[Upcoming event] --> F[Find similar events]
    E[Past events] --> F
    O[Weekly outcomes known by the forecast date] --> L[Measure each past event against its baseline]
    E --> L
    F --> I[Estimate impact]
    L --> I
    I -->|low, mean, high| S
```

This pipeline runs today on synthetic data. It is not yet connected to the stored tables, the
app or a real market.

## How a backtest works

```mermaid
sequenceDiagram
    participant B as Backtest
    participant O as Outcomes
    participant I as Impact
    loop each event after the test start, oldest first
        B->>O: what was published before the week it began?
        O-->>B: history up to then
        B->>I: baseline and estimated impact
        I-->>B: forecast
        B->>O: what actually happened?
        O-->>B: following 6 weeks
        B->>B: record baseline error, model error, coverage
    end
```

## Parts

| Module | What it does |
| --- | --- |
| `types` | The shared formats: `Event`, `MarketQuote`, `Impact` |
| `events` | Turns FEMA declarations into events and finds similar ones |
| `outcomes` | Loads claims and SNAP households, checks the weekly format and hides unpublished weeks |
| `series` | One shared format and catalogue for every data series, and the loaders for new ones |
| `method`, `season` | Test simple forecasting methods on any series, pick one and give a range |
| `own_data` | Reads and forecasts an uploaded spreadsheet without storing it |
| `own_copy` | Changes a person's own copy of a shared forecast, and saves their choices to a file |
| `own_events` | Measures a person's own plans from past ones and adds the coming ones to the forecast |
| `assess` | Asks Claude to look over uploaded figures, read plans and suggest public series, and checks its answer |
| `causes` | Tests whether a public series improves the forecast of uploaded figures, and uses at most one |
| `markets` | Defines what a market connector must do. Only an in-memory one exists. |
| `targets` | The list of forecast series and how each is worded, combined and drawn |
| `forecasts` | Saves forecasts under [serial IDs](forecasts.md), with a base case and scenarios |
| `scenarios` | Suggested what-ifs, sized by [past figures](forecasts.md#scenarios), and answers to them |
| `assumptions` | Events a person can [approve into a base forecast](forecasts.md#assumptions), with their questions, answers and size |
| `checks` | Eight [checks](forecast-ecosystem.md#2-checks-for-events) on whether a kind of event moves a series, and their error rates on made-up histories |
| `impact` | Seasonal baseline, impact estimate and scenario |
| `backtest` | Replays past events, tests monthly forecasts with and without drivers, and scores probabilities |
| `download`, `pull` | Save the public files to disk |
| `warehouse` | Loads the files into Databricks |
| `dashboard`, `states` | Shape tables for the app, without any Streamlit code |

## How impact is estimated

1. **Baseline.** Demand in the same weeks a year earlier, scaled by how the last 8 weeks compare
   with the same 8 weeks a year before. This needs 60 weeks of history.
2. **Observed lift.** For each past event, actual demand over 6 weeks divided by its baseline,
   minus 1.
3. **Similar events.** Same category, scored by closeness in severity. Events in another region
   count half as much.
4. **Estimate.** The similarity-weighted average lift of up to 8 events. The range is their 10th
   to 90th percentile. Fewer than 3 usable events raises `NotEnoughHistory` instead of guessing.

## Rules the code must keep

- **No future data.** A forecast made on a date may use only what was published by that date.
  Pass `lag_days` when a source publishes late; it defaults to 0.
- **Always compare with the baseline.** A model that does not beat the seasonal baseline on
  unseen events is not an improvement.
- **Connectors are replaceable.** Nothing outside `markets` may depend on a particular
  prediction market.
