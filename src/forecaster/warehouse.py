"""Download the public sources and load them into Databricks tables.

Run with ``python -m forecaster.warehouse``. It needs the ``databricks`` extra and the
environment variables DATABRICKS_HOST, DATABRICKS_HTTP_PATH and DATABRICKS_TOKEN.

Each table is rebuilt from the full source file, so a repeated run is harmless. Sources
revise figures without saying so, so every version seen is also kept in a ``_history`` table.
"""

import os
import tempfile
import time
from contextlib import nullcontext
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from forecaster import assumptions, links, scenarios, suggestions
from forecaster.checks import grid
from forecaster.events import fema, policy, rules
from forecaster.forecasts import base
from forecaster.forecasts import store as forecast_store
from forecaster.outcomes import claims, snap
from forecaster.series import CATALOGUE, local
from forecaster.series.sources import SOURCES, approved_sources, collect
from forecaster.stories import store
from forecaster.suggestions import decisions
from forecaster.targets import SNAP, TARGETS, Target, history

SCHEMA = "workspace.forecaster"
"""Catalog and schema that hold the tables. Free Edition has a ``workspace`` catalog."""

APPROVALS = f"{SCHEMA}.story_approvals"
"""Written by the app, one row per decision. The load only creates it."""

SOURCE_APPROVALS = f"{SCHEMA}.source_approvals"
"""Written by the app, one row per decision about a suggested source. The load only creates it."""

VOLUME = f"/Volumes/{SCHEMA.replace('.', '/')}/staging"

CONNECTION_SECONDS = 300
"""Long enough for a stopped SQL warehouse to start."""

SMALLEST_SHARE = 0.9
"""A table is not replaced by one with fewer than this share of its rows."""


DECLARATION_KEYS = ("femaDeclarationString", "placeCode")
DECLARATION_VALUES = (*(c for c in fema.COLUMNS if c != "placeCode"), "incidentEndDate")
"""Leaves out FEMA's ``lastRefresh``, which changes without the declaration changing."""


@dataclass(frozen=True)
class Table:
    name: str
    file: Path
    columns: str
    """Column names and types, in the order they appear in the file."""
    rows: int
    keys: tuple[str, ...] = ()
    """Columns that identify a row. A table with keys also gets a history table."""
    values: tuple[str, ...] = ()
    """Columns whose changes are kept in the history table."""


def check_keys(name: str, frame: pd.DataFrame, keys: tuple[str, ...]) -> None:
    """Raise ValueError unless ``keys`` identify every row, which the history relies on."""
    if frame[list(keys)].isna().any().any() or frame.duplicated(list(keys)).any():
        raise ValueError(f"{name} has empty or repeated keys: {', '.join(keys)}")


def report(message: str) -> None:
    """Print at once, so that a slow run shows where it is."""
    print(message, flush=True)


def prepare(folder: Path) -> list[Table]:
    """Download the sources into ``folder`` and return the tables to load."""
    declarations = fema.fetch(folder / "fema_declarations.csv")
    raw = pd.read_csv(declarations, dtype=str)
    check_keys("fema_declarations", raw, DECLARATION_KEYS)

    events = folder / "fema_events.csv"
    parsed = pd.DataFrame([asdict(event) for event in fema.parse(raw)])
    parsed.to_csv(events, index=False)

    outcomes = folder / "unemployment_claims.csv"
    weekly = claims.load(claims.fetch(folder / "eta539.csv"))
    weekly.to_csv(outcomes, index=False, date_format="%Y-%m-%d")

    households = folder / "snap_households.csv"
    monthly = snap.load(snap.fetch(folder / "snap.zip"))
    monthly.to_csv(households, index=False, date_format="%Y-%m-%d")

    rules = folder / "snap_policy_changes.csv"
    changes = pd.DataFrame([asdict(change) for change in policy.load()])
    changes.to_csv(rules, index=False)

    return [
        Table(
            "snap_policy_changes",
            rules,
            "id STRING, announced DATE, starts DATE, category STRING, change STRING, "
            "source STRING, replaces STRING",
            len(changes),
        ),
        catalogue_table(folder),
        Table(
            "fema_declarations",
            declarations,
            ", ".join(f"`{column}` STRING" for column in raw.columns),
            len(raw),
            keys=DECLARATION_KEYS,
            values=DECLARATION_VALUES,
        ),
        Table(
            "fema_events",
            events,
            "id STRING, category STRING, region STRING, start DATE, severity DOUBLE",
            len(parsed),
        ),
        Table(
            "unemployment_claims",
            outcomes,
            "region STRING, week DATE, value DOUBLE",
            len(weekly),
            keys=("region", "week"),
            values=("value",),
        ),
        Table(
            "snap_households",
            households,
            "region STRING, month DATE, value DOUBLE",
            len(monthly),
            keys=("region", "month"),
            values=("value",),
        ),
    ]


def federal_rules(folder: Path) -> Table:
    """Download the federal nutrition rules and return the table to load."""
    path = folder / "federal_rules.csv"
    found = rules.load(rules.fetch(folder / "federal_rules.json"))
    pd.DataFrame([asdict(rule) for rule in found]).to_csv(path, index=False)
    columns = "id STRING, published DATE, starts DATE, kind STRING, title STRING"
    return Table("federal_rules", path, columns, len(found))


def county_disasters(folder: Path) -> Table:
    """Return the table of FEMA events by county, from the declarations already downloaded."""
    declarations = pd.read_csv(folder / "fema_declarations.csv", dtype=str)
    found = fema.by_county(declarations)
    path = folder / "fema_county_events.csv"
    found.to_csv(path, index=False)
    columns = "id STRING, county STRING, category STRING, start DATE, declared DATE"
    return Table("fema_county_events", path, columns, len(found))


def load_counties(cursor, folder: Path) -> list[str]:
    """Load county figures and disasters. Returns a line about each thing that went wrong."""
    started = time.monotonic()
    problems = []
    try:
        load(cursor, [county_disasters(folder)])
    except Exception as error:
        problems.append(f"county disasters: {error}")
    collected = collect(folder, local.SOURCES)
    for name, reason in collected.skipped.items():
        report(f"Skipped {name}: {reason}")
    problems += [f"{name}: {reason}" for name, reason in collected.failed.items()]
    if not collected.observations.empty:
        shrunken = load_observations(
            cursor, collected.observations, folder, name="local_observations"
        )
        problems += [f"county {s}: far fewer rows than before, so not replaced" for s in shrunken]
    report(f"County figures took {time.monotonic() - started:,.0f} seconds")
    return problems


def current_rows(cursor, name: str) -> int:
    """Return the number of rows in a table, or 0 if it does not exist yet."""
    cursor.execute(f"SHOW TABLES IN {SCHEMA} LIKE '{name}'")
    if not cursor.fetchall():
        return 0
    cursor.execute(f"SELECT COUNT(*) FROM {SCHEMA}.{name}")
    return cursor.fetchone()[0]


def record_versions(cursor, table: Table, schema: str = SCHEMA) -> None:
    """Add to the history every row that is new, changed or gone since it was last recorded.

    Nothing in the history is ever changed. ``seen_at`` is when a load first saw that version,
    and ``removed`` marks a row the source no longer lists. Running it twice adds nothing.
    """
    current, history = f"{schema}.{table.name}", f"{schema}.{table.name}_history"
    columns = (*table.keys, *table.values)
    keys = ", ".join(table.keys)
    same_row = " AND ".join(f"c.{key} = l.{key}" for key in table.keys)
    changed = " OR ".join(f"c.{value} IS DISTINCT FROM l.{value}" for value in table.values)

    cursor.execute(
        f"CREATE TABLE IF NOT EXISTS {history} AS "
        f"SELECT {', '.join(columns)}, loaded_at AS seen_at, false AS removed "
        f"FROM {current} WHERE 1 = 0"
    )
    cursor.execute(
        f"INSERT INTO {history} "
        f"WITH ranked AS (SELECT *, ROW_NUMBER() OVER "
        f"(PARTITION BY {keys} ORDER BY seen_at DESC) AS age FROM {history}), "
        f"latest AS (SELECT * FROM ranked WHERE age = 1 AND NOT removed) "
        f"SELECT {', '.join(f'c.{column}' for column in columns)}, c.loaded_at, false "
        f"FROM {current} c LEFT JOIN latest l ON {same_row} "
        f"WHERE l.{table.keys[0]} IS NULL OR {changed} "
        f"UNION ALL "
        f"SELECT {', '.join(f'l.{column}' for column in columns)}, "
        f"(SELECT MAX(loaded_at) FROM {current}), true "
        f"FROM latest l LEFT JOIN {current} c ON {same_row} "
        f"WHERE c.{table.keys[0]} IS NULL"
    )


def catalogue_table(folder: Path) -> Table:
    """Write the series catalogue to a file, with a column for each of its fields."""
    file = folder / "series.csv"
    described = pd.DataFrame([asdict(series) for series in CATALOGUE.values()])
    described.to_csv(file, index=False)
    columns = ", ".join(
        f"{name} {'INT' if name == 'lag_days' else 'STRING'}" for name in described.columns
    )
    return Table("series", file, columns, len(described))


def check_header(table: Table) -> None:
    """Refuse a file whose columns differ from the table's, which Databricks cannot read."""
    header = list(pd.read_csv(table.file, nrows=0).columns)
    expected = [column.split()[0].strip("`") for column in table.columns.split(", ")]
    if header != expected:
        raise ValueError(f"{table.name}: the file has {header}, but the table has {expected}")


def upload(cursor, table: Table) -> str:
    """Upload the table's file and return the query that reads it."""
    remote = f"{VOLUME}/{table.name}.csv"
    cursor.execute(f"PUT '{table.file.as_posix()}' INTO '{remote}' OVERWRITE")
    return (
        f"SELECT *, current_timestamp() AS loaded_at FROM read_files('{remote}', "
        f"format => 'csv', header => true, multiLine => true, escape => '\"', "
        f"mode => 'FAILFAST', schemaEvolutionMode => 'none', "
        f"schema => '{table.columns}')"
    )


def load_observations(
    cursor, observations: pd.DataFrame, folder: Path, name: str = "observations"
) -> list[str]:
    """Replace the series that arrived and keep the stored rows of those that did not.

    ``name`` is ``observations`` for state and region figures, or ``local_observations`` for county
    figures, which have a ``level`` column.

    Returns the ids of series that shrank too much, which are also left as they were.
    """
    stored = current_rows(cursor, name) > 0
    before = {}
    if stored:
        cursor.execute(f"SELECT series, COUNT(*) FROM {SCHEMA}.{name} GROUP BY series")
        before = dict(tuple(row) for row in cursor.fetchall())
    rows = observations["series"].value_counts()
    shrunken = [s for s in rows.index if rows[s] < before.get(s, 0) * SMALLEST_SHARE]
    arrived = observations[~observations["series"].isin(shrunken)]
    if arrived.empty:
        return shrunken

    level = "level STRING, " if "level" in arrived else ""
    columns = ", ".join(c for c in arrived.columns)
    table = Table(
        name,
        folder / f"{name}.csv",
        f"series STRING, {level}region STRING, period DATE, value DOUBLE",
        len(arrived),
        keys=("series", "region", "period"),
        values=("value",),
    )
    arrived.to_csv(table.file, index=False, date_format="%Y-%m-%d")
    query = upload(cursor, table)
    if stored:
        record_versions(cursor, table)
        replaced = ", ".join(f"'{series}'" for series in sorted(set(arrived["series"])))
        query += (
            f" UNION ALL SELECT {columns}, loaded_at "
            f"FROM {SCHEMA}.{name} WHERE series NOT IN ({replaced})"
        )
    cursor.execute(f"CREATE OR REPLACE TABLE {SCHEMA}.{name} AS {query}")
    record_versions(cursor, table)
    report(f"{SCHEMA}.observations: {current_rows(cursor, 'observations'):,} rows")
    return shrunken


def report_series(cursor) -> None:
    """Print what the shared table holds for each series, so a run can be checked by eye."""
    cursor.execute(
        f"SELECT series, COUNT(*), COUNT(DISTINCT region), MIN(period), MAX(period) "
        f"FROM {SCHEMA}.observations GROUP BY series ORDER BY series"
    )
    for series, rows, areas, first, last in cursor.fetchall():
        report(f"  {series}: {rows:,} rows, {areas} areas, {first} to {last}")


def load(cursor, tables: list[Table]) -> None:
    """Upload each file, rebuild its table and record what changed.

    Every table is checked before any is replaced, so a source that arrives cut short
    leaves last week's data in place.
    """
    cursor.execute(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}")
    cursor.execute(f"CREATE VOLUME IF NOT EXISTS {SCHEMA}.staging")
    cursor.execute(store.CREATE.format(table=APPROVALS))
    cursor.execute(decisions.CREATE.format(table=SOURCE_APPROVALS))
    for create in (*forecast_store.CREATE, *assumptions.CREATE):
        cursor.execute(create.format(schema=SCHEMA))

    existing = set()
    for table in tables:
        check_header(table)
        before = current_rows(cursor, table.name)
        if before:
            existing.add(table.name)
        if table.rows == 0 or table.rows < before * SMALLEST_SHARE:
            raise ValueError(
                f"{table.name} would go from {before:,} to {table.rows:,} rows; nothing replaced"
            )

    for table in tables:
        if table.keys and table.name in existing:
            # Usually adds nothing. It saves the last load if that was never recorded.
            record_versions(cursor, table)
        uploaded = upload(cursor, table)
        cursor.execute(f"CREATE OR REPLACE TABLE {SCHEMA}.{table.name} AS {uploaded}")
        if table.keys:
            record_versions(cursor, table)
        report(f"{SCHEMA}.{table.name}: {current_rows(cursor, table.name):,} rows")


def approved_suggestions(connection) -> list:
    """Return the suggested sources a person has approved."""
    approvals = suggestions.TableStore(lambda: nullcontext(connection), SOURCE_APPROVALS)
    return suggestions.approved(suggestions.load_all(), approvals.read())


def run_by() -> str:
    """Name who started the load: a person on GitHub, or the schedule."""
    if os.environ.get("GITHUB_EVENT_NAME") == "schedule":
        return "Weekly load (automatic)"
    return os.environ.get("GITHUB_ACTOR", "").strip() or "Weekly load, run by hand"


def stored_history(connection, target: Target) -> pd.DataFrame:
    """Read a target's figures from the tables, with when they were loaded."""
    with connection.cursor() as cursor:
        if target is SNAP:
            columns = ["region", "month", "value", "loaded_at"]
            cursor.execute(f"SELECT {', '.join(columns)} FROM {SCHEMA}.snap_households")
        else:
            columns = ["series", "region", "period", "value", "loaded_at"]
            cursor.execute(
                f"SELECT {', '.join(columns)} FROM {SCHEMA}.observations "
                f"WHERE series IN ('{target.series}', '{target.weight}')"
            )
        rows = [list(row) for row in cursor.fetchall()]
    table = pd.DataFrame(rows, columns=columns)
    return table if target is SNAP else history(table, target)


def save_base_case(connection, target: Target) -> str | None:
    """Save a new forecast if the stored figures of a series changed it, and return its ID."""
    outcomes = stored_history(connection, target)
    if outcomes.empty:
        report(f"  {target.name}: no figures are stored yet")
        return None
    read_at = forecast_store.as_time(outcomes["loaded_at"].max().to_pydatetime())
    forecasts = forecast_store.TableStore(lambda: nullcontext(connection), SCHEMA)
    stored = assumptions.TableStore(lambda: nullcontext(connection), SCHEMA)
    approved = assumptions.active(
        assumptions.listed(stored),
        stored.answers(),
        stored.decisions(),
        target.series,
        datetime.now(UTC).date(),
    )
    saved = base.update(forecasts, outcomes, read_at, run_by(), target, approved)
    # Every time, so that a load that stopped halfway is finished by the next one.
    latest = saved or [f for f in forecasts.forecasts() if f.series == target.series][-1]
    covered = assumptions.overlapped(approved)
    for note in scenarios.carry_over(forecasts, latest, scenarios.load_all(), outcomes, covered):
        report(f"  {note}")
    report(f"  {target.name}: {latest.id} uses {latest.method}. {latest.description}")
    return saved.id if saved else None


def event_scorecards(connection, folder: Path) -> tuple[Table, list[str]]:
    """Test every kind of event against every stored series.

    Returns the table to load and a line about each series that could not be tested.
    """
    failed: list[str] = []
    declarations = pd.read_csv(folder / "fema_declarations.csv", dtype=str, usecols=fema.COLUMNS)
    cards = grid.score_all(
        lambda series: stored_history(connection, TARGETS[series]),
        declarations,
        lambda series, error: failed.append(f"event checks for {series}: {error}"),
    )
    path = folder / "event_scorecards.csv"
    grid.as_table(cards).to_csv(path, index=False)
    passed = sum(card.verdict == "passed" for card in cards)
    report(f"Event checks: {len(cards)} pairs tested, {passed} passed")
    for card in cards:
        if card.verdict != "not used":
            report(f"  {card.link.title}: {card.verdict}, {card.size:+.1%}")
    columns = "link STRING, run_on DATE, card STRING"
    return Table("event_scorecards", path, columns, len(cards)), failed


def series_links(connection, folder: Path) -> tuple[Table, list[str]]:
    """Test every link between two stored series.

    Returns the table to load and a line about each link that could not be tested.
    """
    failed: list[str] = []
    scores = links.score_all(
        lambda series: stored_history(connection, TARGETS[series]),
        lambda link, error: failed.append(f"link {link}: {error}"),
    )
    path = folder / "series_links.csv"
    links.as_table(scores).to_csv(path, index=False)
    helped = sum(score.verdict == links.HELPS for score in scores)
    report(f"Links between series: {len(scores)} tested, {helped} improved a forecast")
    for score in scores:
        report(
            f"  {score.link.title}: {score.verdict}. Average miss {score.without:.2%} without, "
            f"{score.with_it:.2%} with, {score.knowing:.2%} knowing the driver, "
            f"{score.dates} dates. Since the SNAP law: {score.law_without:.2%} without, "
            f"{score.law_knowing:.2%} knowing the driver, {score.law_dates} dates"
        )
    return Table(
        "series_links", path, "link STRING, run_on DATE, score STRING", len(scores)
    ), failed


def hostname(value: str) -> str:
    """Accept a server hostname with or without ``https://`` and a trailing slash."""
    return value.strip().removeprefix("https://").strip("/")


def main() -> None:
    from databricks import sql

    names = ("DATABRICKS_HOST", "DATABRICKS_HTTP_PATH", "DATABRICKS_TOKEN")
    missing = [name for name in names if not os.environ.get(name, "").strip()]
    if missing:
        raise SystemExit(f"Set these environment variables first: {', '.join(missing)}")
    host, http_path, token = (os.environ[name].strip() for name in names)

    with tempfile.TemporaryDirectory() as folder:
        report("Connecting to Databricks")
        with sql.connect(
            server_hostname=hostname(host),
            http_path=http_path,
            access_token=token,
            staging_allowed_local_path=folder,
            # Without these, a wrong setting is retried silently for many minutes.
            _socket_timeout=CONNECTION_SECONDS,
            _retry_stop_after_attempts_duration=CONNECTION_SECONDS,
        ) as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                report("Connected. Downloading the sources")
                tables = prepare(Path(folder))
                report("Downloaded. Loading the tables")
                load(cursor, tables)
                other = []
                try:
                    load(cursor, [federal_rules(Path(folder))])
                except Exception as error:
                    other.append(f"federal rules: {error}")
                approved = approved_suggestions(connection)
                names = ", ".join(s.id for s in approved) or "none"
                report(f"Approved suggestions: {names}")
                collected = collect(Path(folder), SOURCES | approved_sources(approved))
                shrunken = load_observations(cursor, collected.observations, Path(folder))
                if current_rows(cursor, "observations"):
                    report_series(cursor)
            # Last, so that a forecast that fails to save does not stop the data loading.
            unsaved = []
            for target in TARGETS.values():
                try:
                    saved = save_base_case(connection, target)
                    done = f"saved forecast {saved}" if saved else "no new forecast to save"
                    report(f"{target.name}: {done}")
                except Exception as error:
                    unsaved.append(f"{target.name} forecast: {error}")
            try:
                scorecards, untested = event_scorecards(connection, Path(folder))
                unsaved += untested
                with connection.cursor() as cursor:
                    load(cursor, [scorecards])
            except Exception as error:
                unsaved.append(f"event checks: {error}")
            try:
                linked, untested = series_links(connection, Path(folder))
                unsaved += untested
                with connection.cursor() as cursor:
                    load(cursor, [linked])
            except Exception as error:
                unsaved.append(f"links between series: {error}")
            # Last, so that the slow county sources cannot hold up anything above.
            try:
                with connection.cursor() as cursor:
                    unsaved += load_counties(cursor, Path(folder))
            except Exception as error:
                unsaved.append(f"county figures: {error}")
    for name, reason in collected.skipped.items():
        report(f"Skipped {name}: {reason}")
    problems = [f"{name}: {reason}" for name, reason in collected.failed.items()]
    problems += [f"{series}: far fewer rows than before, so not replaced" for series in shrunken]
    problems += other + unsaved
    if problems:
        raise SystemExit("Everything else was loaded, but:\n" + "\n".join(problems))


if __name__ == "__main__":
    main()
