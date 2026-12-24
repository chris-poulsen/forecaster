"""The weekly outcome table.

Every outcome, public or supplied by an organization, is a DataFrame with one row per
region and week and these columns:

    region  name of the area
    week    the Monday the week starts on
    value   demand during that week, as a positive total
"""

from datetime import date, timedelta

import pandas as pd

COLUMNS = ["region", "week", "value"]


def week_start(day: date) -> pd.Timestamp:
    """Return the Monday of the week that contains ``day``."""
    return pd.Timestamp(day - timedelta(days=day.weekday()))


def validate(outcomes: pd.DataFrame) -> pd.DataFrame:
    """Return the table sorted, or raise ValueError if it breaks the format above."""
    missing = set(COLUMNS) - set(outcomes.columns)
    if missing:
        raise ValueError(f"outcomes is missing columns: {sorted(missing)}")
    if outcomes.duplicated(["region", "week"]).any():
        raise ValueError("outcomes has more than one row for the same region and week")
    if not (pd.DatetimeIndex(outcomes["week"]).day_of_week == 0).all():
        raise ValueError("every week must start on a Monday")
    if not (outcomes["value"] > 0).all():
        raise ValueError("every value must be a positive number")
    return outcomes[COLUMNS].sort_values(["region", "week"], ignore_index=True)


def known_as_of(outcomes: pd.DataFrame, as_of: date, lag_days: int = 0) -> pd.DataFrame:
    """Return only the weeks that had ended and been published by ``as_of``.

    ``lag_days`` is the delay between the end of a week and its publication.
    """
    published = outcomes["week"] + pd.Timedelta(days=7 + lag_days)
    return outcomes[published <= pd.Timestamp(as_of)]


def region_series(outcomes: pd.DataFrame, region: str) -> pd.Series:
    """Return one region's values indexed by week."""
    rows = outcomes[outcomes["region"] == region]
    return rows.set_index("week")["value"].sort_index()
