# Architecture

The package answers two questions separately, then combines them: how likely is an event, and what would it do to demand?

```mermaid
flowchart LR
    M[Prediction market] -->|probability| S[Scenario]
    E[Past events] --> F[Find similar events]
    O[Weekly outcomes] --> I[Estimate impact]
    F --> I
    I -->|low, mean, high| S
    E --> B[Backtest]
    O --> B
    I --> B
```

## Parts

| Module | Input | Output |
| --- | --- | --- |
| `markets` | A market ID and a time | The latest `MarketQuote` at or before that time |
| `events` | A target `Event` and past events | Similar events, most similar first |
| `outcomes` | A table with `region`, `week` and `value` | The same table, checked and limited to what was published by a given date |
| `impact` | A target event, past events and outcomes | An `Impact`: the change in demand as a fraction of the baseline |
| `backtest` | Events, outcomes and a start date | Errors for the baseline and the model, event by event |

The shared formats are in [`types.py`](../src/forecaster/types.py) and [`outcomes/weekly.py`](../src/forecaster/outcomes/weekly.py).

## How impact is estimated

1. **Baseline.** Demand in the same weeks a year earlier, scaled by how the last 8 weeks compare with the same 8 weeks a year before. This needs 60 weeks of history.
2. **Observed lift.** For each past event, actual demand over 6 weeks divided by its baseline, minus 1.
3. **Similar events.** Same category, scored by closeness in severity. Events in another region count half as much.
4. **Estimate.** The similarity-weighted average lift of up to 8 events. The range is their 10th to 90th percentile. Fewer than 3 usable events raises `NotEnoughHistory` instead of guessing.

## Where data lives

GitHub holds code only. Every Friday the [Weekly load](../.github/workflows/weekly-load.yml) workflow downloads the public sources and runs `forecaster.warehouse`, which rebuilds four tables in Databricks:

| Table in `workspace.forecaster` | One row per |
| --- | --- |
| `fema_declarations` | declaration and county, as FEMA publishes it |
| `fema_events` | incident and state, the `Event` format |
| `unemployment_claims` | state and week, the outcome format |
| `snap_households` | state and month |

Each row has `loaded_at`. A table is not replaced if the new file has less than 90% of its rows. The workflow reads the secrets `DATABRICKS_HOST`, `DATABRICKS_HTTP_PATH` and `DATABRICKS_TOKEN`. The token expires, so replace it before it does.

GitHub turns off scheduled workflows in a public repository after 60 days without activity. Turn it back on from the Actions tab.

## The app

`app/streamlit_app.py` shows SNAP households, claims and FEMA events. **Analyze** has a chart and an events ledger. **Forecast** is a placeholder. Table shaping lives in `forecaster.dashboard`, so it can be tested without Streamlit.

To deploy it on [Streamlit Community Cloud](https://share.streamlit.io), create an app from this repository with `app/streamlit_app.py` as the main file, and add `DATABRICKS_HOST`, `DATABRICKS_HTTP_PATH` and `DATABRICKS_TOKEN` under Advanced settings, Secrets, as `NAME = "value"` lines. The app only reads, so give it its own token with read-only SQL access. Data is cached for six hours.

## Rules the code must keep

- **No future data.** A forecast made on a date may use only what was published by that date. Pass `lag_days` when a source publishes late.
- **Always compare with the baseline.** A model that does not beat the seasonal baseline on unseen events is not an improvement.
- **Connectors are replaceable.** Nothing outside `markets` may depend on a particular prediction market.
