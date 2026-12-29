"""Test whether a public series, such as unemployment, improves the forecast of another series.

It uses only what the public series had shown by each past date, so no forecast of the public
series is needed. When its growth had lately picked up, did the usual method then forecast too low?
The size of that link is learned from earlier dates and tried on later ones. A series is used only
if it makes those later forecasts clearly more accurate, in both halves of the test.
"""

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from forecaster import method, season
from forecaster.series.catalogue import CATALOGUE
from forecaster.series.observations import LENGTHS, for_state

AVERAGED = {"week": 4, "month": 3, "quarter": 1}
"""Latest periods of the public series averaged, to steady it."""
QUARTER = {"week": 13, "month": 3, "quarter": 1}
YEAR = {"week": 52, "month": 12, "quarter": 4}
FEWEST_CYCLES = 2
"""Years of past dates needed to learn from. With one, series that did not matter often passed."""

USED, HELPED, UNHELPFUL, TOO_SHORT, NO_DATA = "used", "helped", "unhelpful", "short", "none"
VERDICTS = (USED, HELPED, UNHELPFUL, TOO_SHORT, NO_DATA)


@dataclass(frozen=True)
class Cause:
    """What the test of one public series found."""

    series: str
    verdict: str
    before: float = 0.0
    """Average miss without it on the dates tested, as a share of the usual level."""
    after: float = 0.0
    tests: int = 0
    effect: float = 0.0
    """How far it moves the end of the forecast, as a share. Zero unless it is used."""

    def describe(self) -> str:
        change = f"from {self.before:.1%} to {self.after:.1%}"
        tested = f"on {self.tests} past dates"
        return {
            USED: f"used. It cut the average miss {change} {tested}. It moves the end of the "
            f"forecast by {self.effect:+.0%}.",
            HELPED: f"not used. It cut the miss {change} {tested}, but another one helped more.",
            UNHELPFUL: f"not used. The average miss went {change} {tested}, which is not a clear "
            "and steady gain.",
            TOO_SHORT: "not tested. This takes about three and a half years of history.",
            NO_DATA: "not tested. It has no figures for your state and dates.",
        }[self.verdict]


def offered(hidden: Collection[str] = ()) -> list[str]:
    """Return the series that can be tested: those published often enough to show a recent turn.

    ``hidden`` holds suggested series that nobody has approved, which have no figures yet.
    """
    return [
        about.id
        for about in CATALOGUE.values()
        if about.frequency in YEAR and about.category != "benefit rules" and about.id not in hidden
    ]


def standing(values: pd.Series, series: str, dates: pd.DatetimeIndex) -> np.ndarray:
    """Return how far the series' yearly growth had changed over a quarter, as known on each date.

    ``values`` is indexed by the first day of each period. Missing where too little was published.
    """
    about = CATALOGUE[series]
    if about.frequency not in YEAR or not len(values):
        return np.full(len(dates), np.nan)
    steady = values.asfreq(season.STEP[about.frequency]).ffill(limit=2)
    steady = steady.where(steady > 0).rolling(AVERAGED[about.frequency]).mean()
    growth = np.log(steady / steady.shift(YEAR[about.frequency]))
    # Growth on a year earlier leaves out the season, and its change shows a recent turn.
    growth = (growth - growth.shift(QUARTER[about.frequency])).dropna()
    published = growth.index + LENGTHS[about.frequency] + pd.Timedelta(days=about.lag_days)
    place = np.searchsorted(published.to_numpy(), dates.to_numpy(), side="right") - 1
    if not len(growth):
        return np.full(len(dates), np.nan)
    found = np.where(place >= 0, growth.to_numpy()[place], np.nan)
    # A series that stopped being published says nothing about now.
    age = dates.to_numpy() - published.to_numpy()[np.maximum(place, 0)]
    return np.where(age <= np.timedelta64(200, "D"), found, np.nan)


def _link(misses: np.ndarray, stood: np.ndarray, reach: np.ndarray) -> tuple[float, float]:
    """Return the usual standing, and how far misses follow a departure from it."""
    usual = stood.mean()
    pull = (stood - usual)[:, None] * reach
    there = np.isfinite(misses)
    # Forecasts from nearby dates miss together, so a year of weeks holds only a few separate
    # lessons. This pulls a link seen in few of them towards none.
    doubt = np.nanvar(misses) * misses.shape[1] ** 2
    return usual, float(
        (np.where(there, misses, 0) * pull).sum() / ((pull**2 * there).sum() + doubt)
    )


def _try(misses: np.ndarray, origins: np.ndarray, stood: np.ndarray, frequency: str):
    """Return the misses without and with the series at each later date, or None if too few."""
    steps = misses.shape[1]
    # The effect builds up over the forecast.
    reach = np.arange(1, steps + 1) / steps
    fewest = max(method.FEWEST_TESTS, FEWEST_CYCLES * season.CYCLE[frequency])
    without, with_it = [], []
    for row in range(len(origins)):
        if not np.isfinite(stood[row]):
            continue
        arrived = origins[:row, None] + np.arange(1, steps + 1) <= origins[row]
        ready = np.isfinite(stood[:row]) & arrived.any(axis=1)
        if origins[row] - origins[0] < fewest or ready.sum() < method.FEWEST_TESTS:
            continue
        known = np.where(arrived, misses[:row], np.nan)[ready]
        usual, link = _link(known, stood[:row][ready], reach)
        without.append(misses[row])
        with_it.append(misses[row] - link * (stood[row] - usual) * reach)
    if len(without) < method.FEWEST_TESTS or np.isfinite(without).any(axis=1).sum() < fewest / 2:
        return None
    return np.array(without), np.array(with_it)


def _clear(without: np.ndarray, with_it: np.ndarray) -> bool:
    """Say whether the gain is clear overall and there in both halves."""
    half = len(without) // 2
    gains = [
        1 - np.nanmean(np.abs(with_it[part])) / np.nanmean(np.abs(without[part]))
        for part in (slice(None), slice(half), slice(half, None))
    ]
    return gains[0] > method.TIE and min(gains[1:]) > 0


@dataclass(frozen=True)
class Outcome:
    values: pd.DataFrame
    causes: tuple[Cause, ...]


def adjust(
    history: pd.Series,
    frequency: str,
    chosen: method.Method,
    values: pd.DataFrame,
    public: Mapping[str, pd.Series],
) -> Outcome:
    """Test each public series, and move the forecast by the one that helps most.

    ``history`` has no gaps, ``values`` is the forecast by ``chosen`` with ``low``, ``mid`` and
    ``high`` by period, and ``public`` holds the figures of each series for the right area.
    """
    steps = len(values)
    origins, misses = method.replay(history.to_frame(), frequency, steps, chosen)
    ends = history.index + pd.tseries.frequencies.to_offset(season.STEP[frequency])
    level = np.abs(history.to_numpy()[-season.CYCLE[frequency] :]).mean()
    reach = np.arange(1, steps + 1) / steps
    found, moves = [], {}
    for series, figures in public.items():
        stood = standing(figures, series, ends)
        if not np.isfinite(stood[-1]):
            found.append(Cause(series, NO_DATA))
            continue
        tried = _try(misses, origins, stood[origins], frequency) if len(origins) else None
        if tried is None:
            found.append(Cause(series, TOO_SHORT))
            continue
        before, after = (float(np.nanmean(np.abs(side))) for side in tried)
        verdict = HELPED if _clear(*tried) else UNHELPFUL
        cause = Cause(series, verdict, before, after, len(tried[0]))
        found.append(cause)
        if verdict == HELPED:
            ready = np.isfinite(stood[origins])
            usual, link = _link(misses[ready], stood[origins][ready], reach)
            moves[series] = link * (stood[-1] - usual) * reach * level
    if not moves:
        return Outcome(values, tuple(found))
    best = min(
        (cause for cause in found if cause.series in moves),
        key=lambda cause: cause.after / cause.before,
    )
    moved = values.add(moves[best.series], axis=0).clip(lower=0)
    effect = float(moved["mid"].iloc[-1] / max(values["mid"].iloc[-1], 1e-9) - 1)
    used = replace(best, verdict=USED, effect=effect)
    found = [used if cause is best else cause for cause in found]
    return Outcome(moved, tuple(found))


def figures_for(observations: pd.DataFrame, series: Sequence[str], state: str) -> dict:
    """Return the figures of each series for a state, or for its census region."""
    return {name: for_state(observations, name, state) for name in series}
