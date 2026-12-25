"""The observations table, which holds every series in one shape.

One row per series, region and period, with these columns:

    series  id in the catalogue
    region  state or territory code, or a census region such as ``south``
    period  first day of the week (a Monday), month, quarter or year
    value   the figure, in the series' unit
"""

from datetime import date

import pandas as pd

from forecaster.series.catalogue import CATALOGUE
from forecaster.states import CENSUS_REGIONS, REGION_OF, STATES

COLUMNS = ["series", "region", "period", "value"]
KEYS = ["series", "region", "period"]

LENGTHS = {
    "week": pd.DateOffset(weeks=1),
    "month": pd.DateOffset(months=1),
    "quarter": pd.DateOffset(months=3),
    "year": pd.DateOffset(years=1),
}
STARTS = {
    "week": lambda days: days.day_of_week == 0,
    "month": lambda days: days.is_month_start,
    "quarter": lambda days: days.is_quarter_start,
    "year": lambda days: days.is_year_start,
}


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
    unknown = set(table["series"]) - set(CATALOGUE)
    if unknown:
        raise ValueError(f"observations have unknown series: {sorted(unknown)}")
    for series, rows in table.groupby("series"):
        areas = STATES if CATALOGUE[series].area == "state" else CENSUS_REGIONS
        unknown = set(rows["region"]) - set(areas)
        if unknown:
            raise ValueError(f"{series} has unknown regions: {sorted(unknown)}")
        days = pd.DatetimeIndex(rows["period"])
        if not STARTS[CATALOGUE[series].frequency](days).all():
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
        published = rows["period"] + LENGTHS[about.frequency] + pd.Timedelta(days=about.lag_days)
        kept.append(rows[published <= pd.Timestamp(as_of)])
    return pd.concat(kept) if kept else observations


def for_state(observations: pd.DataFrame, series: str, state: str) -> pd.Series:
    """Return one series for a state, indexed by period.

    A series published only by census region gives the figure of the state's region, so it is
    the same for every state there. It is empty for territories, which are in no region.
    """
    area = state if CATALOGUE[series].area == "state" else REGION_OF.get(state)
    rows = observations[(observations["series"] == series) & (observations["region"] == area)]
    return rows.set_index("period")["value"].sort_index()
