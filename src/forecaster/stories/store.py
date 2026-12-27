"""Where approvals are kept: a Databricks table, or a file when the app runs on local data.

Both only ever add rows. Undoing an approval adds a row that says no.
"""

import csv
from collections.abc import Callable, Iterable
from dataclasses import asdict, fields
from datetime import UTC, datetime
from pathlib import Path

from forecaster.stories.approvals import Approval

COLUMNS = tuple(field.name for field in fields(Approval))
CREATE = (
    "CREATE TABLE IF NOT EXISTS {table} (story STRING, version STRING, reviewer STRING, "
    "decided TIMESTAMP, approved BOOLEAN, forecast STRING, comment STRING)"
)


class FileStore:
    def __init__(self, path: Path):
        self.path = path

    def read(self) -> list[Approval]:
        if not self.path.exists():
            return []
        with self.path.open(newline="", encoding="utf-8") as file:
            return [
                Approval(
                    **{
                        **row,
                        "decided": datetime.fromisoformat(row["decided"]),
                        "approved": row["approved"] == "True",
                        "forecast": row["forecast"] or None,
                    }
                )
                for row in csv.DictReader(file)
            ]

    def add(self, approvals: Iterable[Approval]) -> None:
        new = not self.path.exists()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, COLUMNS)
            if new:
                writer.writeheader()
            writer.writerows(
                {**asdict(approval), "decided": approval.decided.isoformat()}
                for approval in approvals
            )


class TableStore:
    """``connect`` opens a Databricks connection. The weekly load creates the table."""

    def __init__(self, connect: Callable, table: str):
        self.connect = connect
        self.table = table

    def read(self) -> list[Approval]:
        with self.connect() as connection, connection.cursor() as cursor:
            cursor.execute(f"SELECT {', '.join(COLUMNS)} FROM {self.table}")
            found = [dict(zip(COLUMNS, row, strict=True)) for row in cursor.fetchall()]
        # Databricks stores times in UTC, but may leave the time zone out when it returns them.
        return [
            Approval(**{**row, "decided": row["decided"].replace(tzinfo=UTC)})
            if row["decided"].tzinfo is None
            else Approval(**row)
            for row in found
        ]

    def add(self, approvals: Iterable[Approval]) -> None:
        rows = [asdict(approval) for approval in approvals]
        if not rows:
            return
        # One statement, so that either every approval is saved or none is.
        values = ", ".join(
            f"({', '.join(f':{column}_{i}' for column in COLUMNS)})" for i in range(len(rows))
        )
        given = {f"{column}_{i}": row[column] for i, row in enumerate(rows) for column in COLUMNS}
        with self.connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                f"INSERT INTO {self.table} ({', '.join(COLUMNS)}) VALUES {values}", given
            )
