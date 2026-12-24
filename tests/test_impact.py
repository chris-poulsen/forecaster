from datetime import UTC, date, datetime

import pandas as pd
import pytest

from forecaster.impact import (
    NotEnoughHistory,
    Scenario,
    estimate_impact,
    observed_lift,
    seasonal_baseline,
)
from forecaster.outcomes.synthetic import make_dataset, true_lift, upcoming_storm
from forecaster.types import Impact, MarketQuote

TODAY = date(2024, 12, 23)


def weekly(values: list[float]) -> pd.Series:
    return pd.Series(values, index=pd.date_range("2020-01-06", periods=len(values), freq="W-MON"))


def test_baseline_repeats_last_year_at_the_recent_level():
    history = weekly([100.0] * 52 + [120.0] * 8)
    ahead = pd.date_range(history.index[-1] + pd.Timedelta(weeks=1), periods=4, freq="W-MON")

    assert seasonal_baseline(history, ahead).tolist() == pytest.approx([120.0] * 4)


def test_baseline_needs_more_than_a_year():
    history = weekly([100.0] * 59)
    ahead = pd.date_range(history.index[-1] + pd.Timedelta(weeks=1), periods=1, freq="W-MON")

    with pytest.raises(NotEnoughHistory):
        seasonal_baseline(history, ahead)


def test_observed_lift_recovers_the_effect_built_into_the_data():
    outcomes, events = make_dataset()
    errors = [observed_lift(e, outcomes) - true_lift(e) for e in events]

    assert abs(sum(errors) / len(errors)) < 0.02


def test_estimate_recovers_the_true_effect_of_an_upcoming_storm():
    outcomes, events = make_dataset()
    storm = upcoming_storm(TODAY)

    impact = estimate_impact(storm, events, outcomes, TODAY)

    assert impact.mean == pytest.approx(true_lift(storm), abs=0.05)
    assert impact.low < impact.high


def test_estimate_ignores_everything_after_the_forecast_date():
    outcomes, events = make_dataset()
    as_of = date(2020, 6, 1)
    changed = outcomes.copy()
    changed.loc[changed["week"] >= pd.Timestamp(as_of), "value"] *= 5

    storm = upcoming_storm(as_of)

    assert estimate_impact(storm, events, outcomes, as_of) == estimate_impact(
        storm, events, changed, as_of
    )


def test_estimate_refuses_to_guess_without_similar_events():
    outcomes, events = make_dataset()

    with pytest.raises(NotEnoughHistory):
        estimate_impact(upcoming_storm(TODAY), events[:2], outcomes, TODAY)


def test_scenario_weighs_impact_by_probability():
    quote = MarketQuote("test", "m1", "Will it?", 0.25, datetime(2024, 1, 1, tzinfo=UTC))
    scenario = Scenario(quote, Impact(0.04, 0.08, 0.12, ("a", "b", "c")), weeks=6)

    assert scenario.expected_lift == pytest.approx(0.02)
    assert "25%" in scenario.describe()
    assert "+4% to +12%" in scenario.describe()
