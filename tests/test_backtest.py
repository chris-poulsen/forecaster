from datetime import date

import pandas as pd
import pytest

from forecaster.backtest import brier_score, run_backtest
from forecaster.outcomes.synthetic import make_dataset


def test_similar_events_beat_the_baseline_when_effects_are_real():
    outcomes, events = make_dataset()

    result = run_backtest(events, outcomes, test_from=date(2020, 1, 1))

    assert len(result.forecasts) > 15
    assert result.model_error < result.baseline_error


def test_forecasts_do_not_change_when_the_future_does():
    outcomes, events = make_dataset()
    cutoff = pd.Timestamp("2022-01-03")
    changed = outcomes.copy()
    changed.loc[changed["week"] >= cutoff, "value"] *= 5

    before = run_backtest(events, outcomes, test_from=date(2020, 1, 1)).forecasts
    after = run_backtest(events, changed, test_from=date(2020, 1, 1)).forecasts
    early = before["as_of"] <= cutoff.date()

    assert early.any()
    pd.testing.assert_series_equal(
        before.loc[early, "forecast_lift"], after.loc[early, "forecast_lift"]
    )


def test_events_without_a_full_outcome_window_are_skipped():
    outcomes, events = make_dataset()
    last = max(events, key=lambda e: e.start)
    cut = outcomes[outcomes["week"] <= pd.Timestamp(last.start)]

    result = run_backtest(events, cut, test_from=date(2020, 1, 1))

    assert last.id in result.skipped


def test_brier_score():
    assert brier_score([1.0, 0.0], [True, False]) == 0
    assert brier_score([0.5, 0.5], [True, False]) == 0.25
    with pytest.raises(ValueError):
        brier_score([], [])
