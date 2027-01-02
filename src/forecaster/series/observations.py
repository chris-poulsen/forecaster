"""The observations table, which holds every series in one shape.

One row per series, region and period, with these columns:

    series  id in the catalogue
    region  state or territory code, or a census region such as ``south``
    period  the day, or the first day of the week (a Monday), month, quarter or year
    value   the figure, in the series' unit

Figures for a county or city have the same columns and ``level``, which says which of the two each
row is. Their ``region`` is a Census code (see ``forecaster.areas``). They are kept apart from the
table above, so that adding up a series never counts a county and its state twice.
"""

from datetime import date

import pandas as pd

from forecaster import areas
from forecaster.series.catalogue import CATALOGUE
from forecaster.states import CENSUS_REGIONS, REGION_OF, STATES

COLUMNS = ["series", "region", "period", "value"]
KEYS = ["series", "region", "period"]
LOCAL_COLUMNS = ["series", "level", "region", "period", "value"]

LENGTHS = {
    "day": pd.DateOffset(days=1),
    "week": pd.DateOffset(weeks=1),
    "month": pd.DateOffset(months=1),
    "quarter": pd.DateOffset(months=3),
    "year": pd.DateOffset(years=1),
}
STARTS = {
    "day": lambda days: days == days.normalize(),
    "week": lambda days: days.day_of_week == 0,
    "month": lambda days: days.is_month_start,
    "quarter": lambda days: days.is_quarter_start,
    "year": lambda days: days.is_year_start,
}


def _checked(
    observations: pd.DataFrame, columns: list[str], frequencies: dict[str, str]
) -> pd.DataFrame:
    """Return those columns, or raise ValueError for what any observations table must not have."""
    missing = set(columns) - set(observations.columns)
    if missing:
        raise ValueError(f"observations are missing columns: {sorted(missing)}")
    table = observations[columns]
    if table.empty or table.isna().any().any():
        raise ValueError("observations are empty or have empty values")
    if table.duplicated(KEYS).any():
        raise ValueError("observations have more than one row for the same series and period")
    unknown = set(table["series"]) - set(frequencies)
    if unknown:
        raise ValueError(f"observations have unknown series: {sorted(unknown)}")
    for series, rows in table.groupby("series"):
        days = pd.DatetimeIndex(rows["period"])
        if not STARTS[frequencies[series]](days).all():
            raise ValueError(f"{series}: a period does not start on the right day")
    return table


def validate(observations: pd.DataFrame) -> pd.DataFrame:
    """Return the table of state or region figures sorted, or raise ValueError."""
    table = _checked(observations, COLUMNS, {s.id: s.frequency for s in CATALOGUE.values()})
    for series, rows in table.groupby("series"):
        known = STATES if CATALOGUE[series].area == "state" else CENSUS_REGIONS
        unknown = set(rows["region"]) - set(known)
        if unknown:
            raise ValueError(f"{series} has unknown regions: {sorted(unknown)}")
    return table.sort_values(KEYS, ignore_index=True)


def validate_local(
    observations: pd.DataFrame, frequencies: dict[str, str] | None = None
) -> pd.DataFrame:
    """Return the table of county and city figures sorted, or raise ValueError.

    ``frequencies`` says how often each series comes where that differs from the catalogue.
    """
    known = {s.id: s.frequency for s in CATALOGUE.values()} | (frequencies or {})
    table = _checked(observations, LOCAL_COLUMNS, known)
    for code, level in table[["region", "level"]].drop_duplicates().itertuples(index=False):
        if level not in areas.LOCAL or areas.level_of(code) != level:
            raise ValueError(f"{code!r} is not the code of a {level}")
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
