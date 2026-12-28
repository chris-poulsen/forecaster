"""Where forecasts are kept: Databricks tables, or files when working on local data.

Both only ever add rows. A forecast's values and cases are written first and its own row last, so
a forecast that was only partly saved is never read. The same holds for a case added later: its
values go in before its row. There is meant to be one writer at a time.
"""

import csv
from collections.abc import Callable
from dataclasses import asdict, fields
from datetime import UTC, date, datetime
from pathlib import Path

import pandas as pd

from forecaster.forecasts.record import VALUE_COLUMNS, Answer, Case, Forecast

FORECAST_COLUMNS = tuple(f.name for f in fields(Forecast) if f.name != "number")
CASE_COLUMNS = tuple(f.name for f in fields(Case))
# The label is stored too, so the tables can be read on their own.
STORED_CASE_COLUMNS = (*CASE_COLUMNS, "label")
STORED_VALUE_COLUMNS = ("case_ref", *VALUE_COLUMNS)
ANSWER_COLUMNS = tuple(f.name for f in fields(Answer))

CREATE = (
    "CREATE TABLE IF NOT EXISTS {schema}.forecast_versions "
    "(number BIGINT GENERATED ALWAYS AS IDENTITY, ref STRING, series STRING, "
    "forecast_type STRING, description STRING, as_of DATE, data_to DATE, "
    "data_read_at TIMESTAMP, method STRING, code_version STRING, run_by STRING, "
    "created TIMESTAMP, replaces BIGINT, owner STRING)",
    "CREATE TABLE IF NOT EXISTS {schema}.forecast_cases "
    "(ref STRING, forecast_ref STRING, kind STRING, rank INT, title STRING, "
    "description STRING, made_by STRING, created TIMESTAMP, label STRING)",
    "CREATE TABLE IF NOT EXISTS {schema}.forecast_values "
    "(case_ref STRING, region STRING, month DATE, low DOUBLE, mid DOUBLE, high DOUBLE)",
    "CREATE TABLE IF NOT EXISTS {schema}.scenario_answers "
    "(scenario STRING, version STRING, answer STRING, reviewer STRING, answered TIMESTAMP, "
    "comment STRING, starts DATE, strength DOUBLE, forecast BIGINT)",
)

ROWS_PER_INSERT = 40
"""Keeps each statement under 255 parameters."""


def as_date(value: date | str) -> date:
    return date.fromisoformat(value[:10]) if isinstance(value, str) else value


def as_time(value: datetime | str) -> datetime:
    """Databricks stores times in UTC, but may leave the time zone out when it returns them."""
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def as_forecast(row: dict) -> Forecast:
    return Forecast(
        **{
            **row,
            "number": int(row["number"]),
            "replaces": None if row["replaces"] in (None, "") else int(row["replaces"]),
            "as_of": as_date(row["as_of"]),
            "data_to": as_date(row["data_to"]),
            "data_read_at": as_time(row["data_read_at"]),
            "created": as_time(row["created"]),
        }
    )


def as_case(row: dict) -> Case:
    given = {column: row[column] for column in CASE_COLUMNS}
    return Case(**{**given, "rank": int(row["rank"]), "created": as_time(row["created"])})


def as_answer(row: dict) -> Answer:
    def given(name: str, kind: Callable):
        return None if row[name] in (None, "") else kind(row[name])

    return Answer(
        **{
            **row,
            "answered": as_time(row["answered"]),
            "starts": given("starts", as_date),
            "strength": given("strength", float),
            "forecast": given("forecast", int),
        }
    )


def as_values(rows: list) -> pd.DataFrame:
    table = pd.DataFrame(rows, columns=list(VALUE_COLUMNS))
    table["month"] = pd.to_datetime(table["month"])
    for column in ("low", "mid", "high"):
        table[column] = pd.to_numeric(table[column])
    return table.sort_values(["region", "month"], ignore_index=True)


def value_rows(case_ref: str, values: pd.DataFrame) -> list[dict]:
    return [
        {
            "case_ref": case_ref,
            "region": row.region,
            "month": pd.Timestamp(row.month).date(),
            "low": None if pd.isna(row.low) else float(row.low),
            "mid": float(row.mid),
            "high": None if pd.isna(row.high) else float(row.high),
        }
        for row in values.itertuples()
    ]


def case_row(case: Case) -> dict:
    return {**asdict(case), "label": case.label}


class FileStore:
    def __init__(self, folder: Path):
        self.folder = folder

    def _rows(self, name: str) -> list[dict]:
        path = self.folder / f"{name}.csv"
        if not path.exists():
            return []
        with path.open(newline="", encoding="utf-8") as file:
            return list(csv.DictReader(file))

    def _append(self, name: str, columns: tuple[str, ...], rows: list[dict]) -> None:
        path = self.folder / f"{name}.csv"
        new = not path.exists()
        self.folder.mkdir(parents=True, exist_ok=True)
        with path.open("a", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, columns)
            if new:
                writer.writeheader()
            writer.writerows(rows)

    def forecasts(self) -> list[Forecast]:
        """Every saved forecast, oldest first."""
        return sorted(map(as_forecast, self._rows("forecast_versions")), key=lambda f: f.number)

    def cases(self, forecast_ref: str | None = None) -> list[Case]:
        """The cases of one forecast, or of every forecast."""
        rows = self._rows("forecast_cases")
        return [as_case(row) for row in rows if forecast_ref in (None, row["forecast_ref"])]

    def values(self, case_ref: str) -> pd.DataFrame:
        rows = self._rows("forecast_values")
        return as_values(
            [[row[c] or None for c in VALUE_COLUMNS] for row in rows if row["case_ref"] == case_ref]
        )

    def add_values(self, case_ref: str, values: pd.DataFrame) -> None:
        self._append("forecast_values", STORED_VALUE_COLUMNS, value_rows(case_ref, values))

    def add_case(self, case: Case) -> None:
        self._append("forecast_cases", STORED_CASE_COLUMNS, [case_row(case)])

    def add_forecast(self, forecast: Forecast) -> int:
        """Write the forecast's own row and return the number it was given."""
        number = max((f.number for f in self.forecasts()), default=0) + 1
        row = {**asdict(forecast), "number": number}
        self._append("forecast_versions", ("number", *FORECAST_COLUMNS), [row])
        return number

    def answers(self) -> list[Answer]:
        """Every answer to a suggested scenario."""
        return [as_answer(row) for row in self._rows("scenario_answers")]

    def add_answer(self, answer: Answer) -> None:
        self._append("scenario_answers", ANSWER_COLUMNS, [asdict(answer)])


class TableStore:
    """``connect`` opens a Databricks connection. The weekly load creates the tables."""

    def __init__(self, connect: Callable, schema: str):
        self.connect = connect
        self.schema = schema

    def _query(self, statement: str, given: dict | None = None) -> list:
        with self.connect() as connection, connection.cursor() as cursor:
            cursor.execute(statement, given)
            return [list(row) for row in cursor.fetchall()]

    def _insert(self, name: str, columns: tuple[str, ...], rows: list[dict]) -> None:
        with self.connect() as connection, connection.cursor() as cursor:
            for start in range(0, len(rows), ROWS_PER_INSERT):
                batch = rows[start : start + ROWS_PER_INSERT]
                places = ", ".join(
                    f"({', '.join(f':{column}_{i}' for column in columns)})"
                    for i in range(len(batch))
                )
                given = {f"{c}_{i}": row[c] for i, row in enumerate(batch) for c in columns}
                cursor.execute(
                    f"INSERT INTO {self.schema}.{name} ({', '.join(columns)}) VALUES {places}",
                    given,
                )

    def forecasts(self) -> list[Forecast]:
        """Every saved forecast, oldest first."""
        columns = ("number", *FORECAST_COLUMNS)
        rows = self._query(
            f"SELECT {', '.join(columns)} FROM {self.schema}.forecast_versions ORDER BY number"
        )
        return [as_forecast(dict(zip(columns, row, strict=True))) for row in rows]

    def cases(self, forecast_ref: str | None = None) -> list[Case]:
        """The cases of one forecast, or of every forecast."""
        wanted = "" if forecast_ref is None else " WHERE forecast_ref = :ref"
        rows = self._query(
            f"SELECT {', '.join(CASE_COLUMNS)} FROM {self.schema}.forecast_cases{wanted}",
            None if forecast_ref is None else {"ref": forecast_ref},
        )
        return [as_case(dict(zip(CASE_COLUMNS, row, strict=True))) for row in rows]

    def values(self, case_ref: str) -> pd.DataFrame:
        return as_values(
            self._query(
                f"SELECT {', '.join(VALUE_COLUMNS)} FROM {self.schema}.forecast_values "
                "WHERE case_ref = :ref",
                {"ref": case_ref},
            )
        )

    def add_values(self, case_ref: str, values: pd.DataFrame) -> None:
        self._insert("forecast_values", STORED_VALUE_COLUMNS, value_rows(case_ref, values))

    def add_case(self, case: Case) -> None:
        self._insert("forecast_cases", STORED_CASE_COLUMNS, [case_row(case)])

    def add_forecast(self, forecast: Forecast) -> int:
        """Write the forecast's own row and return the number Databricks gave it."""
        self._insert("forecast_versions", FORECAST_COLUMNS, [asdict(forecast)])
        ((number,),) = self._query(
            f"SELECT number FROM {self.schema}.forecast_versions WHERE ref = :ref",
            {"ref": forecast.ref},
        )
        return int(number)

    def answers(self) -> list[Answer]:
        """Every answer to a suggested scenario."""
        rows = self._query(
            f"SELECT {', '.join(ANSWER_COLUMNS)} FROM {self.schema}.scenario_answers"
        )
        return [as_answer(dict(zip(ANSWER_COLUMNS, row, strict=True))) for row in rows]

    def add_answer(self, answer: Answer) -> None:
        self._insert("scenario_answers", ANSWER_COLUMNS, [asdict(answer)])
