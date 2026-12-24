"""Replay past events in order, forecasting each one with only what was known then."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

import pandas as pd

from forecaster.impact import NotEnoughHistory, estimate_impact, seasonal_baseline
from forecaster.impact.estimate import DEFAULT_WEEKS, event_weeks
from forecaster.outcomes import known_as_of, region_series, validate, week_start
from forecaster.types import Event


@dataclass(frozen=True)
class BacktestResult:
    """One row per forecast event, plus the events that could not be forecast."""

    forecasts: pd.DataFrame
    skipped: tuple[str, ...]

    @property
    def baseline_error(self) -> float:
        """Mean absolute percentage error of the seasonal baseline."""
        return float(self.forecasts["baseline_error"].mean())

    @property
    def model_error(self) -> float:
        """Mean absolute percentage error of the baseline adjusted for the event."""
        return float(self.forecasts["model_error"].mean())

    @property
    def coverage(self) -> float:
        """Share of events whose actual total fell inside the forecast range."""
        return float(self.forecasts["in_range"].mean())


def run_backtest(
    events: Sequence[Event],
    outcomes: pd.DataFrame,
    test_from: date,
    *,
    weeks: int = DEFAULT_WEEKS,
    lag_days: int = 0,
) -> BacktestResult:
    """Forecast every event starting on or after ``test_from``.

    Each forecast is made at the start of the week the event begins, and assumes that the
    event does happen. This tests impact on its own, separately from market probabilities.
    """
    outcomes = validate(outcomes)
    rows, skipped = [], []
    for event in sorted(events, key=lambda e: (e.start, e.id)):
        if event.start < test_from:
            continue
        as_of = week_start(event.start).date()
        affected = event_weeks(event, weeks)
        actual = region_series(outcomes, event.region).reindex(affected)
        history = region_series(known_as_of(outcomes, as_of, lag_days), event.region)
        try:
            if actual.isna().any():
                raise NotEnoughHistory(f"outcomes end before the effect of {event.id} does")
            baseline = seasonal_baseline(history, affected)
            impact = estimate_impact(event, events, outcomes, as_of, weeks=weeks, lag_days=lag_days)
        except NotEnoughHistory:
            skipped.append(event.id)
            continue
        total_lift = actual.sum() / baseline.sum() - 1
        rows.append(
            {
                "event_id": event.id,
                "category": event.category,
                "as_of": as_of,
                "actual_lift": total_lift,
                "forecast_lift": impact.mean,
                "baseline_error": ((actual - baseline).abs() / actual).mean(),
                "model_error": ((actual - baseline * (1 + impact.mean)).abs() / actual).mean(),
                "in_range": impact.low <= total_lift <= impact.high,
            }
        )
    if not rows:
        raise NotEnoughHistory("no event could be forecast")
    return BacktestResult(pd.DataFrame(rows), tuple(skipped))
