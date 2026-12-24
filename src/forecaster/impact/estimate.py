"""Estimate an event's impact from what followed similar past events."""

from collections.abc import Iterable
from datetime import date

import numpy as np
import pandas as pd

from forecaster.events import find_similar
from forecaster.impact.baseline import NotEnoughHistory, seasonal_baseline
from forecaster.outcomes import known_as_of, region_series, week_start
from forecaster.types import Event, Impact

DEFAULT_WEEKS = 6
DEFAULT_SIMILAR = 8
MIN_SIMILAR = 3


def event_weeks(event: Event, count: int) -> pd.DatetimeIndex:
    """Return the ``count`` weeks affected by an event, starting with the week it began."""
    return pd.date_range(week_start(event.start), periods=count, freq="W-MON")


def observed_lift(event: Event, outcomes: pd.DataFrame, weeks: int = DEFAULT_WEEKS) -> float:
    """Return how far demand was from its baseline after a past event, as a fraction."""
    series = region_series(outcomes, event.region)
    affected = event_weeks(event, weeks)
    actual = series.reindex(affected)
    if actual.isna().any():
        raise NotEnoughHistory(f"outcomes do not cover the {weeks} weeks after {event.id}")
    baseline = seasonal_baseline(series[series.index < affected[0]], affected)
    return float(actual.sum() / baseline.sum() - 1)


def estimate_impact(
    target: Event,
    past_events: Iterable[Event],
    outcomes: pd.DataFrame,
    as_of: date,
    *,
    weeks: int = DEFAULT_WEEKS,
    similar: int = DEFAULT_SIMILAR,
    lag_days: int = 0,
) -> Impact:
    """Estimate the target event's impact using only what was known on ``as_of``.

    Events whose full effect had not been published by ``as_of`` are left out. Raises
    NotEnoughHistory when fewer than MIN_SIMILAR events remain.
    """
    known = known_as_of(outcomes, as_of, lag_days)
    lifts: dict[str, float] = {}
    usable = []
    for event in past_events:
        if event.category != target.category or event.id == target.id:
            continue
        try:
            lifts[event.id] = observed_lift(event, known, weeks)
        except NotEnoughHistory:
            continue
        usable.append(event)

    matches = find_similar(target, usable, similar)
    if len(matches) < MIN_SIMILAR:
        raise NotEnoughHistory(
            f"found {len(matches)} similar events before {as_of}, need {MIN_SIMILAR}"
        )
    values = np.array([lifts[m.event.id] for m in matches])
    low, high = np.quantile(values, [0.1, 0.9])
    return Impact(
        low=float(low),
        mean=float(np.average(values, weights=[m.similarity for m in matches])),
        high=float(high),
        similar_event_ids=tuple(m.event.id for m in matches),
    )
