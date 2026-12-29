"""What a person decided about each suggestion, and where that is kept.

Decisions are only ever added, and the latest counts. Turning down an approved source adds a row
that says no, which stops further loads. A change to the file or its terms needs a new approval.
"""

import csv
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, fields
from datetime import UTC, datetime
from pathlib import Path


@dataclass(frozen=True)
class Decision:
    suggestion: str
    version: str
    reviewer: str
    decided: datetime
    approved: bool
    comment: str = ""

    def __post_init__(self) -> None:
        if not self.reviewer.strip():
            raise ValueError("a decision needs a name")
        if self.decided.tzinfo is None:
            raise ValueError("a decision needs a time zone")


COLUMNS = tuple(field.name for field in fields(Decision))
CREATE = (
    "CREATE TABLE IF NOT EXISTS {table} (suggestion STRING, version STRING, reviewer STRING, "
    "decided TIMESTAMP, approved BOOLEAN, comment STRING)"
)


def latest(decisions: Iterable[Decision]) -> dict[str, Decision]:
    """Return the last decision about each suggestion."""
    found: dict[str, Decision] = {}
    for decision in sorted(decisions, key=lambda decision: decision.decided):
        found[decision.suggestion] = decision
    return found


def approved(suggestions: Iterable, decisions: Iterable[Decision]) -> list:
    """Return the suggestions whose last decision is yes, about the version that exists now."""
    last = latest(decisions)
    return [
        suggestion
        for suggestion in suggestions
        if (found := last.get(suggestion.id))
        and found.approved
        and found.version == suggestion.version
    ]


class FileStore:
    def __init__(self, path: Path):
        self.path = path

    def read(self) -> list[Decision]:
        if not self.path.exists():
            return []
        with self.path.open(newline="", encoding="utf-8") as file:
            return [
                Decision(
                    **{
                        **row,
                        "decided": datetime.fromisoformat(row["decided"]),
                        "approved": row["approved"] == "True",
                    }
                )
                for row in csv.DictReader(file)
            ]

    def add(self, decision: Decision) -> None:
        new = not self.path.exists()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, COLUMNS)
            if new:
                writer.writeheader()
            writer.writerow({**asdict(decision), "decided": decision.decided.isoformat()})


class TableStore:
    """``connect`` opens a Databricks connection. The weekly load creates the table."""

    def __init__(self, connect: Callable, table: str):
        self.connect = connect
        self.table = table

    def read(self) -> list[Decision]:
        with self.connect() as connection, connection.cursor() as cursor:
            cursor.execute(f"SELECT {', '.join(COLUMNS)} FROM {self.table}")
            found = [dict(zip(COLUMNS, row, strict=True)) for row in cursor.fetchall()]
        # Databricks stores times in UTC, but may leave the time zone out when it returns them.
        for row in found:
            if row["decided"].tzinfo is None:
                row["decided"] = row["decided"].replace(tzinfo=UTC)
        return [Decision(**row) for row in found]

    def add(self, decision: Decision) -> None:
        values = ", ".join(f":{column}" for column in COLUMNS)
        with self.connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                f"INSERT INTO {self.table} ({', '.join(COLUMNS)}) VALUES ({values})",
                asdict(decision),
            )
