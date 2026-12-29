# Saved forecasts

Every forecast that is saved gets a serial ID, so that it can be named, found again and checked
against what happened. In the app, **Forecasts** shows one version and **Versions** lists them all.

## IDs

| ID | Meaning |
| --- | --- |
| `F-0042` | One saved forecast: a series, and what was known when it was made |
| `F-0042 Base` | Its base case, the likeliest path. Exactly one |
| `F-0042 U1`, `U2` | Upsides: scenarios higher than the base case |
| `F-0042 D1`, `D2` | Downsides: scenarios lower than the base case |

Upside and downside describe direction only. For SNAP, an upside means more households.

- The direction is worked out from the values, never typed: the total over every area and month,
  against the base case's. A scenario that is higher in some months and lower in others goes by
  its total. One with the same total is refused.
- A scenario covers the same areas and months as its base case.
- Every case has a title and a description in plain words.
- Numbers only go up but may skip, because Databricks does not promise consecutive ones.
- Test runs get no number.

## Rules

- **A saved forecast never changes.** New figures or a new method make a new number, which names
  the one it replaces. Rows are only ever added.
- **Scenarios can be added later.** They do not change the base case. A corrected scenario is
  added again under the next label, and the old one stays.
- **A half-saved forecast is never read.** Values are written first and the forecast's own row,
  which gives it a number, last. A case added later is written the same way.
- **One writer at a time.** Two scenarios added to one forecast at the same moment could get the
  same label. The weekly load and the Scenarios page both write, so do not answer while the load
  runs, or from two browsers at once. Nothing enforces this.

## Tables

In `workspace.forecaster`, or as CSV files in `data/forecasts/` on local data.

| Table | One row per | Columns |
| --- | --- | --- |
| `forecast_versions` | version | `number`, `ref`, `series`, `forecast_type`, `description`, `as_of`, `data_to`, `data_read_at`, `method`, `code_version`, `run_by`, `created`, `replaces`, `owner` |
| `forecast_cases` | base case or scenario | `ref`, `forecast_ref`, `kind`, `rank`, `title`, `description`, `made_by`, `created`, `label` |
| `forecast_values` | case, area and month | `case_ref`, `region`, `month`, `low`, `mid`, `high` |
| `scenario_answers` | answer to a suggested scenario | `scenario`, `version`, `answer`, `reviewer`, `answered`, `comment`, `starts`, `strength`, `forecast` |

The **Versions** page shows the series's name and how often it is measured, both worked out from
`series`.

`description` says why the version was saved, such as new SNAP figures. `run_by` is the GitHub
username of whoever started the load by hand, "Weekly load (automatic)" for the schedule, or the
`--by` name of a local run. Whether a version is the latest or has been replaced, and which cases
it has, are worked out when shown.

`ref` is a hidden code that joins the tables. `mid` is the estimate. `low` and `high` are empty for a
base case, because no method can give a tested range yet. For a scenario they are the range of past
cases, or an assumption when there is only one. **Do not drop these tables: they cannot be
rebuilt** as they were.

The list of every ID and its description:

```sql
SELECT CONCAT('F-', LPAD(f.number, 4, '0'), ' ', c.label) AS id, c.kind, c.title, c.description,
       f.description AS version_description, f.run_by, f.as_of, f.data_to
FROM workspace.forecaster.forecast_versions f
JOIN workspace.forecaster.forecast_cases c ON c.forecast_ref = f.ref
ORDER BY f.number DESC, c.kind, c.rank
```

## The base case

The weekly load saves a new one for each forecast series when its stored figures change what it
would say: a new month, or a revision to a figure it uses. Running it again adds nothing. Numbers
are shared, so F-0001 may be SNAP and F-0002 unemployment.

Each series names its method in [`targets.py`](../src/forecaster/targets.py).

| Method | Series | What it does |
| --- | --- | --- |
| `no-change-v1` | SNAP households | Holds each state at its latest published figure. Since 2020, and over all years since 2000, no tested model has beaten it, though some did from 2000 to 2019 |
| `same-season-v1` | Unemployment rate | Holds each state's latest rate, adding back the usual swing of each month, taken from the middle of the last five years. From 1995 to 2026 it was off by 10.3%, against 14.9% for plain no change and 13.1% for the best model |

Both cover the 24 months after the latest month known, and a state with nothing in the six months
before that is left out. Only six months ahead have been tested. A rate for all states is the 50
states and DC, weighted by labor force.

`as_of` is the day the figures were loaded, so nothing published later can be in the forecast.
To rebuild one, read `snap_households_history` (or `observations_history`) up to its `data_read_at`
([query](operations.md#weekly-data-load)).

## Scenarios

AI drafts suggestions as files in
[`src/forecaster/scenarios/library/`](../src/forecaster/scenarios/library/): the idea, why to
consider it, which past cases set its size and what it leaves out. A person answers each on the
**Scenarios** page.

| Answer | Effect |
| --- | --- |
| Plan for it | Saved as the next U or D of the latest forecast, and added to each new one by the weekly load |
| I don't expect this | Kept with the comment. Not planned for |
| Possible, but I won't plan for it | The same, with a different meaning |

Answers are only ever added, and the latest counts. A suggestion waits for review again when its
file changes. A planned one is not carried over if it changed or its start has passed. Putting one
away does not remove a case already saved.

**Size.** For each past case, take the national figure of the series 0 to 24 months after it began,
as a change from that month. For SNAP, the trend of the year before is taken off. For
unemployment, the usual time-of-year swing is taken out first, measured only from earlier years. The middle is the average of the cases.
The range is the smallest and largest, or 0.5 to 1.5 times the middle for a single case. The result
multiplies the base case once, from the start month, by the same percentage in every state.

| SNAP scenario | Past cases | Effect after 24 months |
| --- | --- | --- |
| A recession begins | 1990, 2001, 2007 | +19% (7% to 31%) |
| Another pandemic starts | COVID-19 | +25% |
| The fall since the 2025 SNAP law continues | 1996 welfare law, read from the same number of months in, trend kept | -14% |

Unemployment has two: a recession (1990, 2001, 2007), about 47% above the base case after 24
months, and a pandemic (COVID-19), which peaks at over four times the base case and is 46% above it
after 24 months. These are shares of today's rate, not points.

These are what followed past events, not proof of what the events caused, and are not tested as
forecasts. After 2001 and 2007 SNAP rules also loosened, and the economy explains only part of the
fall after 1996.

## Using it from code

```python
from forecaster import forecasts

forecasts.save(
    store,
    values,
    series=...,
    forecast_type=...,
    method=...,
    description=...,  # why this version was saved
    case_title=...,
    case_description=...,
    data_to=...,
    data_read_at=...,
    run_by=...,
)  # a new F- number with its base case
forecasts.add_scenario(store, 42, values, title=..., description=..., made_by=...)  # U or D
forecasts.find(store, 42)
```

`values` has the columns `region`, `month` (the first day) and `mid`, and optionally `low` and
`high`. `store` is `forecasts.FileStore(folder)` or `forecasts.TableStore(connect, schema)`.
Code is in [`src/forecaster/forecasts/`](../src/forecaster/forecasts/).

## Not built yet

- Suggestions on a schedule, which need a paid Claude API key, and scenarios a person describes
  in their own words.
- Effects that differ by state.
- Scores against the real figures.
- Ranges.
