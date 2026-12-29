"""Backtest monthly forecasts of a series, and test whether drivers improve them.

On the first of each month, forecast the next six months for every state from what had been
published by then. Three forecasts are compared:

    unchanged  the latest known value, carried forward
    baseline   the same months a year earlier, scaled to the recent level
    model      the baseline, corrected by a regression on past growth and on the drivers

The regression is refitted each January. It learns, over all states together, how far the
baseline was off in earlier forecasts whose outcomes had been published by then. A model can also
use the phases of stories, and can correct "unchanged" instead of the baseline.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd

from forecaster import season
from forecaster.series.catalogue import CATALOGUE
from forecaster.series.observations import known_as_of
from forecaster.stories import Story, phase_inputs
from forecaster.targets import TARGETS

MONTHS_AHEAD = 6
RECENT = {"week": 13, "month": 3, "quarter": 1}
"""Periods averaged to give a series' recent level."""
YEAR = {"week": 52, "month": 12, "quarter": 4}
MIN_TRAINING_MONTHS = 60
"""Months of past forecasts needed before the regression is first fitted."""

KEYS = ["as_of", "region", "ahead"]
SAME_SEASON = "same season"
"""The latest value with each month's usual swing added back, for series that have one."""


@dataclass(frozen=True)
class Model:
    """What a regression corrects, and what it learns from."""

    drivers: tuple[str, ...] = ()
    stories: bool = False
    corrects: str = "baseline"
    """``baseline`` is corrected using past growth, drivers and stories. ``unchanged`` is
    corrected by stories alone, so it stays the same until a story has been seen before."""

    def __post_init__(self) -> None:
        if self.corrects not in ("baseline", "unchanged"):
            raise ValueError(f"cannot correct {self.corrects!r}")
        if self.corrects == "unchanged" and (self.drivers or not self.stories):
            raise ValueError("only stories can correct the unchanged forecast")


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
    seasonal = target in TARGETS and TARGETS[target].seasonal
    if seasonal:
        try:
            carried = season.carry_forward(history, months)
        except ValueError:
            carried = pd.DataFrame(np.nan, index=months, columns=history.columns)
    parts = [
        inputs.assign(
            as_of=pd.Timestamp(as_of),
            month=month,
            ahead=ahead,
            unchanged=history.iloc[-1],
            baseline=baseline.loc[month],
            **({SAME_SEASON: carried.loc[month]} if seasonal else {}),
        )
        for ahead, month in enumerate(months)
    ]
    return pd.concat(parts).rename_axis("region").reset_index()


def add_model(
    table: pd.DataFrame, model: Model, story_columns: Sequence[str], lag_days: int
) -> pd.Series:
    """Return the corrected forecasts, fitting each year on outcomes published before it."""
    start = table[model.corrects]
    inputs = pd.DataFrame(index=table.index)
    if model.corrects == "baseline":
        inputs = table[["growth", "earlier_growth", *model.drivers]].assign(always=1.0)
    if model.stories:
        inputs = inputs.join(table[list(story_columns)])
    result = pd.Series(np.nan, index=table.index)
    miss = np.log(table["actual"] / start)
    usable = np.isfinite(inputs).all(axis=1) & np.isfinite(np.log(start))
    published = table["month"] + pd.DateOffset(months=1) + pd.Timedelta(days=lag_days)
    for year in sorted(set(table["as_of"].dt.year)):
        train = usable & miss.notna() & (published <= pd.Timestamp(year, 1, 1))
        for ahead in range(MONTHS_AHEAD):
            now = usable & (table["as_of"].dt.year == year) & (table["ahead"] == ahead)
            past = train & (table["ahead"] == ahead)
            if not now.any() or table.loc[past, "as_of"].nunique() < MIN_TRAINING_MONTHS:
                continue
            # A story not seen before is a column of zeros, which gets a weight of zero.
            weights = np.linalg.lstsq(inputs[past].to_numpy(), miss[past], rcond=None)[0]
            result[now] = start[now] * np.exp(inputs[now].to_numpy() @ weights)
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


def prepare(
    observations: pd.DataFrame, target: str, drivers: Sequence[str], first: date
) -> pd.DataFrame:
    """Return the inputs and outcomes of a forecast on the first of every month from ``first``."""
    observations = observations[observations["series"].isin([target, *drivers])]
    actual = observations[observations["series"] == target].rename(
        columns={"period": "month", "value": "actual"}
    )[["region", "month", "actual"]]
    dates = pd.date_range(first, actual["month"].max(), freq="MS")
    return pd.concat(
        [forecast_inputs(observations, target, drivers, day.date()) for day in dates],
        ignore_index=True,
    ).merge(actual, how="left", on=["region", "month"])


def score(
    table: pd.DataFrame,
    target: str,
    models: Mapping[str, Model],
    test_from: date,
    phases: pd.DataFrame | None = None,
) -> MonthlyBacktest:
    """Fit and score each model on a table from ``prepare``.

    ``phases`` has a row per forecast date and a column per story and phase, from
    ``phase_inputs``.
    """
    story_columns = [] if phases is None else list(phases.columns)
    if any(model.stories for model in models.values()) and not story_columns:
        raise ValueError("a model uses stories, but none were given")
    if phases is not None:
        table = table.merge(phases, how="left", left_on="as_of", right_index=True)
    fitted = {
        name: add_model(table, model, story_columns, CATALOGUE[target].lag_days)
        for name, model in models.items()
    }
    table = table.assign(**fitted)
    simple = ("unchanged", "baseline", *([SAME_SEASON] if SAME_SEASON in table else []))
    methods = (*simple, *models)
    scored = table[table["as_of"] >= pd.Timestamp(test_from)].dropna(subset=["actual", *methods])
    if scored.empty:
        raise ValueError("no forecast could be scored")
    return MonthlyBacktest(scored[[*KEYS, "month", "actual", *methods]], methods)


def run_monthly_backtest(
    observations: pd.DataFrame,
    target: str,
    models: Mapping[str, Model],
    first: date,
    test_from: date,
    stories: Sequence[Story] = (),
) -> MonthlyBacktest:
    """Forecast ``target`` on the first of every month with each model.

    Forecasts from ``first`` are used for fitting, and those from ``test_from`` are scored.
    All methods are scored on the same rows, so that their errors can be compared.
    """
    drivers = sorted({driver for model in models.values() for driver in model.drivers})
    table = prepare(observations, target, drivers, first)
    phases = phase_inputs(stories, sorted(set(table["as_of"]))) if stories else None
    return score(table, target, models, test_from, phases)
