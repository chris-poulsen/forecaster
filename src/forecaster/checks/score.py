"""Run the eight checks on one link and return its scorecard.

A case's **move** is how far the series stood, on average over the periods where the effect should
show, from its level just before the event. Two things are taken out of it: the usual move at that
time of year in earlier years, and the move in states that the event did not hit.
"""

import zlib
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date

import numpy as np
import pandas as pd

from forecaster import season
from forecaster.checks.cases import Case
from forecaster.checks.link import Link

BEFORE = {"week": 4, "month": 3, "quarter": 1}
"""Periods just before the event that give the level without it."""
FEWEST = 3
CONSISTENT = 0.75
CLEAR = 0.25
"""A case moved if it went the expected way by this share of the spread on ordinary dates."""
CHANCE = 0.10
EARLY = 0.5
"""The most that a move may already have shown before the event, as a share of the move after."""
KNOWN = 0.75
"""The share of cases that must be known before the figures show them."""
SETS = 2000
NEARBY = {"week": 8, "month": 2, "quarter": 1}
"""How far from an event's time of year an ordinary date may be."""
YEARS, FEWEST_YEARS, LOOK_BACK = 5, 3, 10
"""The usual move is the middle of the last five undisturbed years of ten, and needs three."""
DISRUPTED = (date(2020, 3, 1), date(2021, 9, 30))
"""Left out of everything here. COVID-19 closures began in March 2020, and the last federal
pandemic unemployment programs ended in September 2021."""

AI, PYTHON, BOTH = "AI", "Python", "Python, then AI"
CHECKS = {
    "sense": ("Makes sense", AI),
    "repeats": ("Repeats", PYTHON),
    "consistent": ("Consistent", PYTHON),
    "chance": ("Beats chance", PYTHON),
    "order": ("Right order", PYTHON),
    "else": ("Not something else", BOTH),
    "predicts": ("Predicts", PYTHON),
    "time": ("In time", PYTHON),
}
PASSED, UNEXPLAINED, FAILED = "passed", "unexplained match", "not used"


@dataclass(frozen=True)
class Check:
    id: str
    passed: bool | None
    """None when there were too few cases to run it."""
    detail: str

    @property
    def name(self) -> str:
        return CHECKS[self.id][0]

    @property
    def decided_by(self) -> str:
        return CHECKS[self.id][1]


@dataclass(frozen=True)
class Scorecard:
    link: Link
    checks: tuple[Check, ...]
    moves: pd.DataFrame
    """A row per case measured: ``start``, ``known``, ``areas``, ``move`` and ``clean``."""
    left_out: dict[str, int] = field(default_factory=dict)
    """Cases that could not be measured, counted by the reason."""
    data_to: date | None = None

    @property
    def verdict(self) -> str:
        numbers = all(check.passed for check in self.checks if check.id != "sense")
        if not numbers:
            return FAILED
        return PASSED if self.link.makes_sense else UNEXPLAINED

    @property
    def size(self) -> float | None:
        """The average move, as a share."""
        return float(np.expm1(self.moves["move"].mean())) if len(self.moves) else None


class _Moves:
    """The move at every date, for any set of areas."""

    def __init__(self, history: pd.DataFrame, frequency: str, delay: tuple[int, int]) -> None:
        self.index, self.cycle = history.index, season.CYCLE[frequency]
        self.before = BEFORE[frequency]
        logs = np.log(history.where(history > 0))
        off = (self.index >= pd.Timestamp(DISRUPTED[0])) & (
            self.index <= pd.Timestamp(DISRUPTED[1])
        )
        logs[off] = np.nan
        self.level = _mean(logs, self.before).shift(1)
        length = delay[1] - delay[0] + 1
        after = _mean(logs, length).shift(-delay[1])
        self.after = self._usual_removed(after - self.level)
        # The same measure one step earlier: did it move before the event?
        earlier = self.level.shift(self.before)
        self.early = self._usual_removed(self.level - earlier)

    def _usual_removed(self, moves: pd.DataFrame) -> np.ndarray:
        past = np.stack(
            [moves.shift(self.cycle * year).to_numpy() for year in range(1, LOOK_BACK + 1)]
        )
        # Keep only the most recent years that have a figure.
        past[np.cumsum(~np.isnan(past), axis=0) > YEARS] = np.nan
        few = (~np.isnan(past)).sum(axis=0) < FEWEST_YEARS
        with np.errstate(all="ignore"):
            usual = _quiet(np.nanmedian, past, axis=0)
        usual[few] = np.nan
        return moves.to_numpy() - usual

    def of(self, moves: np.ndarray, areas: np.ndarray, others: np.ndarray | None) -> np.ndarray:
        """Return the average over ``areas`` at every date, less the middle of ``others``."""
        found = _quiet(np.nanmean, moves[:, areas], axis=1)
        if others is None:
            return found
        return found - _quiet(np.nanmedian, np.where(others, moves, np.nan), axis=1)


def _quiet(function, *args, **kwargs):
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        return function(*args, **kwargs)


def _mean(logs: pd.DataFrame, length: int) -> pd.DataFrame:
    return logs.rolling(length, min_periods=length).mean()


def _rows(index: pd.DatetimeIndex, day: date) -> int:
    """Return the row of the period that holds ``day``, or -1 if it is outside the figures."""
    row = int(index.searchsorted(pd.Timestamp(day), side="right")) - 1
    if row < 0 or pd.Timestamp(day) >= index[-1] + (index[-1] - index[-2]):
        return -1
    return row


def _sure(sizes: np.ndarray) -> bool:
    """Whether each case was closer to the average of those before it than to nothing."""
    expected = np.cumsum(sizes)[:-1] / np.arange(1, len(sizes))
    return bool(np.abs(sizes[1:] - expected).mean() < np.abs(sizes[1:]).mean())


def run(
    link: Link,
    history: pd.DataFrame,
    frequency: str,
    cases: Sequence[Case],
    lag_days: int = 0,
    as_of: date | None = None,
) -> Scorecard:
    """Score a link on ``history``, which has a row per period and a column per area.

    ``cases`` holds every event known, of any kind. Those of other kinds are used only to spot
    overlaps. A single column stands for the whole country. With ``as_of``, only the figures
    published and the events known by that date are used.
    """
    step = pd.tseries.frequencies.to_offset(season.STEP[frequency])
    if as_of is not None:
        cutoff = pd.Timestamp(as_of) - pd.Timedelta(days=lag_days)
        history = history[history.index + step <= cutoff]
        cases = [case for case in cases if case.known <= as_of and case.start <= as_of]
    sense = Check("sense", link.makes_sense, link.reason if link.makes_sense else link.against)
    if len(history) < 2:
        return _short(link, sense, [], {}, None)
    moves = _Moves(history, frequency, link.delay)
    index, columns = history.index, list(history.columns)
    span = link.delay[1] + moves.before
    national = len(columns) == 1

    hit = np.zeros(history.shape, dtype=bool)
    """Whether an event of this kind touches each area's figures around each date."""
    placed, left_out = [], {}

    def skip(why: str) -> None:
        left_out[why] = left_out.get(why, 0) + 1

    kept: dict[int, int] = {}
    for case in (case for case in cases if case.kind == link.events):
        row = _rows(index, case.start)
        states = link.states or case.states
        areas = (
            [0]
            if national
            else [columns.index(state) for state in (states or columns) if state in columns]
        )
        if row < 0 or not areas:
            skip("no figures for that time or place")
            continue
        hit[max(row - span, 0) : row + span + 1, areas] = True
        # A second storm soon after the first cannot be told apart from it.
        fresh = [area for area in areas if row - kept.get(area, -span - 1) > span]
        if not fresh:
            skip("too soon after another of the same kind")
            continue
        kept.update(dict.fromkeys(fresh, row))
        placed.append((case, row, np.array(fresh)))

    everywhere = all(len(areas) == len(columns) for _, _, areas in placed)
    unhit = None if national or everywhere else ~hit
    rng = np.random.default_rng(zlib.crc32(link.id.encode()))
    ordinary = ~np.isin(np.arange(len(index)), np.flatnonzero(hit.any(axis=1)))
    where = np.asarray(season.position(index, frequency))
    rows, draws, early = [], [], []
    for case, row, areas in placed:
        line = moves.of(moves.after, areas, unhit)
        if np.isnan(line[row]):
            disrupted = not (
                index[min(row + link.delay[1], len(index) - 1)] < pd.Timestamp(DISRUPTED[0])
                or index[max(row - moves.before, 0)] > pd.Timestamp(DISRUPTED[1])
            )
            skip("during the COVID-19 disruption" if disrupted else "too few figures around it")
            continue
        apart = np.abs(where - where[row])
        near = np.minimum(apart, moves.cycle - apart) <= NEARBY[frequency]
        # With many cases of a kind few dates are free everywhere, so ask only about these areas.
        free = ordinary if unhit is None else ~hit[:, areas].any(axis=1)
        pool = line[near & free & ~np.isnan(line)]
        if len(pool) < 10:
            skip("too few ordinary dates to compare with")
            continue
        draws.append(rng.choice(pool, SETS))
        early.append(moves.of(moves.early, areas, unhit)[row])
        known = pd.Timestamp(case.known)
        shown = index[row] + step * (link.delay[0] + 1) + pd.Timedelta(days=lag_days)
        rows.append(
            {
                "case": case.id,
                "start": case.start,
                "known": case.known,
                "areas": len(areas),
                "move": float(line[row]),
                "spread": float(pool.std()),
                "in_time": bool(known < shown),
                "clean": not _overlaps(link, case, cases, areas, columns, index, row, span),
            }
        )
    data_to = index[-1].date()
    if len(rows) < FEWEST:
        return _short(link, sense, rows, left_out, data_to)
    table = pd.DataFrame(rows)
    toward = table["move"].to_numpy() * link.sign
    average = toward.mean()
    moved = (toward > CLEAR * table["spread"].to_numpy()).mean()
    lucky = float((np.mean(draws, axis=0) * link.sign >= average).mean())
    before = np.nanmean(early) * link.sign if not np.all(np.isnan(early)) else 0.0
    clean = toward[table["clean"].to_numpy()]
    separate = len(clean) >= FEWEST and clean.mean() >= average / 2
    in_time = table["in_time"].mean()
    percent = f"{np.expm1(table['move'].mean()):+.1%}"
    checks = (
        sense,
        Check("repeats", True, f"{len(table)} separate cases could be measured."),
        Check(
            "consistent",
            bool(moved >= CONSISTENT),
            f"{round(moved * len(table))} of {len(table)} cases clearly moved {link.direction}.",
        ),
        Check(
            "chance",
            bool(average > 0 and lucky < CHANCE),
            f"The average move was {percent}. Ordinary dates did as much "
            f"{_often(lucky)} of the time.",
        ),
        Check(
            "order",
            bool(average > 0 and before < EARLY * average),
            f"The average move just before the events was "
            f"{np.expm1(before * link.sign):+.1%}, and after them {percent}.",
        ),
        Check(
            "else",
            bool(average > 0 and separate),
            f"{len(clean)} of {len(table)} cases had no other known event close by"
            + (f", and moved {np.expm1(clean.mean() * link.sign):+.1%}." if len(clean) else "."),
        ),
        Check(
            "predicts",
            bool(average > 0 and _sure(toward)),
            "Earlier cases "
            + ("came closer than" if _sure(toward) else "did no better than")
            + " expecting no effect.",
        ),
        Check(
            "time",
            bool(in_time >= KNOWN),
            f"{table['in_time'].sum()} of {len(table)} were known before the figures showed them.",
        ),
    )
    return Scorecard(link, checks, table, left_out, data_to)


def _often(share: float) -> str:
    return "less than 1%" if share < 0.01 else f"{share:.0%}"


def _short(link, sense, rows, left_out, data_to) -> Scorecard:
    counted = f"Only {len(rows)} could be measured, and {FEWEST} are needed."
    rest = [Check(name, None, "Not run.") for name in CHECKS if name not in ("sense", "repeats")]
    columns = ["case", "start", "known", "areas", "move", "spread", "in_time", "clean"]
    return Scorecard(
        link,
        (sense, Check("repeats", False, counted), *rest),
        pd.DataFrame(rows, columns=columns),
        left_out,
        data_to,
    )


def _overlaps(link, case, cases, areas, columns, index, row, span) -> bool:
    """Whether an event of another kind falls close enough to move the same figures."""
    start = index[max(row - (span - link.delay[1]), 0)]
    end = index[min(row + link.delay[1] + 1, len(index) - 1)]
    here = {columns[area] for area in areas}
    return any(
        other.kind != link.events
        and start <= pd.Timestamp(other.start) < end
        and (not other.states or len(columns) == 1 or here & set(other.states))
        for other in cases
    )
