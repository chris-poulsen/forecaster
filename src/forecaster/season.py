"""The usual swing with the time of year, for series that rise and fall with it."""

import pandas as pd

YEARS = 5
"""Recent years that set the pattern. The middle one counts, so one odd year does not."""
FEWEST_YEARS = 3
"""Years needed before the pattern can be measured."""
CYCLE = {"week": 52, "month": 12, "quarter": 4}
"""Periods in a year."""
STEP = {"week": "7D", "month": "MS", "quarter": "QS"}


def position(index: pd.DatetimeIndex, frequency: str) -> pd.Index:
    """Return where each period sits in its year, such as 1 for January."""
    if frequency == "week":
        # Some years have a week 53, too rarely to have a pattern of its own.
        return pd.Index(index.isocalendar().week.clip(upper=52).astype(int))
    return index.month if frequency == "month" else index.quarter


def factors(
    history: pd.DataFrame | pd.Series, frequency: str = "month"
) -> pd.DataFrame | pd.Series:
    """Return how far each part of the year usually sits above or below the year around it.

    ``history`` is indexed by period. Pass only what was known at the time. A factor of 1.1 means
    a month usually runs 10% high. Raises ValueError if there are too few figures.
    """
    cycle = CYCLE[frequency]
    history = history.asfreq(STEP[frequency])
    around = history.rolling(cycle, center=True, min_periods=cycle - 1).mean()
    ratio = (history / around).dropna(how="all").iloc[-cycle * YEARS :]
    if len(ratio) < cycle * FEWEST_YEARS:
        raise ValueError("too few figures to measure the time of year")
    found = ratio.groupby(position(ratio.index, frequency)).median()
    return found / found.mean()


def carry_forward(
    history: pd.DataFrame, ahead: pd.DatetimeIndex, frequency: str = "month"
) -> pd.DataFrame:
    """Hold each column's latest value, adding back the usual swing of each period.

    ``history`` has a row per period and a column per area, with any gaps already decided.
    """
    swing = factors(history, frequency)
    latest = history.iloc[-1] / swing.loc[position(history.index[-1:], frequency)[0]]
    return pd.DataFrame(
        swing.loc[position(ahead, frequency)].to_numpy() * latest.to_numpy(),
        index=ahead,
        columns=history.columns,
    )
