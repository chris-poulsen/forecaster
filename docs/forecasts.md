# Saved forecasts

Every forecast that is saved gets a serial ID, so that it can be named, found again and checked
against what happened. In the app, open a forecast from **Forecast**. **Versions** on its page
lists every one saved.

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
  same label. The weekly load and the app's Scenarios part both write, so do not answer while the load
  runs, or from two browsers at once. Nothing enforces this.

## Tables

In `workspace.forecaster`, or as CSV files in `data/forecasts/` on local data.

| Table | One row per | Columns |
| --- | --- | --- |
| `forecast_versions` | version | `number`, `ref`, `series`, `forecast_type`, `description`, `as_of`, `data_to`, `data_read_at`, `method`, `code_version`, `run_by`, `created`, `replaces`, `owner` |
| `forecast_cases` | base case or scenario | `ref`, `forecast_ref`, `kind`, `rank`, `title`, `description`, `made_by`, `created`, `label` |
| `forecast_values` | case, area and month | `case_ref`, `region`, `month`, `low`, `mid`, `high` |
| `scenario_answers` | answer to a suggested scenario | `scenario`, `version`, `answer`, `reviewer`, `answered`, `comment`, `starts`, `strength`, `forecast` |

`description` says why the version was saved, such as new SNAP figures. `run_by` is the GitHub
username of whoever started the load by hand, "Weekly load (automatic)" for the schedule, or the
`--by` name of a local run. Whether a version is the latest or has been replaced, and which cases
it has, are worked out when shown.

`ref` is a hidden code that joins the tables. `mid` is the estimate. For a base case `low` and
`high` come from past misses, and are empty in versions saved before 29 December 2026 or with too few
figures. For a scenario they are the range of past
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

Every weekly, monthly or quarterly series in the [catalogue](../src/forecaster/series/catalogue.py)
has one, except rules such as work-rule waivers. `targets.py` words four of them by hand and the rest
from the catalogue, so a new series needs no more code. Suggested sources get one after a person
approves them and they load. A price index is averaged over the four census regions, each counting
the same, and a state shows its region.

The weekly load saves a new one for each series when its stored figures change what it
would say: a new period, or a revision to a figure it uses. Running it again adds nothing. Numbers
are shared, so F-0001 may be SNAP and F-0002 unemployment.

[`method.py`](../src/forecaster/method.py) makes it, with the same steps for every series:

1. Forecast from up to 240 past dates with each method, seeing only the figures up to then.
2. Use the simplest method whose average miss is within 5% of the best.
3. Give a range from that method's past misses: the middle 80% at each step ahead.
4. Test the choice itself. At each past date, choose from the misses known by then.

| Method | What it does |
| --- | --- |
| `no-change-v1` | Holds the latest figure |
| `recent-average-v1` | Holds the average of the latest three months |
| `same-season-v1` | Holds the latest figure, adding back the usual swing with the time of year, taken from the middle of the last five years |
| `last-year-v2` | Repeats the last year, scaled by how recent figures compare with a year before them. Each further year is scaled again |

It needs weekly, monthly or quarterly figures. A miss is a share of the area's average over the year
before. A method that needs years of figures is tested only if a year of past dates (at least 12) is
left to test it: `same-season-v1` needs about five years and `last-year-v2` about two and a quarter.
With fewer than 12 past dates the answer is "no change" without a range.

**How the choice did.** One year ahead, except the unemployment rate, averaged over past dates and areas:

| Series | Used now | Miss | No change | Inside the range |
| --- | --- | --- | --- | --- |
| SNAP households | `no-change-v1` | 5.0% | 5.1% | 75% |
| Unemployment rate, 6 months ahead | `same-season-v1` | 10.3% | 14.0% | 74% |
| Unemployment claims | `same-season-v1` | 38.1% | 47.2% | 80% |
| Medicaid enrollment | `no-change-v1` | 4.6% | 3.8% | 74% |
| Medicaid benefits | `no-change-v1` | 8.1% | 8.2% | 80% |
| Personal income | `last-year-v2` | 2.4% | 4.4% | 86% |
| Government benefits | `last-year-v2` | 6.1% | 6.5% | 85% |

Medicaid enrollment did worse than "no change": it has few years, and most of them were the
pandemic freeze on removals and its end. Over two years SNAP's range held 71% and unemployment's
69%. Repeat this with `python -m forecaster.backtest.any_series`. Unemployment was tested on the
figures saved with the app's track record. Prices and employment have not been tried, because they need a
BLS key. Their first saved forecasts say how the method did.

**The fault in `last-year-v1`** ([#124](https://github.com/chris-poulsen/forecaster/issues/124)). It scaled by growth
once, so the second year of a monthly forecast fell back to the level of the first. Scaling each year
again changed its average miss two years ahead as follows:

| Series | `last-year-v1` | `last-year-v2` | No change |
| --- | --- | --- | --- |
| Synthetic steady growth, like rent | 2.0% | 0.3% | 3.8% |
| Personal income | 5.1% | 4.0% | 7.8% |
| Government benefits | 9.4% | 9.5% | 11.4% |
| SNAP households | 8.1% | 9.4% | 8.3% |
| Medicaid enrollment | 8.2% | 10.7% | 6.7% |
| Medicaid benefits | 12.9% | 14.9% | 14.0% |
| Unemployment rate | 24.4% | 31.1% | 22.2% |

It helps series that grow steadily and hurts those that turn, for which the tests pick another method.
Quarterly forecasts stop at a year, so the fault never reached them. Saved `last-year-v1` versions
stay as they were, marked with the fault.

All figures are the latest revisions, so real forecasts would do somewhat worse.

A base case starts after the latest period known. It covers 24 months of monthly figures, 52
weeks of weekly ones and 4 quarters of quarterly ones. A state with nothing in the six months before the latest figure is left out.
The `month` column of `forecast_values` holds the first day of the week, month or quarter.

The claims forecast starts from a single week, and weekly claims are noisy. Run on the figures to
14 December 2026, its 52 weeks added up to 14% less than the 52 before them.

A rate for all states is the 50 states and DC, weighted by labor
force. The range for all states adds up the states' ranges, which on past dates held 73% (SNAP) and
77% (unemployment) of outcomes over two years.

`as_of` is the day the figures were loaded, so nothing published later can be in the forecast.
To rebuild one, read `snap_households_history` (or `observations_history`) up to its `data_read_at`
([query](operations.md#weekly-data-load)).

### Assumptions

An approved assumption changes the base case. [`assumptions/`](../src/forecaster/assumptions) holds the
code, and each proposal is a file in its `library` folder. The reasons are in the
[design](forecast-ecosystem.md#3-the-assumptions-list).

1. **Size.** The number reached times the share affected, or else a percentage from past cases or
   official estimates. It is taken as a share of the last figures before the start.
2. **Timing.** The effect builds evenly from the start until the full effect. Only the part after the
   latest known figure is added.
3. **Range.** The ranges of several assumptions are added together, as if all could be wrong the same
   way. The result is combined with the forecast's own range as if unrelated (the square root of the
   sum of squares).
4. **Save.** The version holds `Base` and a second case, `Without assumptions`.

An approval keeps the exact answers it was given for. It stops counting if the proposal's file changes.
Approving in the app adds the assumption to the latest saved forecast straight away, without new
figures. The weekly load applies the same approvals. A scenario about the same event is not carried
over, because the base case already has it.

An even build-up and the same percentage in every state are simplifications. No assumption has been
scored against what happened yet.

### A person's own plans

For uploaded figures only (`src/forecaster/own_events.py`):

1. **Measure.** A past plan's size is how far its periods stood from the average of up to four
   undisturbed weeks (two months, one quarter) on each side. A period partly covered counts in part.
2. **Test.** With three or more, a kind counts only if each one was, on average, closer to the mean
   of those before it than to zero. With one or two it counts as weak evidence.
3. **Forecast.** Plans that count are taken out of the past, the usual method runs on what is left,
   and coming plans are put back. The range adds the doubt about a plan's size to the usual miss.

The reported miss is therefore apart from plans. On **synthetic** weekly histories (20 per row, three
years, a campaign of about two and a half weeks), with the miss during the coming campaign as a share
of the starting level:

| True effect | Past plans | Counted | Miss with plans | Without |
| --- | --- | --- | --- | --- |
| None | 4 | 15% of the time | 9.8% | 10.0% |
| None | 1 | Always | 9.5% | 7.7% |
| +10% | 4 | Always | 9.6% | 12.3% |
| +25% | 4 | Always | 8.7% | 21.7% |
| -30% | 4 | Always | 8.4% | 31.5% |

A single past plan with no real effect made the forecast slightly worse, which is why it is marked
as weak. No real plans have been tried.

### Public series against a person's own figures

For uploaded figures only, with series the person picks (`src/forecaster/causes.py`):

1. **Read the public series** as it had been published by each past date: how much its yearly growth
   had changed over the last quarter. No forecast of the public series is needed.
2. **Test.** Link that change to how far the usual method then missed, using at least two years of
   earlier dates, and correct the later forecasts with it. This takes about 3½ years of history.
3. **Use at most one.** A series must cut the average miss by more than 5% overall, and cut it in
   both halves of the test. The best one moves the forecast. The range keeps its width.

Four series were offered to **synthetic** histories (20 per row). In the lower rows, one of them
really moved the figures three months later:

| History | Real link | Used a series that did not matter | Used the right one | Miss, without and with |
| --- | --- | --- | --- | --- |
| 4 years, monthly | None | 0% | | 3.2%, 3.2% |
| 6 years, monthly | None | 0% | | 3.9%, 3.9% |
| 5 years, weekly | None | 10% | | 5.1%, 5.2% |
| 4 years, monthly | Strong | 0% | 45% | 11.5%, 10.6% |
| 6 years, monthly | Strong | 0% | 30% | 10.6%, 10.3% |
| 5 years, weekly | Strong | 0% | 25% | 13.4%, 12.7% |

So the test rarely uses a series that does not matter, but it misses most real links, and weaker
links nearly always. Asking for one year of earlier dates instead of two let more series through
that did not matter: up to 40% of the time with four years of months. On 14 states' real SNAP
figures, treated as if uploaded, a looser version of the test used none of claims, personal income
or Medicaid benefits at either of two dates.

## Scenarios

**How likely each one is.** Each event has a file in
[`src/forecaster/scenarios/likelihoods/`](../src/forecaster/scenarios/likelihoods/) with a low,
middle and high chance, what has to happen, by when, how the number was reached and quoted sources. Every
line that is not the base case shows it, and so does the `likelihood_percent` column of a download.
It never changes a forecast ([decision 21](decisions/0021-what-ifs-state-their-likelihood.md)). To
update one, ask Claude in the project: the `research-assumption` skill says how.

AI drafts suggestions as files in
[`src/forecaster/scenarios/library/`](../src/forecaster/scenarios/library/): the idea, why to
consider it, which past cases set its size and what it leaves out. A person answers each on the
**Try what-ifs** step of a forecast.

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

An event with no past case can use a published `[estimate]` instead ([decision 19](decisions/0019-scenarios-can-use-a-published-estimate.md)).
It builds evenly over `months`, with the same 0.5 to 1.5 range. States listed as `untouched` do not
change, and the others carry the whole effect. The source check looks for its quote.

| SNAP scenario | Past cases | Effect after 24 months |
| --- | --- | --- |
| A recession begins | 1990, 2001, 2007 | +19% (7% to 31%) |
| Another pandemic starts | COVID-19 | +25% |
| The fall since the 2025 SNAP law continues | 1996 welfare law, read from the same number of months in, trend kept | -14% |
| The proposed USDA eligibility rule takes effect | None. USDA's estimate, from October 2027 over 12 months | -16.9% (-8.5% to -25.4%), -15.5% by September 2028 |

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
- Drivers, such as claims, in the choice of method.
