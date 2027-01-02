"""One forecasting method for any series: test simple methods on its past, and use the winner.

It needs only the figures, so a public series and one that a person uploads are treated alike. Each
method forecasts from many past dates, seeing only the figures up to then. The one with the lowest
average miss is used, unless a simpler one is about as good. Its past misses set the range.

The choice itself is tested the same way: at each past date, choose from the misses known by then,
and see how that choice did. ``tested`` holds that result beside "no change".
"""

import warnings
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pandas as pd

from forecaster import season

RECENT = {"day": 28, "week": 13, "month": 3, "quarter": 1}
"""Periods averaged to give a recent level."""
GROWTH = (0.5, 2.0)
"""Growth beyond this is not repeated, so that a series starting from almost nothing cannot soar."""
TIE = 0.05
"""A method must cut the error of a simpler one by more than this share to be used instead."""
FEWEST_TESTS = 12
"""Past dates needed before anything but "no change" is trusted, or a range is given."""
SAME_SEASON, LAST_YEAR = "same-season-v1", "last-year-v2"
FAULTY_LAST_YEAR = "last-year-v1"
"""Growth was applied once, so a second year fell back to the first year's level."""
MOST_TESTS = 240
"""Past dates tested. Longer histories are tested at wider steps."""
RANGE = (0.1, 0.9)
"""The range covers the middle 80% of past misses."""


def no_change(history: pd.DataFrame, ahead: pd.DatetimeIndex, frequency: str) -> np.ndarray:
    if frequency == "day":
        # The latest day says little about tomorrow's weekday, so repeat the latest week.
        return history.iloc[-7:].to_numpy()[np.arange(len(ahead)) % 7]
    return np.tile(history.iloc[-1].to_numpy(), (len(ahead), 1))


def recent_average(history: pd.DataFrame, ahead: pd.DatetimeIndex, frequency: str) -> np.ndarray:
    recent = history.iloc[-RECENT[frequency] :]
    if frequency == "day":
        return recent.groupby(recent.index.day_of_week).mean().loc[ahead.day_of_week].to_numpy()
    return np.tile(recent.mean().to_numpy(), (len(ahead), 1))


def same_season(history: pd.DataFrame, ahead: pd.DatetimeIndex, frequency: str) -> np.ndarray:
    return season.carry_forward(history, ahead, frequency).to_numpy()


def last_year(history: pd.DataFrame, ahead: pd.DatetimeIndex, frequency: str) -> np.ndarray:
    """Repeat the last year, scaled by how recent figures compare with a year before them.

    Each further year is scaled again, so that it carries on from the one before.
    """
    cycle, recent = season.CYCLE[frequency], RECENT[frequency]
    if len(history) < cycle + recent:
        raise ValueError("too few figures to compare with a year earlier")
    values = history.to_numpy()
    growth = values[-recent:].mean(axis=0) / values[-recent - cycle : -cycle].mean(axis=0)
    growth = np.where(np.isfinite(growth), growth, np.nan)
    steps = np.arange(len(ahead))
    years = steps // cycle + 1
    return values[-cycle:][steps % cycle] * np.clip(growth, *GROWTH) ** years[:, None]


@dataclass(frozen=True)
class Method:
    id: str
    """Saved with each forecast. A changed method gets a new one."""
    title: str
    explained: str
    predict: Callable[[pd.DataFrame, pd.DatetimeIndex, str], np.ndarray]


METHODS = (
    Method(
        "no-change-v1",
        "No change",
        "The forecast stays at the latest figure.",
        no_change,
    ),
    Method(
        "recent-average-v1",
        "Recent average",
        "The forecast stays at the average of the latest three months.",
        recent_average,
    ),
    Method(
        SAME_SEASON,
        "Normal seasonal pattern",
        "The forecast stays at the latest figure, plus the normal rise and fall through the year.",
        same_season,
    ),
    Method(
        LAST_YEAR,
        "Repeat of last year",
        "The forecast repeats last year's pattern and continues its rate of growth.",
        last_year,
    ),
)
"""From the simplest to the least simple, which settles a near tie."""

DAILY = {
    "no-change-v1": ("Same day last week", "The forecast repeats the latest week."),
    "recent-average-v1": (
        "Recent weekdays",
        "Each day gets the average of the same weekday over the latest four weeks.",
    ),
    SAME_SEASON: (
        "Time of year and weekday",
        "Each day gets its weekday's recent level, plus the normal rise and fall through the year.",
    ),
    LAST_YEAR: (
        "Repeat of last year",
        "The forecast repeats the same weeks last year and continues their rate of growth.",
    ),
}
"""What each method does with a daily series, as a title and an explanation."""

TITLES = {method.id: method.title for method in METHODS} | {FAULTY_LAST_YEAR: "Repeat of last year"}
"""What to call the method of any saved forecast, including one no longer used."""


@dataclass(frozen=True)
class Result:
    method: Method
    values: pd.DataFrame
    """``region``, ``period``, ``low``, ``mid`` and ``high``. No range without enough tests."""
    misses: dict[str, float]
    """Each method's average miss over every test, as a share of the usual level."""
    tests: int
    """Past dates tested."""
    since: pd.Timestamp | None
    """The first date tested."""
    tested: pd.DataFrame
    """A row per date on which the choice itself was tested: what was chosen, its average miss,
    that of no change, and the share of figures inside the range."""
    frequency: str = "month"

    def describe(self) -> str:
        """Say what the method does, how it was chosen and how it did, for a saved forecast."""
        daily = self.frequency == "day"
        said = [DAILY[self.method.id][1] if daily else self.method.explained]
        if self.tests < FEWEST_TESTS:
            return f"{said[0]} We have too few figures to test other methods or give a range."
        off = self.misses[self.method.id]
        said.append(
            f"We tested {len(self.misses)} methods on {self.tests} past dates since "
            f"{self.since:%Y} and chose the simplest one that was about as accurate as the best. "
            f"Its forecasts were off by {off:.1%} of the usual level on average."
        )
        still = METHODS[0].id
        if self.method.id != still:
            simple = "Repeating last week" if daily else "A forecast of no change"
            said.append(f"{simple} was off by {self.misses[still]:.1%}.")
        if len(self.tested):
            said.append(
                "We aim for the range to cover 8 in 10 outcomes. In these tests it covered "
                f"{self.tested['covered'].mean():.0%}."
            )
        if LAST_YEAR not in self.misses:
            said.append("We have too little history to measure a seasonal pattern.")
        return " ".join(said)


def prepare(table: pd.DataFrame, frequency: str) -> pd.DataFrame:
    """Return ``region``, ``period`` and ``value`` rows as a column per area.

    A gap takes the figure before it, never one after it.
    """
    wide = table.pivot(index="period", columns="region", values="value")
    wide.index = pd.to_datetime(wide.index)
    return wide.asfreq(season.STEP[frequency]).ffill().astype(float)


def _start(figures: int, frequency: str) -> tuple[int, list[int]]:
    """Return the first row to forecast from, and the methods that can be tested from there.

    A method that needs years of figures is tested only if enough past dates are left to test it.
    """
    cycle, recent = season.CYCLE[frequency], RECENT[frequency]
    every = range(len(METHODS))
    without_season = [n for n in every if METHODS[n].id != SAME_SEASON]
    enough = max(FEWEST_TESTS, cycle)
    for first, methods in (
        (cycle * (season.FEWEST_YEARS + 1), list(every)),
        (cycle + recent, without_season),
    ):
        if figures - 1 - first >= enough:
            return first, methods
    return recent, [n for n in without_season if METHODS[n].id != LAST_YEAR]


def _replay(
    history: pd.DataFrame,
    frequency: str,
    steps: int,
    start: tuple[int, list[int]] | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Forecast from past dates. Return their row numbers, and every miss.

    Misses are by method, date, step ahead and area, as a share of the area's average over the
    year before the date. That is defined even where a figure is zero.
    """
    cycle = season.CYCLE[frequency]
    values = history.to_numpy()
    # From here each of these methods has the figures it needs, so that all face the same tests.
    first, methods = start or _start(len(values), frequency)
    origins = np.arange(first, len(values) - 1)
    stride = -(-len(origins) // MOST_TESTS) or 1
    if frequency == "day" and stride % 7 == 0:
        stride += 1  # Or every test would start on the same weekday.
    origins = origins[::stride]
    misses = np.full((len(METHODS), len(origins), steps, values.shape[1]), np.nan)
    for row, origin in enumerate(origins):
        known = history.iloc[: origin + 1]
        ahead = pd.date_range(known.index[-1], periods=steps + 1, freq=season.STEP[frequency])[1:]
        level = np.nanmean(np.abs(values[max(origin + 1 - cycle, 0) : origin + 1]), axis=0)
        level = np.where(level > 0, level, np.nan)
        actual = values[origin + 1 : origin + 1 + steps]
        for number in methods:
            with np.errstate(divide="ignore", invalid="ignore"):
                predicted = METHODS[number].predict(known, ahead, frequency)[: len(actual)]
            predicted = np.where(np.isfinite(predicted), predicted, np.nan)
            misses[number, row, : len(actual)] = (actual - predicted) / level
    # A figure that some method could not forecast is left out for all of them.
    misses[:, np.isnan(misses[methods]).any(axis=0)] = np.nan
    return origins, misses


def replay(
    history: pd.DataFrame, frequency: str, steps: int, chosen: Method
) -> tuple[np.ndarray, np.ndarray]:
    """Return the row number of each past date, and one method's misses by date and step.

    ``history`` has a single column. Dates start as soon as this method has the figures it needs.
    """
    cycle = season.CYCLE[frequency]
    first = {
        SAME_SEASON: cycle * (season.FEWEST_YEARS + 1),
        LAST_YEAR: cycle + RECENT[frequency],
    }.get(chosen.id, RECENT[frequency])
    number = METHODS.index(chosen)
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", "Mean of empty slice|invalid value|divide")
        origins, misses = _replay(history, frequency, steps, (first, [number]))
    return origins, misses[number, :, :, 0]


def _choose(misses: np.ndarray) -> int:
    """Return the number of the simplest method that is about as good as the best."""
    if not np.isfinite(misses).any():
        return 0
    errors = np.nanmean(np.abs(misses), axis=(1, 2, 3))
    return int(np.flatnonzero(errors * (1 - TIE) <= np.nanmin(errors))[0])


def _spread(misses: np.ndarray) -> np.ndarray:
    """Return the low and high miss by step, from one method's misses. Never narrows with time."""
    low, high = (
        np.array([np.nanquantile(step, q) if np.isfinite(step).any() else np.nan for step in rows])
        for q, rows in ((q, misses.swapaxes(0, 1)) for q in RANGE)
    )
    # The latest steps can have no outcome yet, and take the widest range before them.
    return np.array([np.fmin.accumulate(np.fmin(low, 0)), np.fmax.accumulate(np.fmax(high, 0))])


def _test_choice(origins: np.ndarray, misses: np.ndarray, index: pd.Index) -> pd.DataFrame:
    """At each past date, choose from the misses known by then, and score that choice."""
    steps = np.arange(1, misses.shape[2] + 1)
    rows = []
    for row in range(FEWEST_TESTS, len(origins)):
        arrived = origins[:row, None] + steps <= origins[row]
        known = np.where(arrived[None, :, :, None], misses[:, :row], np.nan)
        if np.isfinite(known[0, :, 0]).any(axis=1).sum() < FEWEST_TESTS:
            continue
        chosen = _choose(known)
        low, high = _spread(known[chosen])
        outcome = misses[chosen, row]
        there = np.isfinite(outcome)
        if not there.any():
            continue
        inside = (outcome >= low[:, None]) & (outcome <= high[:, None])
        rows.append(
            {
                "period": index[origins[row]],
                "method": METHODS[chosen].id,
                "miss": np.abs(outcome[there]).mean(),
                "no_change": np.abs(misses[0, row][there]).mean(),
                "covered": inside[there].mean(),
            }
        )
    return pd.DataFrame(rows, columns=["period", "method", "miss", "no_change", "covered"])


def run(history: pd.DataFrame, frequency: str, steps: int) -> Result:
    """Forecast ``steps`` periods ahead. ``history`` comes from ``prepare``."""
    with warnings.catch_warnings():
        # An area that starts late, or a step with no outcome yet, has nothing to average.
        warnings.filterwarnings("ignore", "Mean of empty slice|All-NaN|invalid value|divide")
        return _run(history, frequency, steps)


def _run(history: pd.DataFrame, frequency: str, steps: int) -> Result:
    origins, misses = _replay(history, frequency, steps)
    enough = len(origins) >= FEWEST_TESTS
    chosen = _choose(misses) if enough else 0
    ahead = pd.date_range(history.index[-1], periods=steps + 1, freq=season.STEP[frequency])[1:]
    mid = np.maximum(METHODS[chosen].predict(history, ahead, frequency), 0)
    low = high = np.full_like(mid, np.nan)
    if enough:
        level = np.nanmean(np.abs(history.to_numpy()[-season.CYCLE[frequency] :]), axis=0)
        down, up = _spread(misses[chosen])
        low = np.maximum(mid + down[:, None] * level, 0)
        high = mid + up[:, None] * level
    values = pd.DataFrame(
        {
            "region": np.tile(history.columns, steps),
            "period": ahead.repeat(history.shape[1]),
            "low": low.ravel(),
            "mid": mid.ravel(),
            "high": high.ravel(),
        }
    )
    errors = {
        method.id: float(np.nanmean(np.abs(misses[number])))
        for number, method in enumerate(METHODS)
        if np.isfinite(misses[number]).any()
    }
    since = history.index[origins[0]] if len(origins) else None
    tested = _test_choice(origins, misses, history.index)
    return Result(METHODS[chosen], values, errors, len(origins), since, tested, frequency)
