import dataclasses
import sqlite3
from pathlib import Path

import pandas as pd
import pytest

from forecaster import warehouse
from forecaster.events import fema
from forecaster.series import CATALOGUE


class FakeCursor:
    """Records statements and reports the same row count for every existing table."""

    def __init__(self, existing_rows: int | None = None):
        self.existing_rows = existing_rows
        self.statements: list[str] = []

    def execute(self, statement: str) -> None:
        self.statements.append(statement)

    def fetchall(self) -> list:
        return [] if self.existing_rows is None else [("table",)]

    def fetchone(self) -> tuple:
        return (self.existing_rows or 0,)


CLAIMS = warehouse.Table(
    "claims", Path("claims.csv"), "", 1, keys=("region", "week"), values=("value",)
)


class Warehouse:
    """Runs the history statements for real, in SQLite."""

    def __init__(self):
        self.db = sqlite3.connect(":memory:")

    def load(self, day: str, rows: dict[tuple[str, str], float | None]) -> None:
        self.db.execute("DROP TABLE IF EXISTS main.claims")
        self.db.execute("CREATE TABLE claims (region, week, value, loaded_at)")
        self.db.executemany(
            "INSERT INTO claims VALUES (?, ?, ?, ?)",
            [(*key, value, day) for key, value in rows.items()],
        )
        self.record()

    def record(self) -> None:
        warehouse.record_versions(self.db.cursor(), CLAIMS, "main")

    def history(self) -> list[tuple]:
        return self.db.execute("SELECT * FROM claims_history ORDER BY seen_at, region").fetchall()

    def known_on(self, day: str) -> dict[tuple[str, str], float | None]:
        """The query in docs/operations.md."""
        rows = self.db.execute(
            "SELECT region, week, value FROM (SELECT *, ROW_NUMBER() OVER "
            "(PARTITION BY region, week ORDER BY seen_at DESC) AS age "
            "FROM claims_history WHERE seen_at <= ?) WHERE age = 1 AND NOT removed",
            (day,),
        )
        return {(region, week): value for region, week, value in rows}


@pytest.fixture
def table(tmp_path):
    def make(name: str, rows: int, header: str = "id") -> warehouse.Table:
        file = tmp_path / f"{name}.csv"
        file.write_text(f"{header}\n")
        return warehouse.Table(name, file, "id STRING", rows)

    return make


def replaced(cursor: FakeCursor) -> list[str]:
    return [s for s in cursor.statements if s.startswith("CREATE OR REPLACE TABLE")]


def test_first_load_uploads_and_creates_each_table(table):
    cursor = FakeCursor()

    warehouse.load(cursor, [table("a", 5), table("b", 5)])

    assert len(replaced(cursor)) == 2
    assert sum(s.startswith("PUT ") for s in cursor.statements) == 2


@pytest.mark.parametrize("rows", [0, 89])
def test_a_shrunken_source_replaces_nothing(table, rows):
    cursor = FakeCursor(existing_rows=100)

    with pytest.raises(ValueError, match="nothing replaced"):
        warehouse.load(cursor, [table("a", 100), table("b", rows)])

    assert not replaced(cursor)


def test_a_file_that_does_not_match_its_table_replaces_nothing(table):
    cursor = FakeCursor()

    with pytest.raises(ValueError, match="b: the file has"):
        warehouse.load(cursor, [table("a", 1), table("b", 1, header="id,notice")])

    assert not replaced(cursor)


def test_the_catalogue_table_has_every_field_of_a_series(tmp_path):
    described = warehouse.catalogue_table(tmp_path)

    warehouse.check_header(described)
    assert described.rows == len(CATALOGUE)
    assert "lag_days INT" in described.columns
    assert "notice STRING" in described.columns


@pytest.mark.parametrize(
    "value", ["abc.cloud.databricks.com", "https://abc.cloud.databricks.com/ "]
)
def test_hostname_drops_the_scheme_and_slash(value):
    assert warehouse.hostname(value) == "abc.cloud.databricks.com"


def test_history_rebuilds_what_each_load_showed():
    store = Warehouse()
    loads = {
        "2026-01-02": {("PA", "w1"): 10, ("OH", "w1"): 20},
        "2026-01-09": {("PA", "w1"): 11, ("OH", "w1"): 20, ("PA", "w2"): 5},
        "2026-01-16": {("PA", "w1"): 11, ("PA", "w2"): None},
        "2026-01-23": {("PA", "w1"): 10, ("OH", "w1"): 20, ("PA", "w2"): 5},
    }

    for day, rows in loads.items():
        store.load(day, rows)

    for day, rows in loads.items():
        assert store.known_on(day) == rows


def test_history_keeps_only_changes():
    store = Warehouse()
    store.load("2026-01-02", {("PA", "w1"): 10, ("OH", "w1"): None})
    store.load("2026-01-09", {("PA", "w1"): 10, ("OH", "w1"): None})
    store.record()

    assert len(store.history()) == 2


def test_the_last_load_is_recorded_before_it_is_replaced(tmp_path):
    cursor = FakeCursor(existing_rows=1)
    file = tmp_path / "claims.csv"
    file.write_text("region,week,value\n")
    columns = "region STRING, week DATE, value DOUBLE"

    warehouse.load(cursor, [dataclasses.replace(CLAIMS, file=file, columns=columns)])

    steps = [s.split(" AS ")[0].split(" WITH ")[0] for s in cursor.statements]
    replace = steps.index("CREATE OR REPLACE TABLE workspace.forecaster.claims")
    record = "INSERT INTO workspace.forecaster.claims_history"
    assert record in steps[:replace]
    assert record in steps[replace:]


def test_repeated_keys_are_refused():
    rows = pd.DataFrame({"region": ["PA", "PA"], "week": ["w1", "w1"]})

    with pytest.raises(ValueError, match="repeated keys"):
        warehouse.check_keys("claims", rows, ("region", "week"))


class ObservationsCursor(FakeCursor):
    """Pretends the observations table already holds these many rows per series."""

    def __init__(self, stored: dict[str, int]):
        super().__init__(existing_rows=sum(stored.values()))
        self.stored = stored

    def fetchall(self) -> list:
        if "GROUP BY series" in self.statements[-1]:
            return list(self.stored.items())
        return super().fetchall()


def observations(**rows: int) -> pd.DataFrame:
    months = pd.date_range("2000-01-01", periods=max(rows.values()), freq="MS")
    return pd.concat(
        pd.DataFrame({"series": name, "region": "PA", "period": months[:count], "value": 1.0})
        for name, count in rows.items()
    )


def test_a_series_that_did_not_arrive_or_shrank_keeps_its_stored_rows(tmp_path):
    cursor = ObservationsCursor({"employment": 100, "unemployment_rate": 100, "initial_claims": 9})

    shrunken = warehouse.load_observations(
        cursor, observations(employment=101, unemployment_rate=50), tmp_path
    )

    assert shrunken == ["unemployment_rate"]
    assert set(pd.read_csv(tmp_path / "observations.csv")["series"]) == {"employment"}
    (statement,) = replaced(cursor)
    assert "WHERE series NOT IN ('employment')" in statement


def test_nothing_is_replaced_when_no_series_arrived(tmp_path):
    cursor = ObservationsCursor({"employment": 100})

    warehouse.load_observations(cursor, observations(employment=1), tmp_path)

    assert not replaced(cursor)


def test_the_log_describes_each_series(capsys):
    class Cursor(FakeCursor):
        def fetchall(self) -> list:
            return [("employment", 63440, 52, "1976-01-01", "2026-11-01")]

    warehouse.report_series(Cursor())

    expected = "employment: 63,440 rows, 52 areas, 1976-01-01 to 2026-11-01"
    assert expected in capsys.readouterr().out


def test_links_are_saved_even_if_one_series_cannot_be_read(tmp_path, monkeypatch):
    def stored(connection, target):
        if target.series == "food_prices":
            raise ValueError("no table")
        days = pd.date_range("2000-01-01", periods=120, freq="MS").date
        filled = {"snap_households", "employment"}
        return pd.DataFrame(
            [("LA", day, 100.0 + n) for n, day in enumerate(days) if target.series in filled],
            columns=["region", "month", "value"],
        )

    monkeypatch.setattr(warehouse, "stored_history", stored)
    table, failed = warehouse.series_links(None, tmp_path)

    warehouse.check_header(table)
    assert "link snap_households--food_prices: no table" in failed
    assert table.rows == len(pd.read_csv(table.file)) == 1


def test_event_scorecards_are_saved_even_if_one_series_cannot_be_read(tmp_path, monkeypatch):
    row = ["LA", "9", "DR", "2005-08-29", "Hurricane", "2005-08-29", "1", "Statewide"]
    declared = pd.DataFrame([row], columns=fema.COLUMNS)
    declared.to_csv(tmp_path / "fema_declarations.csv", index=False)

    def stored(connection, target):
        if target.series == "employment":
            raise ValueError("no table")
        days = pd.date_range("2000-01-01", periods=120, freq="MS").date
        areas = ["LA", "DC", "MD", "VA"] if target.series == "snap_households" else []
        return pd.DataFrame(
            [(area, day, 100.0 + n) for area in areas for n, day in enumerate(days)],
            columns=["region", "month", "value"],
        )

    monkeypatch.setattr(warehouse, "stored_history", stored)
    table, failed = warehouse.event_scorecards(None, tmp_path)

    warehouse.check_header(table)
    assert failed == ["event checks for employment: no table"]
    assert table.rows == len(pd.read_csv(table.file)) == 6
