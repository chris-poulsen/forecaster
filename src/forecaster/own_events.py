"""Plans that a person brings, such as campaigns, and what they do to a forecast.

Each plan has a kind and dates. Its size is measured from past plans of the same kind: how far the
figures stood from their level just before and after. A kind with three or more past dates counts
only if the earlier ones would have predicted the later ones better than expecting nothing. A plan
with no past can use the person's own guess, which is labelled as one.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd

from forecaster import causes, method, season
from forecaster.causes import Cause

NEAR = {"week": 4, "month": 2, "quarter": 1}
"""Undisturbed periods on each side of a plan that give the level without it."""
ENOUGH = 3
"""Past plans of a kind needed to test whether they help."""
T80 = {3: 1.886, 4: 1.638, 5: 1.533, 6: 1.476, 7: 1.440, 8: 1.415, 9: 1.397, 10: 1.383}
"""Student's t for an 80% range, by the number of past plans. 1.3 or a little more beyond."""

MEASURED, WEAK, GUESS = "measured", "weak", "guess"
UNHELPFUL, UNKNOWN = "unhelpful", "unknown"
BASES = (MEASURED, WEAK, GUESS, UNHELPFUL, UNKNOWN)


@dataclass(frozen=True)
class Event:
    kind: str
    """Plans with the same kind, whatever its capitals, are taken to work alike."""
    start: date
    end: date
    guess: float | None = None
    """The person's own estimate, as a share: 0.2 is 20% more. Used only for a coming plan."""

    @property
    def key(self) -> str:
        return " ".join(self.kind.split()).casefold()


@dataclass(frozen=True)
class Effect:
    """What was found about one kind of plan, or guessed about one plan."""

    kind: str
    basis: str
    past: int
    """Past plans that could be measured."""
    size: float = 0.0
    low: float = 0.0
    high: float = 0.0

    @property
    def counts(self) -> bool:
        return self.basis in (MEASURED, WEAK, GUESS)

    def describe(self) -> str:
        times = f"{self.past} past {'date' if self.past == 1 else 'dates'}"
        change = f"about {abs(self.size):.0%} {'more' if self.size >= 0 else 'less'}"
        low, high = (f"{size:+.0%}" if round(size, 2) else "0%" for size in (self.low, self.high))
        between = f"likely between {low} and {high}"
        return {
            MEASURED: f"{change}, {between}. Measured from {times}, where earlier ones "
            "predicted later ones.",
            WEAK: f"{change}, {between}. Weak evidence, from only {times}.",
            GUESS: f"{change}, {between}. This is your guess.",
            UNHELPFUL: f"not counted. Its {times} differed too much for earlier ones to "
            "predict later ones.",
            UNKNOWN: "not counted. Add past dates or your own guess.",
        }[self.basis]


def share(event: Event, periods: pd.DatetimeIndex, frequency: str) -> np.ndarray:
    """Return how much of the plan's full weight falls in each period, from 0 to 1.

    A campaign that covers a whole week has weight 1 there, and one that starts on Friday has 3/7.
    A plan shorter than a period has weight 1 if it falls inside one.
    """
    ends = periods + pd.tseries.frequencies.to_offset(season.STEP[frequency])
    after = pd.Timestamp(event.end) + pd.Timedelta(days=1)
    first = np.maximum(periods.to_numpy(), pd.Timestamp(event.start).to_numpy())
    last = np.minimum(ends.to_numpy(), after.to_numpy())
    days = np.maximum((last - first) / np.timedelta64(1, "D"), 0)
    lengths = (ends - periods).days.to_numpy()
    return days / np.minimum(lengths, (after - pd.Timestamp(event.start)).days)


def _weights(events: Sequence[Event], periods: pd.DatetimeIndex, frequency: str) -> np.ndarray:
    """Return a row of weights per plan."""
    return np.array([share(event, periods, frequency) for event in events]).reshape(
        len(events), len(periods)
    )


def _sizes(history: pd.Series, events: Sequence[Event], frequency: str) -> dict[str, list[float]]:
    """Measure every past plan that is over, by kind, from the figures given and nothing later.

    Sizes are in order of time.
    """
    values, near = history.to_numpy(), NEAR[frequency]
    last = history.index[-1] + pd.tseries.frequencies.to_offset(season.STEP[frequency])
    weights = _weights(events, history.index, frequency)
    clean = ~(weights > 0).any(axis=0)
    found: dict[str, list[float]] = {}
    for number, event in sorted(enumerate(events), key=lambda pair: pair[1].start):
        sizes = found.setdefault(event.key, [])
        others = np.delete(weights, number, axis=0)
        during = np.flatnonzero((weights[number] > 0) & ~(others > 0).any(axis=0))
        if not len(during) or pd.Timestamp(event.end) >= last:
            continue
        reach = 3 * near
        before = np.arange(max(during[0] - reach, 0), during[0])
        behind = np.arange(during[-1] + 1, min(during[-1] + 1 + reach, len(values)))
        sides = [before[clean[before]][-near:], behind[clean[behind]][:near]]
        sides = [values[side].mean() for side in sides if len(side)]
        # Without a figure before the plan there is nothing to compare it with.
        if not clean[before].any() or np.mean(sides) <= 0:
            continue
        level = np.mean(sides)
        extra = (values[during] - level).sum() / (level * weights[number][during].sum())
        sizes.append(max(float(extra), -1.0))
    return found


def _factor(
    events: Sequence[Event], sizes: dict[str, float], periods: pd.DatetimeIndex, frequency: str
) -> np.ndarray:
    """Return what to multiply each period by, for the kinds in ``sizes``."""
    factor = np.ones(len(periods))
    for event in events:
        if event.key in sizes:
            factor *= 1 + share(event, periods, frequency) * sizes[event.key]
    return factor


def _without(
    history: pd.Series, events: Sequence[Event], sizes: dict[str, float], frequency: str
) -> pd.Series:
    """Return the figures as they might have been without these plans."""
    factor = _factor(events, sizes, history.index, frequency)
    # A plan that stopped everything leaves nothing to scale up, so its level is carried over.
    return (history / np.where(factor > 0.05, factor, np.nan)).ffill().bfill()


def _helps(sizes: Sequence[float]) -> bool:
    """Say whether each plan's size was closer to the average of those before it than to nothing.

    ``sizes`` are in order of time. This tests the plans apart from the miss of the forecast
    itself, which is usually larger and would hide a real effect.
    """
    expected = np.cumsum(sizes)[:-1] / np.arange(1, len(sizes))
    later = np.asarray(sizes[1:])
    return bool(np.abs(later - expected).mean() < np.abs(later).mean())


def effects(history: pd.Series, events: Sequence[Event], frequency: str) -> dict[str, Effect]:
    """Return what the figures say about each kind of plan."""
    found = {}
    for key, sizes in _sizes(history, events, frequency).items():
        kind = next(event.kind for event in events if event.key == key)
        past = len(sizes)
        if not past:
            found[key] = Effect(kind, UNKNOWN, 0)
            continue
        size = float(np.mean(sizes))
        if past < ENOUGH:
            low, high = _wide(size)
            found[key] = Effect(kind, WEAK, past, size, low, high)
            continue
        basis = MEASURED if _helps(sizes) else UNHELPFUL
        # A new plan varies as past ones did, and their average is itself uncertain.
        spread = T80.get(past, 1.372) * np.std(sizes, ddof=1) * np.sqrt(1 + 1 / past)
        found[key] = Effect(kind, basis, past, size, max(size - spread, -1), size + spread)
    return found


def _wide(size: float) -> tuple[float, float]:
    """From nothing at all to twice the size."""
    return max(min(0.0, 2 * size), -1.0), max(0.0, 2 * size)


@dataclass(frozen=True)
class Outcome:
    result: method.Result
    """The method and its tests, on the figures without the plans that count."""
    values: pd.DataFrame
    """``low``, ``mid`` and ``high`` by period, with the plans."""
    without: pd.Series
    """The estimate without the coming plans."""
    effects: tuple[Effect, ...]
    """One per kind of plan, and one per guess."""
    causes: tuple[Cause, ...] = ()
    """One per public series tested."""


def forecast(
    history: pd.Series,
    frequency: str,
    steps: int,
    events: Sequence[Event],
    public: Mapping[str, pd.Series] | None = None,
) -> Outcome:
    """Forecast figures that have no gaps, counting the plans whose size is known or guessed.

    ``public`` holds public series to test. The one that helps most moves the forecast.
    """
    found = effects(history, events, frequency) if events else {}
    counted = {key: effect.size for key, effect in found.items() if effect.counts}
    cleaned = _without(history, events, counted, frequency) if counted else history
    result = method.run(cleaned.to_frame(), frequency, steps)
    base = result.values.set_index("period")[["low", "mid", "high"]]
    tested = ()
    if public:
        moved = causes.adjust(cleaned, frequency, result.method, base, public)
        base, tested = moved.values, moved.causes

    ahead = base.index
    factor, down, up = np.ones(steps), np.zeros(steps), np.zeros(steps)
    guessed = []
    for event in events:
        weight = share(event, ahead, frequency)
        if not (weight > 0).any():
            continue
        effect = found[event.key]
        if event.guess is not None:
            size = max(event.guess, -1.0)
            effect = Effect(event.kind, GUESS, effect.past, size, *_wide(size))
            if effect not in guessed:
                guessed.append(effect)
        if effect.counts:
            factor *= 1 + weight * effect.size
            down += (weight * (effect.size - effect.low)) ** 2
            up += (weight * (effect.high - effect.size)) ** 2
    mid = base["mid"] * factor
    # The usual miss and the doubt about a plan's size are separate, so they do not simply add up.
    low = mid - np.hypot((base["mid"] - base["low"]) * factor, base["mid"] * np.sqrt(down))
    high = mid + np.hypot((base["high"] - base["mid"]) * factor, base["mid"] * np.sqrt(up))
    values = pd.DataFrame({"low": low.clip(lower=0), "mid": mid, "high": high})
    said = [e for e in found.values() if not (e.basis == UNKNOWN and _all_guessed(e, guessed))]
    return Outcome(result, values, base["mid"].rename("without"), (*said, *guessed), tested)


def _all_guessed(effect: Effect, guessed: list[Effect]) -> bool:
    return any(guess.kind.casefold() == effect.kind.casefold() for guess in guessed)
