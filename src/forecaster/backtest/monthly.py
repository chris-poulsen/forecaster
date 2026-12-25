"""Backtest monthly forecasts of a series, and test whether drivers improve them.

On the first of each month, forecast the next six months for every state from what had been
published by then. Three forecasts are compared:

    unchanged  the latest known value, carried forward
    baseline   the same months a year earlier, scaled to the recent level
    model      the baseline, corrected by a regression on past growth and on the drivers

The regression is refitted each January. It learns, over all states together, how far the
baseline was off in earlier forecasts whose outcomes had been published by then.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd

from forecaster.series.catalogue import CATALOGUE
from forecaster.series.observations import known_as_of

MONTHS_AHEAD = 6
RECENT = {"week": 13, "month": 3, "quarter": 1}
"""Periods averaged to give a series' recent level."""
YEAR = {"week": 52, "month": 12, "quarter": 4}
MIN_TRAINING_MONTHS = 60
"""Months of past forecasts needed before the regression is first fitted."""

KEYS = ["as_of", "region", "ahead"]


def wide(observations: pd.DataFrame, series: str) -> pd.DataFrame:
    """Return a series with a row per period and a column per state.

    A missing period takes the value before it, never one after it.
    """
    rows = observations[observations["series"] == series]
    table = rows.pivot(index="period", columns="region", values="value")
    step = {"week": "7D", "month": "MS", "quarter": "QS"}[CATALOGUE[series].frequency]
    return table.reindex(pd.date_range(table.index[0], table.index[-1], freq=step)).ffill()


def yearly_growth(table: pd.DataFrame, frequency: str, back: int = 0) -> pd.Series:
    """Return the log growth of the recent level over a year, ``back`` periods ago."""
    last = len(table) - back
    recent, year = RECENT[frequency], YEAR[frequency]
    if last < recent + year:
        return pd.Series(np.nan, index=table.columns)
    now = table.iloc[last - recent : last].mean()
    before = table.iloc[last - recent - year : last - year].mean()
    return np.log(now / before)


def monthly_baseline(history: pd.DataFrame, months: pd.DatetimeIndex) -> pd.DataFrame:
    """Predict ``months`` from the same months a year earlier, scaled to the recent level."""
    growth = np.exp(yearly_growth(history, "month"))
    years = pd.DataFrame(
        {month: history.reindex([month - pd.DateOffset(years=1)]).iloc[0] for month in months}
    ).T
    return years * growth


def forecast_inputs(
    observations: pd.DataFrame, target: str, drivers: Sequence[str], as_of: date
) -> pd.DataFrame:
    """Return the simple forecasts and the model's inputs, using only what was then published."""
    known = known_as_of(observations, as_of)
    history = wide(known, target)
    months = pd.date_range(as_of, periods=MONTHS_AHEAD, freq="MS")
    inputs = pd.DataFrame({"growth": yearly_growth(history, "month")})
    inputs["earlier_growth"] = yearly_growth(history, "month", back=6)
    for driver in drivers:
        arrived = (known["series"] == driver).any()
        frequency = CATALOGUE[driver].frequency
        inputs[driver] = yearly_growth(wide(known, driver), frequency) if arrived else np.nan
    baseline = monthly_baseline(history, months)
    parts = [
        inputs.assign(
            as_of=pd.Timestamp(as_of),
            month=month,
            ahead=ahead,
            unchanged=history.iloc[-1],
            baseline=baseline.loc[month],
        )
        for ahead, month in enumerate(months)
    ]
    return pd.concat(parts).rename_axis("region").reset_index()


def add_model(table: pd.DataFrame, columns: Sequence[str], lag_days: int) -> pd.Series:
    """Return the corrected forecasts, fitting each year on outcomes published before it."""
    result = pd.Series(np.nan, index=table.index)
    miss = np.log(table["actual"] / table["baseline"])
    usable = np.isfinite(table[list(columns)]).all(axis=1) & np.isfinite(np.log(table["baseline"]))
    published = table["month"] + pd.DateOffset(months=1) + pd.Timedelta(days=lag_days)
    for year in sorted(set(table["as_of"].dt.year)):
        train = usable & miss.notna() & (published <= pd.Timestamp(year, 1, 1))
        for ahead in range(MONTHS_AHEAD):
            now = usable & (table["as_of"].dt.year == year) & (table["ahead"] == ahead)
            past = train & (table["ahead"] == ahead)
            if not now.any() or table.loc[past, "as_of"].nunique() < MIN_TRAINING_MONTHS:
                continue
            x = np.column_stack([np.ones(past.sum()), table.loc[past, list(columns)]])
            weights = np.linalg.lstsq(x, miss[past], rcond=None)[0]
            inputs = np.column_stack([np.ones(now.sum()), table.loc[now, list(columns)]])
            result[now] = table.loc[now, "baseline"] * np.exp(inputs @ weights)
    return result


@dataclass(frozen=True)
class MonthlyBacktest:
    """One row per state, forecast date and month ahead, with each forecast and the outcome."""

    forecasts: pd.DataFrame
    methods: tuple[str, ...]

    def errors(self, start: date | None = None, end: date | None = None) -> pd.Series:
        """Mean absolute percentage error of each method, for forecasts made in a period.

        ``start`` is included and ``end`` is not.
        """
        chosen = self.forecasts
        if start is not None:
            chosen = chosen[chosen["as_of"] >= pd.Timestamp(start)]
        if end is not None:
            chosen = chosen[chosen["as_of"] < pd.Timestamp(end)]
        misses = chosen[list(self.methods)].div(chosen["actual"], axis=0) - 1
        return misses.abs().mean()


def run_monthly_backtest(
    observations: pd.DataFrame,
    target: str,
    models: dict[str, Sequence[str]],
    first: date,
    test_from: date,
) -> MonthlyBacktest:
    """Forecast ``target`` on the first of every month, with one model per set of drivers.

    Forecasts from ``first`` are used for fitting, and those from ``test_from`` are scored.
    All methods are scored on the same rows, so that their errors can be compared.
    """
    drivers = sorted({driver for chosen in models.values() for driver in chosen})
    observations = observations[observations["series"].isin([target, *drivers])]
    actual = observations[observations["series"] == target].rename(
        columns={"period": "month", "value": "actual"}
    )[["region", "month", "actual"]]
    dates = pd.date_range(first, actual["month"].max(), freq="MS")
    table = pd.concat(
        [forecast_inputs(observations, target, drivers, day.date()) for day in dates],
        ignore_index=True,
    ).merge(actual, how="left", on=["region", "month"])

    for name, chosen in models.items():
        columns = ["growth", "earlier_growth", *chosen]
        table[name] = add_model(table, columns, CATALOGUE[target].lag_days)
    methods = ("unchanged", "baseline", *models)
    scored = table[table["as_of"] >= pd.Timestamp(test_from)].dropna(subset=["actual", *methods])
    if scored.empty:
        raise ValueError("no forecast could be scored")
    return MonthlyBacktest(scored[[*KEYS, "month", "actual", *methods]], methods)
