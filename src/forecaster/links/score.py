"""Test one link on past dates, seeing only what had been published by each.

On each past date the follower is forecast by the usual method. The link then asks: how far has the
driver moved since the time that the follower's latest figure reflects? Each percent moves the
forecast by a **size** learned from earlier dates. Three misses are compared:

- **without** the link
- **with** it, where a driver not yet published is expected to stay where it is
- **knowing** the driver's later figures, which nobody could. It shows whether the two are really
  tied, and is the best that a good forecast of the driver could give.
"""

import warnings
from dataclasses import dataclass

import numpy as np
import pandas as pd

from forecaster import method, season
from forecaster.checks.score import DISRUPTED
from forecaster.links.link import Link

STEPS = {"month": 12, "quarter": 4}
"""A year ahead."""
GAIN = method.TIE
"""The share by which a link must cut the average miss, overall. It must also cut it in each of
``PARTS`` equal stretches of time."""
PARTS = 3
FEWEST_YEARS = 5
"""Years of past dates that a link must be scored on."""
LEARN_YEARS = 3
"""Years of earlier dates needed before a size is learned."""
LAW = pd.Timestamp("2025-07-01")
"""The month that the 2025 SNAP law was signed."""
HELPS, EXPLAINS, NO, SHORT = "helps", "explains", "no", "short"


@dataclass(frozen=True)
class Score:
    link: Link
    verdict: str
    without: float = np.nan
    with_it: float = np.nan
    knowing: float = np.nan
    """Average misses, as a share of the follower's usual level."""
    size: float = np.nan
    """Percent that the follower moves, for each percent that the driver does. Learned from every
    date, for use from now on."""
    dates: int = 0
    law_dates: int = 0
    law_without: float = np.nan
    law_knowing: float = np.nan
    """Average misses of forecasts made since the 2025 SNAP law."""
    since: pd.Timestamp | None = None
    until: pd.Timestamp | None = None

    @property
    def used(self) -> bool:
        return self.verdict == HELPS and self.link.makes_sense


def to_frequency(driver: pd.DataFrame, have: str, want: str) -> pd.DataFrame:
    """Average a driver over the follower's periods. A period with a missing part is left empty."""
    if have == want:
        return driver
    if want == "week" or (have, want) == ("quarter", "month"):
        raise ValueError("the driver is published less often than the follower")
    step = season.STEP[want]
    if have == "week":
        # A week belongs to the period that its last day is in.
        driver = driver.set_axis(driver.index + pd.Timedelta(days=6))
    groups = driver.resample(step)
    full = {"week": {"month": 4, "quarter": 12}, "month": {"quarter": 3}}[have][want]
    averaged = groups.mean().where(groups.count() >= full)
    if have == "week":
        # The last one is full only once no more of its weeks can come.
        end = averaged.index[-1] + pd.tseries.frequencies.to_offset(step)
        if driver.index[-1] + pd.Timedelta(days=7) < end:
            averaged = averaged.iloc[:-1]
    return averaged


def _steady(driver: pd.DataFrame, last: int, frequency: str) -> np.ndarray:
    """Return logs of the driver without its usual season, as measured up to row ``last``."""
    logs = np.log(driver.where(driver > 0)).to_numpy()
    try:
        swing = season.factors(driver.iloc[: last + 1], frequency)
    except ValueError:
        return logs
    where = season.position(driver.index, frequency)
    return logs - np.log(swing.reindex(where)).to_numpy()


def _learn(misses: np.ndarray, moves: np.ndarray, sign: int, cycle: int) -> float:
    """Return the size of the link, never in the direction that was not expected."""
    there = np.isfinite(misses) & np.isfinite(moves)
    if not there.any():
        return 0.0
    m, d = misses[there], moves[there]
    # Areas and nearby dates move together, so the many rows hold far fewer lessons. This adds
    # doubt as if there were one lesson a year, and pulls an unsure size towards none.
    size = (m * d).sum() / ((d**2).sum() * (1 + 1 / max(misses.shape[0] / cycle, 1)))
    return float(max(size * sign, 0) * sign)


def _clear(without: np.ndarray, after: np.ndarray) -> bool:
    """Say whether the miss fell clearly overall, and at all in each stretch of time."""
    gains = [1 - np.nanmean(a) / np.nanmean(b) for b, a in _stretches(without, after)]
    return 1 - np.nanmean(after) / np.nanmean(without) > GAIN and min(gains) > 0


def _stretches(without, after):
    ends = np.linspace(0, len(without), PARTS + 1).astype(int)
    for start, end in zip(ends, ends[1:], strict=False):
        yield without[start:end], after[start:end]


@dataclass(frozen=True)
class Replay:
    """The usual forecasts of a follower from past dates. The same for each of its links."""

    history: pd.DataFrame
    frequency: str
    origins: np.ndarray
    misses: np.ndarray
    """By date, step and area, of the method that would have been chosen then."""


def replay(history: pd.DataFrame, frequency: str) -> Replay:
    """Forecast a follower from every past date, choosing the method from what was known then."""
    steps = STEPS[frequency]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        origins, every = method._replay(history, frequency, steps)
        chosen = np.full(every.shape[1:], np.nan)
        ahead = np.arange(1, steps + 1)
        for row in range(method.FEWEST_TESTS, len(origins)):
            arrived = origins[:row, None] + ahead <= origins[row]
            known = np.where(arrived[None, :, :, None], every[:, :row], np.nan)
            if np.isfinite(known[0, :, 0]).any(axis=1).sum() >= method.FEWEST_TESTS:
                chosen[row] = every[method._choose(known), row]
    return Replay(history, frequency, origins, chosen)


def by_date(
    link: Link,
    follower: Replay,
    driver: pd.DataFrame,
    follower_lag: int,
    driver_lag: int,
) -> tuple[pd.DataFrame, float]:
    """Return the three average misses on each past date, and the size learned from all of them."""
    index, frequency, origins = follower.history.index, follower.frequency, follower.origins
    steps, cycle = STEPS[frequency], season.CYCLE[frequency]
    step = pd.tseries.frequencies.to_offset(season.STEP[frequency])
    areas = [area for area in follower.history.columns if area in driver.columns]
    table = pd.DataFrame(columns=["without", "with_it", "knowing"], dtype=float)
    if not areas or not len(origins):
        return table, np.nan
    misses = follower.misses[:, :, [follower.history.columns.get_loc(area) for area in areas]]
    known, later = np.full(misses.shape, np.nan), np.full(misses.shape, np.nan)
    # The driver's last row out by each date, and the row that each forecast step needs.
    latest = np.full(len(origins), -1)
    needs = np.full((len(origins), steps), len(driver))
    ends = driver.index + step + pd.Timedelta(days=driver_lag)
    off = [pd.Timestamp(day) for day in DISRUPTED]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        for row, origin in enumerate(origins):
            made = index[origin] + step + pd.Timedelta(days=follower_lag)
            latest[row] = last = int(ends.searchsorted(made, side="right")) - 1
            here = driver.index.get_indexer([index[origin]])[0]
            if here < 0:
                here = len(driver) if index[origin] > driver.index[-1] else -1
            first = here - link.delay
            if last < 0 or not 0 <= first < len(driver):
                continue
            level = _steady(driver[areas], last, frequency)
            for ahead in range(steps):
                needs[row, ahead] = at = first + ahead + 1
                begins = index[origin] - link.delay * step
                finish = index[origin] + (ahead + 1) * step
                if begins <= off[1] and finish >= off[0]:
                    continue
                # Nothing is known yet if the driver has not even reached the starting row.
                known[row, ahead] = level[min(at, last)] - level[min(first, last)]
                if at < len(level):
                    later[row, ahead] = level[at] - level[first]
        there = np.isfinite(misses) & np.isfinite(known) & np.isfinite(later)
        misses = np.where(there, misses, np.nan)
        usable = np.flatnonzero(there.any(axis=(1, 2)))
        ahead = np.arange(1, steps + 1)
        for row in usable:
            # A lesson needs both the follower's figure and the driver's to be out by then.
            arrived = (origins[:row, None] + ahead <= origins[row]) & (needs[:row] <= latest[row])
            seen = np.where(arrived[:, :, None], misses[:row], np.nan)
            lessons = np.flatnonzero(np.isfinite(seen).any(axis=(1, 2)))
            if not len(lessons) or np.ptp(origins[lessons]) < LEARN_YEARS * cycle:
                continue
            size = _learn(seen[lessons], later[lessons], link.sign, cycle)
            table.loc[index[origins[row]]] = [
                np.nanmean(np.abs(misses[row] - share))
                for share in (0, size * known[row], size * later[row])
            ]
        size = _learn(misses[usable], later[usable], link.sign, cycle)
    return table, size


def run(
    link: Link,
    follower: Replay,
    driver: pd.DataFrame,
    follower_lag: int,
    driver_lag: int,
) -> Score:
    """Score a link. ``driver`` has the follower's areas and frequency, from ``to_frequency``.

    The lags are days from the end of a period to its publication.
    """
    table, size = by_date(link, follower, driver, follower_lag, driver_lag)
    cycle = season.CYCLE[follower.frequency]
    years = {follower.history.index.get_loc(day) // cycle for day in table.index}
    if len(years) < FEWEST_YEARS:
        return Score(link, SHORT, dates=len(table))
    without = table["without"].to_numpy()
    verdict = NO
    if _clear(without, table["with_it"].to_numpy()):
        verdict = HELPS
    elif _clear(without, table["knowing"].to_numpy()):
        verdict = EXPLAINS
    average, law = table.mean(), table[table.index >= LAW]
    return Score(
        link,
        verdict,
        *(float(average[name]) for name in ("without", "with_it", "knowing")),
        size=size,
        dates=len(table),
        law_dates=len(law),
        law_without=float(law["without"].mean()),
        law_knowing=float(law["knowing"].mean()),
        since=table.index[0],
        until=table.index[-1],
    )
