"""The observations table, which holds every series in one shape.

One row per series, region and period, with these columns:

    series  id in the catalogue
    region  state or territory code
    period  first day of the week (a Monday) or month
    value   the figure, in the series' unit
"""

from datetime import date

import pandas as pd

from forecaster.series.catalogue import CATALOGUE
from forecaster.states import STATES

COLUMNS = ["series", "region", "period", "value"]
KEYS = ["series", "region", "period"]


def validate(observations: pd.DataFrame) -> pd.DataFrame:
    """Return the table sorted, or raise ValueError if it breaks the format above."""
    missing = set(COLUMNS) - set(observations.columns)
    if missing:
        raise ValueError(f"observations are missing columns: {sorted(missing)}")
    table = observations[COLUMNS]
    if table.empty or table.isna().any().any():
        raise ValueError("observations are empty or have empty values")
    if table.duplicated(KEYS).any():
        raise ValueError("observations have more than one row for the same series and period")
    unknown = (set(table["series"]) - set(CATALOGUE)) | (set(table["region"]) - set(STATES))
    if unknown:
        raise ValueError(f"observations have unknown series or regions: {sorted(unknown)}")
    for series, periods in table.groupby("series")["period"]:
        days = pd.DatetimeIndex(periods)
        weekly = CATALOGUE[series].frequency == "week"
        if not ((days.day_of_week == 0) if weekly else (days.day == 1)).all():
            raise ValueError(f"{series}: a period does not start on the right day")
    return table.sort_values(KEYS, ignore_index=True)


def from_outcomes(series: str, outcomes: pd.DataFrame, period: str) -> pd.DataFrame:
    """Turn a table with ``region``, ``value`` and a ``period`` column into observations."""
    renamed = outcomes.rename(columns={period: "period"})
    return validate(renamed.assign(series=series))


def known_as_of(observations: pd.DataFrame, as_of: date) -> pd.DataFrame:
    """Return only the periods that had ended and been published by ``as_of``.

    Uses each series' usual publication delay. Values may still include later revisions.
    """
    kept = []
    for series, rows in observations.groupby("series"):
        about = CATALOGUE[series]
        length = pd.DateOffset(weeks=1) if about.frequency == "week" else pd.DateOffset(months=1)
        published = rows["period"] + length + pd.Timedelta(days=about.lag_days)
        kept.append(rows[published <= pd.Timestamp(as_of)])
    return pd.concat(kept) if kept else observations
