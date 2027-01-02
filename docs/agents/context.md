# Agent context

Condensed map for agents. Code wins over this page; fix the page if they disagree.

## State

- Real: loaders (FEMA, claims, SNAP, BLS, BEA, Medicaid, SNAP waivers), SNAP rule changes list, weekly Databricks load, explorer app with SNAP and unemployment backtest results in each forecast's Track record, saved forecasts with serial IDs, whose base case and range come from `method.py` (decision 0010).
- Forecast series: every weekly, monthly or quarterly one in the catalogue except the topic "benefit rules" (`targets.TARGETS`, decisions 0009, 0012 and 0015). Four have wording of their own (`targets.FEATURED`); the rest are worded by `targets.described`. All use the one method in `method.py`. SNAP and the unemployment rate have scenarios and a track record. Stories cover SNAP only.
- Suggested sources (decision 0013): three AI-drafted, in `suggestions/library/`. Nothing downloads until a person approves it; decisions live in `source_approvals`. No forecast uses them.
- Synthetic only: impact estimate, scenario, backtest, demo.
- Real but not good enough to use: monthly SNAP backtest. "No change" beats every model since 2020.
- Absent: market connectors, scheduled scenario suggestions, forecast scores, drivers in the base case, news, a forecast's own approval of the stories it uses.
- Stories (decision 0006): four, approved 27 December 2026. AI drafts; approvals live in the `story_approvals` table, not in Git. No live forecast reads stories. Tested in `backtest/stories.py`: phases made SNAP forecasts worse.
- Agreed but not built (decisions 0015 to 0017, `docs/forecast-ecosystem.md`): using an event that passed its checks in a forecast, scoring assumptions on their review date, using a link between series in a forecast. Research from the app is not built either.
- Assumptions (decisions 0015 and 0017): two proposed, for Medicaid and SNAP. Approvals live in `assumption_decisions`, not in Git. Counts and amounts by state only.
- Research (decision 0018): done in the Claude project with the `research-assumption` skill, when the owner asks. Answers are in `assumptions/research/`, stay out of an assumption's `version`, and wait for approval. `check_sources` runs on pull requests and needs the network. `assumptions/accuracy/` holds two sealed-key tests of research (`score.py`, `before.py`); do not edit their answers or estimates.
- Event checks: 66 pairs of 6 kinds of event and 11 series, scored by the weekly load into `event_scorecards` and shown on **Event checks**. 36 tested locally, one passed (shutdowns and claims around Washington, DC). No forecast uses them.
- Links between series: 14 with reasons, scored by the weekly load into `series_links` and shown on **Series links**. All 14 were in the first load on 30 December 2026, and none helped. No forecast uses them.
- Scenarios (decision 0008): six AI-drafted what-ifs (four SNAP, two unemployment). Past figures or a quoted published estimate (decision 0019) set the size, never AI. Answers live in the `scenario_answers` table. Not related to the synthetic `impact/scenario.py`.
- Likelihoods (decision 0021): one researched chance per what-if event, shown on every line that is not the base case. Never changes a forecast. Every scenario needs one (tested). Answers are optional. A forecast has at most five what-ifs, each drawn apart in its own color (`app/what_if_colors.py`).
- Guided tour (`docs/guided-tour.md`): stops are in `app/tour.py`, written to `docs/tour.md` by `python app/export_tour.py`. `tests/test_tour.py` fails if a stop's `key` is gone or a new page is neither a stop nor in `SKIPPED`. A stop never asks a visitor to save or approve.
- Progress and next steps: `docs/projects/README.md`.

## Map (`src/forecaster/`)

| Path | Key symbols |
| --- | --- |
| `targets.py` | `Target` (`frequency`, `ahead`, `period(day)`, `format`), `TARGETS`, `history(observations, target)`, `actual(outcomes, target, state)`, `combine(values, target, state, weights)`; rates are weighted by labor force and need a `weight` column |
| `method.py` | `prepare(table, frequency)`, `run(history, frequency, steps)` -> `Result(method, values, misses, tested)`, `METHODS`: tests simple methods on any series, picks one, gives an 80% range. Also takes `day`: a year is 364 days, "no change" repeats the last week (`DAILY` has the wording). No daily series is loaded yet |
| `own_data.py` | `read_table`, `columns`, `check` -> `Figures`, `forecast` -> `Version`, `to_file`, `from_file`: figures a person uploads; raises `Problem` with text to show. Never store, cache or log them (decision 0011) |
| `own_copy.py` | `Copy`, `Choice`, `OwnChange`, `start`, `refresh`, `forecast`, `to_file`, `from_file`: a person's own changes to a shared forecast. Session and file only, and never saved to a store |
| `own_events.py` | `Event`, `share`, `effects`, `forecast` -> `Outcome`: a person's own plans, measured from past ones of the same kind. `own_data` calls it and saves the result |
| `assess.py` | `ask(send, plan, state, today, document)` -> `Assessment`, `request`, `facts`, `read_answer`, `read_document`: Claude's part of uploads (decision 0014). Never tell it a test result; tests use a stand-in `send` |
| `causes.py` | `offered()`, `standing(values, series, dates)`, `adjust(history, frequency, chosen, values, public)` -> `Outcome(values, causes)`, `figures_for(observations, series, state)`: tests public series on uploaded figures, as published by each past date, and uses at most one. `own_events.forecast` calls it |
| `bends.py` | `moves(line, history, frequency, method_id, rate)` -> `Note`s saying why a forecast rises or falls; `app/bend_notes.py` draws them. It never names an outside event as a cause |
| `areas.py` | `level_of(code)`, `state_of`, `name_of`, `within(state)`: state, county and city codes; lists in `areas_lists/` (decision 0022) |
| `season.py` | `factors(history, frequency)`, `carry_forward(history, ahead, frequency)`: usual swing, median of 5 years; `CYCLE`, `STEP` by frequency |
| `backtest/any_series.py` | tries `method.run` on every local series |
| `suggestions/` | `Suggestion`, `load_all()`, `parse`, `approved(suggestions, decisions)`, `hidden(ids)`, `FileStore`, `TableStore`; one TOML file per suggestion in `library/`, which also describes its series |
| `types.py` | `Event(id, category, region, start, severity 0..1)`, `MarketQuote(..., as_of tz-aware)`, `Impact(low, mean, high, similar_event_ids)` |
| `events/fema.py` | `fetch(path)`, `parse(df, as_of=None)`, `load(path, as_of=None)`, `severity(areas)` |
| `events/policy.py` | `load(path=LIST, as_of=None)`, `PolicyChange`; reads `snap_policy.csv`, edited by hand |
| `events/rules.py` | `fetch(path)`, `load(path, as_of=None)`, `Rule(id, published, starts, kind, title)`; Federal Register, nutrition rules only; `starts` is not proof that it took effect |
| `stories/story.py` | `Story`, `StoryEvent(known, starts, signal, binding, region, series, owner)`, `Channel`, `Correction`, `AssumedEvent`, `from_policy`, `from_fema`, `load_all()`; one TOML file per story in `stories/library/` |
| `stories/phases.py` | `phases(story, as_of, region)`; `CONFIRM_DAYS`, `SETTLE_DAYS`, `FADE_DAYS` |
| `stories/approvals.py` | `Approval`, `version(story, as_of)`, `is_approved(approvals, story, as_of, forecast=None)`; append-only |
| `stories/store.py` | `FileStore(path)`, `TableStore(connect, table)`: `read()`, `add(approvals)`; `warehouse.APPROVALS` is created by the load and written by the app |
| `forecasts/record.py` | `Forecast`, `Case(kind, rank, label)`, `forecast_id`; see `docs/forecasts.md` |
| `forecasts/book.py` | `save(store, values, ...)`, `add_scenario(store, number, values, title, description, made_by)`, `find`, `direction` |
| `forecasts/store.py` | `FileStore(folder)`, `TableStore(connect, schema)`; append-only; the load creates the tables |
| `forecasts/base.py` | `update(store, outcomes, read_at, run_by, target, approved)`, `reapply(store, outcomes, run_by, target, approved)` (same figures, new approvals), `saved_values(store, forecast)` -> with, without, case; `python -m forecaster.forecasts` |
| `assumptions/` | `load_all()`, `current(assumption, added)` -> answers, `active(assumptions, added, decisions, series, as_of)` -> `Approved`, `apply(chosen, values, outcomes, data_to)`, `status`, `overlapped`; `FileStore`, `TableStore`; one TOML file per proposal in `library/`. `proposal.py`: changes people send (decision 0020). Use `listed(store)`, not `load_all()`, wherever approvals matter |
| `checks/` | `load_all()` -> `Link`s, `find(declarations)` -> `Case`s, `run(link, history, frequency, cases, lag_days, as_of)` -> `Scorecard`, `grid.score_all(read, declarations, failed)`, `one_off.needs()`, `made_up.rates()` |
| `links/` | `load_all()` -> `Link`s, `overlaps()`, `replay(history, frequency)` once per follower, `run(link, replay, driver, follower_lag, driver_lag)` -> `Score`, `by_date()`, `score_all(read, failed)`, `made_up.rates()` |
| `scenarios/scenario.py` | `Scenario`, `load_all()`, `effect(scenario, outcomes, data_to)`, `apply(scenario, base, outcomes, data_to, starts, strength)`; one TOML file per scenario in `scenarios/library/` |
| `scenarios/answers.py` | `plan`, `put_away`, `is_waiting`, `carry_over(store, forecast, scenarios, outcomes)` (run by the load); answers go through `store.add_answer` |
| `scenarios/likelihood.py` | `Likelihood`, `load_likelihoods()` by scenario ID, `of_saved(series, title)`; one TOML file per event in `scenarios/likelihoods/` |
| `events/similarity.py` | `find_similar(target, candidates, limit)`; `SEVERITY_SCALE`, `OTHER_REGION_WEIGHT` |
| `outcomes/weekly.py` | `validate`, `known_as_of(df, as_of, lag_days=0)`, `region_series`, `week_start` |
| `outcomes/claims.py` | `fetch`, `parse`, `load`; `LAG_DAYS = 10`; weekly |
| `outcomes/snap.py` | `fetch`, `parse_rows`, `parse`, `load`; monthly; no lag constant |
| `outcomes/synthetic.py` | `make_dataset`, `true_lift`, `upcoming_storm` |
| `markets/base.py` | `MarketSource.quote(market_id, as_of)`, `InMemoryMarket` |
| `impact/baseline.py` | `seasonal_baseline(history, weeks)`, `NotEnoughHistory` |
| `impact/estimate.py` | `estimate_impact(target, past_events, outcomes, as_of, weeks=6, similar=8, lag_days=0)`, `observed_lift`; `MIN_SIMILAR = 3` |
| `impact/scenario.py` | `Scenario(quote, impact, weeks)` |
| `backtest/` | `run_backtest(events, outcomes, test_from, weeks=6, lag_days=0)`, `brier_score` |
| `backtest/monthly.py` | `Model(drivers, stories, corrects)`, `prepare`, `score`, `run_monthly_backtest(observations, target, models, first, test_from, stories=())`, `MonthlyBacktest.errors(start, end)`, `monthly_baseline` |
| `backtest/snap.py` | `python -m forecaster.backtest.snap`; needs the files from `pull` |
| `backtest/stories.py` | `python -m forecaster.backtest.stories`; with and without stories, and against stories at wrong dates; about 3 minutes |
| `stories/inputs.py` | `phase_inputs(stories, days)`: 1 or 0 for each story being active or easing |
| `series/catalogue.py` | `CATALOGUE`, `Series(id, name, unit, frequency, lag_days, category, source, terms_url, area, combine, notice)`, `CATEGORIES` |
| `series/library.py` | `search(query, topics)`, `values(observations, series, state)` (one state or national), `since_start(lines)`, `choose`, `slots`; names no series, so a catalogue entry is enough for the library and Compare pages |
| `series/observations.py` | `validate`, `from_outcomes(series, df, period)`, `for_state(df, series, state)` (falls back to the census region), `known_as_of(df, as_of)` (delay from the catalogue) |
| `series/sources.py` | `SOURCES`, `collect(folder)`: one failing source does not stop the others |
| `series/bls.py` | `fetch` (needs `BLS_API_KEY`), `parse`, `load`; not seasonally adjusted |
| `series/bea.py` | `fetch(folder)`, `parse(table, lines)`, `load(folder)`; quarterly and yearly |
| `series/medicaid.py` | `fetch(path)`, `parse(table)`, `load(path)`; monthly since June 2017 |
| `series/waivers.py` | `fetch(folder)`, `parse(text)`, `load(folder)`; `REPORTS` lists file names by fiscal quarter |
| `warehouse.py` | `prepare`, `load`, `record_versions`, `load_observations`, `SCHEMA = "workspace.forecaster"`, `SMALLEST_SHARE = 0.9` |
| `dashboard.py` | `total_series`, `change`, `event_ledger` (disasters only), `all_events` (those, story events, SNAP rule changes and federal rules, for the Events page), `events_by_period`, `replacements` (which rule dates were moved; use it wherever one is shown), `to_come` |

Outside the package, in `app/`:

| File | What it holds |
| --- | --- |
| `streamlit_app.py` | The menu (`MENU`: areas, their pages and addresses), the header, reading of data, and the Trends and Events pages |
| `shell.py` | What every page shares: styles, `row`, `badge`, `headline`, `in_words`, `moved`, the state in the address, the remembered name. Containers get their look from their `key`, such as `card`, `row_` and `_isopen` |
| `answers.py` | People's decisions, read once and kept. Call `clear()` after saving one |
| `home_view.py` | Home: figures, what waits for a person (`waiting`), what is coming up |
| `workflow_view.py` | One forecast at `/forecast?series=<id>&step=<step>`. Steps: `base`, `weigh`, `what-ifs`, `use`, and `your-copy`, `track-record`, `versions` |
| `workspace_view.py` | All forecasts |
| `forecasts_view.py` | Reads and charts saved forecasts, for every page that shows one |
| `assumptions_view.py` | `show` is Open questions in Research, `weigh` is the forecast step with the approval |
| `what_if_colors.py` | One fixed color per what-if, checked for color blindness. Five at most |
| `scenarios_view.py`, `backtest_view.py`, `versions_view.py` | The what-ifs step, the track record and the versions |
| `stories_view.py` | `show` is Stories in Learn, `reviews` is Story reviews in Research |
| `compare_view.py`, `library_view.py`, `checks_view.py`, `links_view.py` | The other Learn pages |
| `suggestions_view.py` | Data sources in Research |
| `copy_view.py` | The `your-copy` step |
| `upload_view.py`, `assess_view.py` | Your own numbers, session only, and its Claude part with the limits on use |
| `how_it_works.py` | Plain-language page, ending with Under the hood. Update it when the logic changes |
| `tour.py` | The guided tour: `STOPS`, `SKIPPED`, its card and button. `export_tour.py` writes `docs/tour.md` |
| `series_look.py`, `static/` | Icons of each series; the logo and the font |

Also `app/export_backtest.py` (writes `app/backtest/*.csv`), `.github/workflows/{tests,weekly-load}.yml`.

## Data shapes

| Table | Columns | Region key |
| --- | --- | --- |
| weekly outcome | `region, week (Monday), value > 0` | state code |
| SNAP | `region, month, value` | state code |
| `observations` | `series, region, period (first day of the week, month, quarter or year), value`; every series, long format | state code, or `northeast`, `midwest`, `south`, `west` when `Series.area` is `census region` |
| `fema_events` | `id (fema-{incidentId}-{state}), category, region, start, severity` | state code |
| `fema_declarations` | raw FEMA columns, all STRING | `state` |

County and city figures have `series, level, region (FIPS), period, value` and pass
`series.validate_local`. They are never mixed into `observations`. The weekly load writes
`local_observations` (`series/local.py`, where `FREQUENCIES` can differ from the catalogue: county
income and poverty are yearly) and `fema_county_events` (`id, county, category, start, declared`). The Map page
(`app/map_view.py`) reads `local_observations`, or `data/local_observations.csv` from
`forecaster.pull`.
Trends and the page of one forecast can show one county (`app/county_view.py`). A county forecast of
the unemployment rate or employment is made on request with `forecasts.base.forecast`, and is never
saved. County SNAP has January and July only, so do not fill the months between.

Databricks tables add `loaded_at`. Declarations, claims and SNAP also have a `_history` table, as does `observations`:
key and value columns, `seen_at`, `removed`. It is append-only and cannot be rebuilt.

## Invariants

- No data published after `as_of`. Test by changing future values and expecting the same forecast.
- Report baseline error beside model error.
- Label synthetic results.
- Saved forecasts are never changed or deleted. Upside or downside comes from the values.
- Public repo: no credentials, personal records, private organization data or restricted data.
- No Kalshi or Polymarket connector until `docs/data-sources.md` records written permission.
- Tests make no network calls.

## Traps

- Connecticut has two sets of county codes: eight counties and, from 2022, nine planning regions.
  A county source may use either, so check before matching them.

- On screen, code's "story" is an "event timeline", a "base case" is the "main forecast" and a "series"
  is a "figure". Addresses, keys and saved data keep the old names.
- App tests run without a browser, so they do not see styles. After a change to `shell.STYLE`, look at a page in light, dark and at a phone's width.
- Any edit to an assumption's TOML file ends its approval. A person's added answer does not, but needs
  a new approval to count.
- `Case.kind` can be `without`: the base case before assumptions. It has rank 0 and is not a scenario.
- An assumption and a scenario about the same event must be linked with `overlaps`.
- Commit a link's file in `checks/library` before running any test of it. Do not adjust `checks/score.py` settings after seeing real results. A new forecast series needs a link for each kind of event, or a test fails. If a check changes, rerun `python app/export_checks.py --rates`.

- `transfer_receipts` includes SNAP benefits, so it cannot be used to explain SNAP.
- In forecast tables and `targets`, `month` is the first day of the period, which may be a week or a
  quarter. Scenarios and `backtest/monthly.py` work only for monthly series.
- Two functions are named `known_as_of`: `outcomes` takes `lag_days`, `series` reads the
  catalogue.
- `medicaid_enrollment` is people each month, and `medicaid_benefits` is spending each quarter.
  Removals were frozen from March 2020 to March 2023.
- A failing "SNAP waivers" source usually means a new report has an unexpected file name. Add it
  to `waivers.REPORTS`.
- `snap_time_limit_waiver` had little effect while the limit was suspended, April 2020 to June
  2023.
- `Series.combine` says how areas make a national figure. A rate needs `weight` and an entry in
  `targets.FEATURED`. An "average" counts every area the same.
- The app reads `FEATURED` series when it starts and the others when a page needs them. The
  Forecasts list reads only their last five years.
- A suggested source is in `TARGETS` before approval, with no figures. Pages must hide it.
- `Series.notice` holds words the publisher requires; Compare shows them.
- The list of compared series is `st.session_state["compared"]`, which is unset until someone
  chooses. Compare then starts with the first of `compare_view.SETS`. The library table takes a new
  key after every tick, so that a tick never lands on another row.
- New series go in `observations` only. Claims and SNAP also have their own tables because the
  app reads them.

- `version` changes with every phase, including one caused by time passing. The story then shows as
  changed and `is_approved` is false until someone reviews it again. Decide what a forecast should
  do in between before connecting stories to one.
- Story phases are never written in the TOML file. Do not tune the day limits to improve one
  story. `Story.corrections` is for charts only; no forecast or backtest may read it.
- The four stories have been tested on SNAP to September 2026. Another encoding tried on the same months
  needs confirming on new ones. The gain since July 2025 rests on one month, January 2019.
- `Story.drafted` is when the story was chosen. A backtest over earlier dates has that hindsight.
- `snap_policy.csv` keeps what was known at each date, so a changed plan has two rows. The state
  share of benefits starts in October 2029, not 2027 (`state-benefit-share-delayed`), and the 2025
  end of job shortage waivers was reversed (`job-shortage-waivers-restored`).
- `StoryEvent.known` is the first day the public could have known. When unsure, use a later day.
- `lag_days` defaults to 0. Pass `claims.LAG_DAYS` for claims.
- FEMA `as_of` filters declaration rows, not county additions, so severity can include later
  information.
- `run_backtest` takes finished `Event` objects and forecasts at the week each began. Events
  parsed without `as_of` carry category and severity that may not have been known then, and
  declarations can come after the incident starts. Resolve this before trusting a real backtest.
- Claims and SNAP are latest revisions, not what was published at the time. The `_history`
  tables hold versions seen since December 2026. `seen_at` is the load time, not the
  publication date, and no forecast code reads them yet.
- Claims drop zero weeks; gaps raise `NotEnoughHistory`. The baseline needs 60 unbroken weeks.
- SNAP cannot go into `run_backtest`: it is monthly. Use `run_monthly_backtest`, and report the
  "no change" forecast beside the baseline, because it is harder to beat.
- Results to September 2026 have been seen, so they are no longer an untouched test period.
- Overlapping events are not separated. 2020 and 2021 distort baselines.
- Light and dark colors live in `.streamlit/config.toml` and again in the `STYLE` CSS of the
  app (card color matches `secondaryBackgroundColor`). Change both, and check both modes.
- The Track record part draws saved files. After a change to the SNAP backtest or its data, run
  `python -m forecaster.pull` (with `BLS_API_KEY` for unemployment) and `python app/export_backtest.py`, and commit `app/backtest/`.
- For all states use `targets.actual`, never a sum, because a series may be a rate.
- `dashboard.total_series` trims recent periods when states are missing.
- The hosted app updates its files without restarting. `app/fresh.py` drops the project's modules
  when a file changes, and has to be called before they are imported.
- The app inserts `src/` into `sys.path` and has its own `app/requirements.txt`. A new package
  dependency must be added there too.

- `CATALOGUE` includes suggested series, approved or not. Pages that list series pass
  `hidden_series()` to leave out the rest.

## Commands

```bash
pip install -e ".[dev]"
ruff check . && ruff format --check .
pytest
python -m forecaster.demo    # synthetic
python -m forecaster.pull    # network; writes data/
```

## Read next

| Task | Read |
| --- | --- |
| Add or change a data source | `docs/data-sources.md`, skill `add-data-source` |
| Suggest a data source for approval | skill `suggest-data-source` |
| Change baseline, similarity or estimate | `docs/architecture.md`, skill `check-backtest` |
| Change the load or app hosting | `docs/operations.md`, decision 0003 |
| Work on base forecasts, events, assumptions, links or the research agent | `docs/forecast-ecosystem.md`, `docs/projects/14-forecast-ecosystem.md` |
| Choose between designs | `docs/decisions/README.md`, skill `record-decision` |
