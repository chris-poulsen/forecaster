"""Download the public sources and load them into Databricks tables.

Run with ``python -m forecaster.warehouse``. It needs the ``databricks`` extra and the
environment variables DATABRICKS_HOST, DATABRICKS_HTTP_PATH and DATABRICKS_TOKEN.

Each table is rebuilt from the full source file, so a repeated run is harmless.
"""

import os
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

import pandas as pd

from forecaster.events import fema
from forecaster.outcomes import claims, snap

SCHEMA = "workspace.forecaster"
"""Catalog and schema that hold the tables. Free Edition has a ``workspace`` catalog."""

VOLUME = f"/Volumes/{SCHEMA.replace('.', '/')}/staging"

CONNECTION_SECONDS = 300
"""Long enough for a stopped SQL warehouse to start."""

SMALLEST_SHARE = 0.9
"""A table is not replaced by one with fewer than this share of its rows."""


@dataclass(frozen=True)
class Table:
    name: str
    file: Path
    columns: str
    """Column names and types, in the order they appear in the file."""
    rows: int


def report(message: str) -> None:
    """Print at once, so that a slow run shows where it is."""
    print(message, flush=True)


def prepare(folder: Path) -> list[Table]:
    """Download the sources into ``folder`` and return the tables to load."""
    declarations = fema.fetch(folder / "fema_declarations.csv")
    raw = pd.read_csv(declarations, dtype=str)

    events = folder / "fema_events.csv"
    parsed = pd.DataFrame([asdict(event) for event in fema.parse(raw)])
    parsed.to_csv(events, index=False)

    outcomes = folder / "unemployment_claims.csv"
    weekly = claims.load(claims.fetch(folder / "eta539.csv"))
    weekly.to_csv(outcomes, index=False, date_format="%Y-%m-%d")

    households = folder / "snap_households.csv"
    monthly = snap.load(snap.fetch(folder / "snap.zip"))
    monthly.to_csv(households, index=False, date_format="%Y-%m-%d")

    return [
        Table(
            "fema_declarations",
            declarations,
            ", ".join(f"`{column}` STRING" for column in raw.columns),
            len(raw),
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
        ),
        Table(
            "snap_households",
            households,
            "region STRING, month DATE, value DOUBLE",
            len(monthly),
        ),
    ]


def current_rows(cursor, name: str) -> int:
    """Return the number of rows in a table, or 0 if it does not exist yet."""
    cursor.execute(f"SHOW TABLES IN {SCHEMA} LIKE '{name}'")
    if not cursor.fetchall():
        return 0
    cursor.execute(f"SELECT COUNT(*) FROM {SCHEMA}.{name}")
    return cursor.fetchone()[0]


def load(cursor, tables: list[Table]) -> None:
    """Upload each file and rebuild its table.

    Every table is checked before any is replaced, so a source that arrives cut short
    leaves last week's data in place.
    """
    cursor.execute(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}")
    cursor.execute(f"CREATE VOLUME IF NOT EXISTS {SCHEMA}.staging")

    for table in tables:
        before = current_rows(cursor, table.name)
        if table.rows == 0 or table.rows < before * SMALLEST_SHARE:
            raise ValueError(
                f"{table.name} would go from {before:,} to {table.rows:,} rows; nothing replaced"
            )

    for table in tables:
        remote = f"{VOLUME}/{table.name}.csv"
        cursor.execute(f"PUT '{table.file.as_posix()}' INTO '{remote}' OVERWRITE")
        cursor.execute(
            f"CREATE OR REPLACE TABLE {SCHEMA}.{table.name} AS "
            f"SELECT *, current_timestamp() AS loaded_at FROM read_files('{remote}', "
            f"format => 'csv', header => true, multiLine => true, escape => '\"', "
            f"mode => 'FAILFAST', schemaEvolutionMode => 'none', "
            f"schema => '{table.columns}')"
        )
        report(f"{SCHEMA}.{table.name}: {current_rows(cursor, table.name):,} rows")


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


if __name__ == "__main__":
    main()
