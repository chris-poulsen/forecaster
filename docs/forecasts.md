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
  same label. Today only the weekly load writes.

## Tables

In `workspace.forecaster`, or as CSV files in `data/forecasts/` on local data.

| Table | One row per | Columns |
| --- | --- | --- |
| `forecast_versions` | version | `number`, `ref`, `series`, `forecast_type`, `description`, `as_of`, `data_to`, `data_read_at`, `method`, `code_version`, `run_by`, `created`, `replaces`, `owner` |
| `forecast_cases` | base case or scenario | `ref`, `forecast_ref`, `kind`, `rank`, `title`, `description`, `made_by`, `created`, `label` |
| `forecast_values` | case, area and month | `case_ref`, `region`, `month`, `low`, `mid`, `high` |

`description` says why the version was saved, such as new SNAP figures. `run_by` is the GitHub
username of whoever started the load by hand, "Weekly load (automatic)" for the schedule, or the
`--by` name of a local run. Whether a version is the latest or has been replaced, and which cases
it has, are worked out when shown.

`ref` is a hidden code that joins the tables. `mid` is the estimate. `low` and `high` are empty,
because no method can give a tested range yet. **Do not drop these tables: they cannot be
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

The weekly load saves a new one when the stored SNAP figures change what it would say: a new
month, or a revision to a state's latest figure. Running it again adds nothing.

The only method, `no-change-v1`, holds each state at its latest published figure for the 24 months
after the latest month known. A state with nothing in the six months before that is left out.
Since 2020, and over all years since 2000, no tested model has beaten it, though some did from
2000 to 2019. Only six months ahead have been tested.

`as_of` is the day the figures were loaded, so nothing published later can be in the forecast.
To rebuild one, read `snap_households_history` up to its `data_read_at`
([query](operations.md#weekly-data-load)).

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

- Scenarios themselves, and a way to write or answer them in the app. The app can show and
  compare them once saved. Saving one from the app needs write access to `forecast_cases` and
  `forecast_values`.
- Scores against the real figures.
- Ranges.
