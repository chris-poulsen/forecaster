"""The usual swing of each calendar month, for series that rise and fall with the time of year."""

import pandas as pd

YEARS = 5
"""Recent years that set the pattern. The middle one counts, so one odd year does not."""
FEWEST = 36
"""Months needed before the pattern can be measured."""


def factors(history: pd.DataFrame | pd.Series) -> pd.DataFrame | pd.Series:
    """Return how far each calendar month usually sits above or below the year around it.

    ``history`` is indexed by month. Pass only what was known at the time. A factor of 1.1 means
    a month usually runs 10% high. Raises ValueError if there are too few months.
    """
    history = history.asfreq("MS")
    around = history.rolling(12, center=True, min_periods=11).mean()
    ratio = (history / around).dropna(how="all").iloc[-12 * YEARS :]
    if len(ratio) < FEWEST:
        raise ValueError("too few figures to measure the time of year")
    found = ratio.groupby(ratio.index.month).median()
    return found / found.mean()


def carry_forward(history: pd.DataFrame, months: pd.DatetimeIndex) -> pd.DataFrame:
    """Hold each column's latest value, adding back the usual swing of each month.

    ``history`` has a row per month and a column per area, with any gaps already decided.
    """
    swing = factors(history)
    latest = history.iloc[-1] / swing.loc[history.index[-1].month]
    return pd.DataFrame(
        swing.loc[months.month].to_numpy() * latest.to_numpy(),
        index=months,
        columns=history.columns,
    )
