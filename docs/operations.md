# Operations

## Weekly data load

The [Weekly load](../.github/workflows/weekly-load.yml) workflow runs on Fridays at 14:17 UTC.
You can also start it by hand from the Actions tab.

It downloads the public sources (FEMA, unemployment claims, SNAP households and waivers, BLS, BEA
and Medicaid) and writes these tables in `workspace.forecaster`:

| Table | One row per |
| --- | --- |
| `fema_declarations` | declaration and county, as FEMA publishes it |
| `fema_events` | incident and state |
| `unemployment_claims` | state and week |
| `snap_households` | state and month |
| `series` | data series: its unit, frequency, publication delay, category and terms |
| `snap_policy_changes` | national SNAP rule changes, from the list in the code |
| `federal_rules` | federal nutrition rule or proposal, from the Federal Register |
| `story_approvals` | decision about a story: who, when, and yes or no. Written by the app and never rebuilt |
| `source_approvals` | decision about a suggested data source. Written by the app and never rebuilt |
| `assumption_decisions`, `assumption_answers` | approvals of assumptions, and answers people add to their questions. Written by the app and never rebuilt |
| `assumption_proposals` | changes that people proposed for the shared list. Written by the app and never rebuilt |
| `event_scorecards` | the result of every event check, one row per pair, as JSON. Rebuilt by each load, after the forecasts |
| `series_links` | the test of every link between two series, one row per link, as JSON. Rebuilt by each load |
| `observations` | series, region and period, for every series in `series` |
| `local_observations` | series, county and period ([county figures](data-sources.md#county-figures)) |
| `fema_county_events` | incident and county |
| `forecast_versions`, `forecast_cases`, `forecast_values`, `scenario_answers` | saved forecasts, and answers to suggested scenarios. Added to, never rebuilt ([saved forecasts](forecasts.md)) |

`observations` is the shared table that forecasts will use. Claims and SNAP are in it as well as
in their own tables, which the app still reads. If a source fails, or a series arrives with far
fewer rows, its stored rows are kept, the other series are loaded, and the run ends as failed
with the reason. The log ends with the rows, areas and dates held for each series.

Five history tables keep every version of a row that a load has seen:
`fema_declarations_history`, `unemployment_claims_history`, `snap_households_history`,
`observations_history` and `local_observations_history`.
Each load adds the rows that are new or changed, and marks rows the source no longer lists as
`removed`. Nothing in them is overwritten, so **do not drop them: they cannot be rebuilt**. FEMA
events have no history of their own because they are worked out from the declarations.

`seen_at` is when a load first saw a version, not when the source published it. Everything
already published before the first recorded load shares that load's date.

To see SNAP households as they stood on a date:

```sql
SELECT region, month, value
FROM (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY region, month ORDER BY seen_at DESC) AS age
  FROM workspace.forecaster.snap_households_history
  WHERE seen_at <= '2027-03-01'
)
WHERE age = 1 AND NOT removed
```

In the main tables, each row has a `loaded_at` time. Every table is rebuilt from the full file, so running the load
again is safe.

County figures load last, so that a slow county source holds up nothing else. The log says how many
seconds they took. County unemployment uses about 130 of the 500 requests BLS allows a day.

It needs three repository secrets: `DATABRICKS_HOST`, `DATABRICKS_HTTP_PATH` and
`DATABRICKS_TOKEN`.

After loading, it saves a new forecast for each forecast series whose figures changed it. A forecast that fails to
save does not stop the load, but the run ends as failed with the reason. To save the first one
without waiting for Friday, run the workflow by hand.

The load also downloads each suggested source that a person has approved, and no others. The log
names them on the line "Approved suggestions". To load a new approval without waiting for Friday,
run the workflow by hand.

State unemployment and consumer prices also need a `BLS_API_KEY` secret. Without it the load skips BLS and
says so in the log. To set it up, [register with BLS](https://data.bls.gov/registrationEngine/)
for a free key and add it as a
[repository secret](https://github.com/chris-poulsen/forecaster/settings/secrets/actions). The
key has to be renewed every year.

### When a load fails

| Symptom | What to do |
| --- | --- |
| "would go from ... to ... rows; nothing replaced" | A source arrived with less than 90% of the previous rows. Last week's tables are untouched. Check the source before running again. |
| "has empty or repeated keys" | FEMA listed the same declaration and place twice, or left one blank. Nothing was replaced. Inspect the file before changing `DECLARATION_KEYS`. |
| "Everything else was loaded, but" | The sources or series listed after it failed, and their earlier rows were kept. |
| "BLS refused the request" | Read the reason. The key may have expired, or the day's 500 requests are used up. |
| Cannot connect | Check the three secrets. The token expires and has to be replaced. |
| "the file has ..., but the table has ..." | A loader or the series catalogue gained a column. Add it to that table's columns in `warehouse.py`. Nothing was replaced. |
| "no longer links to the history file" | USDA changed its SNAP data page. Update `outcomes/snap.py`. |
| The workflow stopped running | GitHub turns off scheduled workflows in a public repository after 60 days without activity. Turn it back on from the Actions tab. |

## The app

To deploy on [Streamlit Community Cloud](https://share.streamlit.io):

1. Create an app from this repository with `app/streamlit_app.py` as the main file.
2. Under Advanced settings, Secrets, add `DATABRICKS_HOST`, `DATABRICKS_HTTP_PATH` and
   `DATABRICKS_TOKEN` as `NAME = "value"` lines.
3. To let visitors ask Claude about their own numbers, also add `ANTHROPIC_API_KEY`. Create it in the
   [Claude Console](https://platform.claude.com/), where API credits are bought separately from a
   Claude subscription. Turn automatic top-up off, so that the credits are the most it can cost.
   Without the key that part of the page is hidden.

The app reads every table and writes to five: `story_approvals`, `source_approvals`,
`scenario_answers`, `forecast_cases` and `forecast_values`. The weekly load creates any that are missing, so run the
load once before the first approval or answer. Give the app its own token, for a user or service
principal that can read the schema and change only those tables:

```sql
GRANT USE CATALOG ON CATALOG workspace TO `app-principal`;
GRANT USE SCHEMA, SELECT ON SCHEMA workspace.forecaster TO `app-principal`;
GRANT MODIFY ON TABLE workspace.forecaster.story_approvals TO `app-principal`;
GRANT MODIFY ON TABLE workspace.forecaster.source_approvals TO `app-principal`;
GRANT MODIFY ON TABLE workspace.forecaster.scenario_answers TO `app-principal`;
GRANT MODIFY ON TABLE workspace.forecaster.forecast_cases TO `app-principal`;
GRANT MODIFY ON TABLE workspace.forecaster.forecast_values TO `app-principal`;
```

The tables' owner does not need these grants. The token also needs the right scope. Databricks makes
new tokens [read-only for SQL by default](https://docs.databricks.com/aws/en/dev-tools/auth/scope-modifiers),
and those cannot write even to a table their user owns. When generating the token, choose **Other
APIs**, add the `sql` scope and set it to **Full access**, not "Restricted query". After replacing
the token in the app's secrets, reboot the app.

With a read-only token everything else still works, and approving says that the token is not allowed
to write. For any other failed save, the reason is in the app's log, under **Manage app**, after
"Could not save the approvals".
On local data, approvals go to `data/story_approvals.csv`, which Git ignores.

The app has no sign-in. Anyone who can open it can approve, and a reviewer's name is only what they
type. **Do not drop `story_approvals` or `source_approvals`: they cannot be rebuilt.**

After a merge the app picks up the new code by itself, and reads its data again. If a page shows an error right after an
update, choose **Manage app**, the three dots, then **Reboot app**.

The app caches data for six hours. If it says the data could not be loaded, its log has the reason.

## Databricks Free Edition

It only allows outbound access to a limited set of domains, which is why GitHub Actions does the
downloading. It is for non-commercial use. See
[decision 3](decisions/0003-load-databricks-from-github-actions.md).
