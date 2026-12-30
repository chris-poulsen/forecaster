"""Save forecasts and add scenarios to them. Code that makes forecasts goes through here."""

import os
import subprocess
import uuid
from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from forecaster.forecasts.record import VALUE_COLUMNS, Case, Forecast, forecast_id
from forecaster.forecasts.store import FileStore, TableStore
from forecaster.series.catalogue import CATALOGUE
from forecaster.series.observations import STARTS

Store = FileStore | TableStore


def code_version() -> str:
    """Return the commit that is running, so a forecast can be rebuilt."""
    if os.environ.get("GITHUB_SHA"):
        return os.environ["GITHUB_SHA"]
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=Path(__file__).parent,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def frequency_of(series: str) -> str:
    return CATALOGUE[series].frequency if series in CATALOGUE else "month"


def check_values(values: pd.DataFrame, frequency: str = "month") -> pd.DataFrame:
    """Return the values with every column, or raise ValueError if they cannot be saved."""
    missing = {"region", "month", "mid"} - set(values.columns)
    if missing:
        raise ValueError(f"values are missing columns: {sorted(missing)}")
    table = values.reindex(columns=list(VALUE_COLUMNS))
    table["month"] = pd.to_datetime(table["month"])
    if table.empty or table.duplicated(["region", "month"]).any():
        raise ValueError("values are empty or repeat an area and month")
    if not (np.isfinite(table["mid"].astype(float)) & (table["mid"] >= 0)).all():
        raise ValueError("every estimate must be a number that is not negative")
    if (table["low"] > table["mid"]).any() or (table["high"] < table["mid"]).any():
        raise ValueError("a range must contain its estimate")
    if not STARTS[frequency](pd.DatetimeIndex(table["month"])).all():
        raise ValueError(f"each {frequency} is named by its first day")
    return table.sort_values(["region", "month"], ignore_index=True)


def direction(values: pd.DataFrame, base: pd.DataFrame) -> str:
    """Say whether a scenario is higher or lower than the base case.

    The total over every area and month decides, because a scenario may cross the base line.
    It must cover the same areas and months, so that the totals compare like with like.
    """
    keys = ["region", "month"]
    if set(map(tuple, values[keys].values)) != set(map(tuple, base[keys].values)):
        raise ValueError("a scenario must cover the same areas and months as the base case")
    total, against = values["mid"].sum(), base["mid"].sum()
    if np.isclose(total, against, rtol=1e-9, atol=0):
        raise ValueError("a scenario with the same total as the base case is not a scenario")
    return "upside" if total > against else "downside"


def save(
    store: Store,
    values: pd.DataFrame,
    *,
    series: str,
    forecast_type: str,
    method: str,
    description: str,
    case_title: str,
    case_description: str,
    data_to: date,
    data_read_at: datetime,
    run_by: str,
    replaces: int | None = None,
    owner: str = "public",
    without: tuple[pd.DataFrame, str, str] | None = None,
    as_of: date | None = None,
) -> Forecast:
    """Save a new forecast with its base case, and return it with its number.

    ``without`` holds the values, title and description of the base case before approved
    assumptions, which is saved too. ``as_of`` is the day the data was read unless something newer,
    such as an approval, is in the forecast.
    """
    values = check_values(values, frequency_of(series))
    now = datetime.now(UTC)
    forecast = Forecast(
        ref=uuid.uuid4().hex,
        series=series,
        forecast_type=forecast_type,
        description=description,
        as_of=as_of or data_read_at.date(),
        data_to=data_to,
        data_read_at=data_read_at,
        method=method,
        code_version=code_version(),
        run_by=run_by,
        created=now,
        replaces=replaces,
        owner=owner,
    )
    base = Case(
        uuid.uuid4().hex, forecast.ref, "base", 0, case_title, case_description, run_by, now
    )
    if without:
        plain, title, words = without
        case = Case(uuid.uuid4().hex, forecast.ref, "without", 0, title, words, run_by, now)
        store.add_values(case.ref, check_values(plain, frequency_of(series)))
        store.add_case(case)
    store.add_values(base.ref, values)
    store.add_case(base)
    return replace(forecast, number=store.add_forecast(forecast))


def find(store: Store, number: int) -> Forecast:
    for forecast in store.forecasts():
        if forecast.number == number:
            return forecast
    raise ValueError(f"there is no forecast {forecast_id(number)}")


def add_scenario(
    store: Store,
    number: int,
    values: pd.DataFrame,
    *,
    title: str,
    description: str,
    made_by: str,
) -> Case:
    """Add an upside or downside to a saved forecast, and return it with its label.

    The values decide which it is. A saved case never changes, so a corrected scenario is
    added again under a new label.
    """
    forecast = find(store, number)
    cases = store.cases(forecast.ref)
    base = next(case for case in cases if case.kind == "base")
    values = check_values(values, frequency_of(forecast.series))
    kind = direction(values, store.values(base.ref))
    rank = 1 + max((case.rank for case in cases if case.kind == kind), default=0)
    now = datetime.now(UTC)
    case = Case(uuid.uuid4().hex, forecast.ref, kind, rank, title, description, made_by, now)
    store.add_values(case.ref, values)
    store.add_case(case)
    return case
