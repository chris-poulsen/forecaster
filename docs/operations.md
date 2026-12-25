# Operations

## Weekly data load

The [Weekly load](../.github/workflows/weekly-load.yml) workflow runs on Fridays at 14:17 UTC.
You can also start it by hand from the Actions tab.

It downloads the three public sources and rebuilds these tables in `workspace.forecaster`:

| Table | One row per |
| --- | --- |
| `fema_declarations` | declaration and county, as FEMA publishes it |
| `fema_events` | incident and state |
| `unemployment_claims` | state and week |
| `snap_households` | state and month |

Three history tables keep every version of a row that a load has seen:
`fema_declarations_history`, `unemployment_claims_history` and `snap_households_history`.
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

It needs three repository secrets: `DATABRICKS_HOST`, `DATABRICKS_HTTP_PATH` and
`DATABRICKS_TOKEN`.

### When a load fails

| Symptom | What to do |
| --- | --- |
| "would go from ... to ... rows; nothing replaced" | A source arrived with less than 90% of the previous rows. Last week's tables are untouched. Check the source before running again. |
| "has empty or repeated keys" | FEMA listed the same declaration and place twice, or left one blank. Nothing was replaced. Inspect the file before changing `DECLARATION_KEYS`. |
| Cannot connect | Check the three secrets. The token expires and has to be replaced. |
| "no longer links to the history file" | USDA changed its SNAP data page. Update `outcomes/snap.py`. |
| The workflow stopped running | GitHub turns off scheduled workflows in a public repository after 60 days without activity. Turn it back on from the Actions tab. |

## The app

To deploy on [Streamlit Community Cloud](https://share.streamlit.io):

1. Create an app from this repository with `app/streamlit_app.py` as the main file.
2. Under Advanced settings, Secrets, add `DATABRICKS_HOST`, `DATABRICKS_HTTP_PATH` and
   `DATABRICKS_TOKEN` as `NAME = "value"` lines.

The app only reads, so give it its own token with read-only SQL access. It caches data for six
hours. If it says the data could not be loaded, the app's log has the reason.

## Databricks Free Edition

It only allows outbound access to a limited set of domains, which is why GitHub Actions does the
downloading. It is for non-commercial use. See
[decision 3](decisions/0003-load-databricks-from-github-actions.md).
