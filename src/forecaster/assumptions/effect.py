"""Turn an assumption's answers into figures, and add them to a forecast. Python only.

The full effect is a share of the level just before the event starts. It builds evenly, and only
the part still to come after the last known figure is added, because the rest is in the figures.
"""

from collections.abc import Iterable, Mapping
from datetime import date

import numpy as np
import pandas as pd

from forecaster.assumptions.assumption import Answer, Assumption
from forecaster.targets import TARGETS

MONTHS_IN = {"week": 7 / 30.4375, "month": 1, "quarter": 3}


def sized(answers: Mapping[str, Answer]) -> bool:
    """Whether there is a size and how long it takes. Without both nothing can be added."""
    return "timing" in answers and ({"reach", "share"} <= set(answers) or "past_case" in answers)


def progress(periods, starts: date, full: float, frequency: str) -> np.ndarray:
    """Return the share of the full effect reached by the end of each period."""
    dates = pd.DatetimeIndex(periods)
    since = (dates.year - starts.year) * 12 + dates.month - starts.month
    since = since + (dates.day - starts.day) / 30.4375 + MONTHS_IN[frequency]
    return np.clip(np.asarray(since, dtype=float) / full, 0, 1)


def level_before(assumption: Assumption, outcomes: pd.DataFrame, data_to: date) -> pd.Series:
    """Return each state's last figure before the start, among figures known by ``data_to``."""
    month = pd.to_datetime(outcomes["month"])
    known = outcomes[(month < pd.Timestamp(assumption.starts)) & (month <= pd.Timestamp(data_to))]
    if assumption.states:
        known = known[known["region"].isin(assumption.states)]
    return known.sort_values("month").groupby("region")["value"].last().astype(float)


def full_effect(answers: Mapping[str, Answer], level: float) -> dict[str, float]:
    """Return the low, middle and high full effect as a share of ``level``."""
    if not sized(answers):
        raise ValueError("this assumption has no size yet")
    if {"reach", "share"} <= set(answers):
        reach, share = answers["reach"], answers["share"]
        low, high = (a * b / 100 / level for a, b in zip(reach.limits, share.limits, strict=True))
        middle = reach.mid * share.mid / 100 / level
    else:
        case = answers["past_case"]
        low, middle, high = case.limits[0] / 100, case.mid / 100, case.limits[1] / 100
    if high > 1:
        raise ValueError("the effect is larger than the series itself")
    return {"low": low, "mid": middle, "high": high}


def change(
    assumption: Assumption,
    answers: Mapping[str, Answer],
    values: pd.DataFrame,
    outcomes: pd.DataFrame,
    data_to: date,
) -> pd.DataFrame:
    """Return the smallest, middle and largest change to each row of ``values``, with its sign."""
    level = level_before(assumption, outcomes, data_to)
    if level.empty:
        raise ValueError("there are no figures from before it starts")
    frequency = TARGETS[assumption.series].frequency
    full = answers["timing"].mid if "timing" in answers else 1
    size = full_effect(answers, level.sum())
    reached = progress(values["month"], assumption.starts, full, frequency)
    already = progress([data_to], assumption.starts, full, frequency)[0]
    still = values["region"].map(level).fillna(0).to_numpy() * np.clip(reached - already, 0, 1)
    sign = -1 if assumption.direction == "lower" else 1
    return pd.DataFrame(
        {name: sign * share * still for name, share in size.items()}, index=values.index
    )


def apply(
    chosen: Iterable[tuple[Assumption, Mapping[str, Answer]]],
    values: pd.DataFrame,
    outcomes: pd.DataFrame,
    data_to: date,
) -> pd.DataFrame:
    """Return a forecast changed by the assumptions, with a range that allows for their size.

    Their ranges are added together, as if all could be wrong the same way, because events that
    overlap are not unrelated. That is then combined with the forecast's own range as unrelated.
    """
    middle = pd.Series(0.0, index=values.index)
    down, up = middle.copy(), middle.copy()
    for assumption, answers in chosen:
        moved = change(assumption, answers, values, outcomes, data_to)
        middle += moved["mid"]
        down += moved["mid"] - moved.min(axis=1)
        up += moved.max(axis=1) - moved["mid"]
    result = values[["region", "month"]].copy()
    before = values[["low", "mid", "high"]].astype(float)
    mid = before["mid"] + middle
    result["low"] = (mid - np.hypot(before["mid"] - before["low"], down)).clip(lower=0)
    result["mid"] = mid.clip(lower=0)
    result["high"] = (mid + np.hypot(before["high"] - before["mid"], up)).clip(lower=0)
    return result
