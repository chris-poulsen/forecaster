from pathlib import Path

import pytest

from forecaster import warehouse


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


def table(name: str, rows: int) -> warehouse.Table:
    return warehouse.Table(name, Path(f"/tmp/{name}.csv"), "id STRING", rows)


def replaced(cursor: FakeCursor) -> list[str]:
    return [s for s in cursor.statements if s.startswith("CREATE OR REPLACE TABLE")]


def test_first_load_uploads_and_creates_each_table():
    cursor = FakeCursor()

    warehouse.load(cursor, [table("a", 5), table("b", 5)])

    assert len(replaced(cursor)) == 2
    assert sum(s.startswith("PUT ") for s in cursor.statements) == 2


@pytest.mark.parametrize("rows", [0, 89])
def test_a_shrunken_source_replaces_nothing(rows):
    cursor = FakeCursor(existing_rows=100)

    with pytest.raises(ValueError, match="nothing replaced"):
        warehouse.load(cursor, [table("a", 100), table("b", rows)])

    assert not replaced(cursor)


@pytest.mark.parametrize(
    "value", ["abc.cloud.databricks.com", "https://abc.cloud.databricks.com/ "]
)
def test_hostname_drops_the_scheme_and_slash(value):
    assert warehouse.hostname(value) == "abc.cloud.databricks.com"
