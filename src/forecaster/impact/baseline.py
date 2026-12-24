"""What demand would have been without the event."""

import pandas as pd

SEASON_WEEKS = 52
LEVEL_WEEKS = 8


class NotEnoughHistory(ValueError):
    """There is too little past data to make an estimate."""


def seasonal_baseline(history: pd.Series, weeks: pd.DatetimeIndex) -> pd.Series:
    """Predict ``weeks`` from the same weeks a year earlier, adjusted to the recent level.

    ``history`` must hold only values known when the forecast is made. It is also the
    benchmark that every more complex model has to beat.
    """
    if history.empty:
        raise NotEnoughHistory("no history before the forecast")
    season = pd.Timedelta(weeks=SEASON_WEEKS)
    recent = history.iloc[-LEVEL_WEEKS:]
    year_ago = history.reindex(recent.index - season)
    same_weeks = history.reindex(weeks - season)
    if len(recent) < LEVEL_WEEKS or year_ago.isna().any() or same_weeks.isna().any():
        raise NotEnoughHistory(
            f"the baseline needs {SEASON_WEEKS + LEVEL_WEEKS} weeks of unbroken history"
        )
    level_change = recent.mean() / year_ago.mean()
    return pd.Series(same_weeks.to_numpy() * level_change, index=weeks, name="baseline")
