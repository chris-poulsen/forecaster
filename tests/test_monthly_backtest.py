"""All data here is synthetic."""

from datetime import date

import numpy as np
import pandas as pd
import pytest

from forecaster.backtest.monthly import Model, monthly_baseline, run_monthly_backtest, wide

FIRST = date(2003, 1, 1)
TEST_FROM = date(2012, 1, 1)


@pytest.fixture(scope="module")
def observations() -> pd.DataFrame:
    """SNAP that follows claims about ten months later, plus a yearly season."""
    random = np.random.default_rng(1)
    weeks = pd.date_range("2000-01-03", "2014-12-29", freq="W-MON")
    months = pd.date_range("2001-01-01", "2014-06-01", freq="MS")
    frames = []
    for region in ("PA", "OH", "TX"):
        steps = np.repeat(random.normal(0, 0.12, len(weeks) // 13 + 1), 13)[: len(weeks)]
        level = pd.Series(np.cumsum(steps / 13 * 2), index=weeks)
        earlier = level.reindex(months - pd.DateOffset(months=10), method="ffill").to_numpy()
        season = 0.05 * np.sin(2 * np.pi * months.month / 12)
        for series, period, value in (
            ("initial_claims", weeks, 1000 * np.exp(level.to_numpy())),
            ("snap_households", months, 50_000 * np.exp(earlier + season)),
        ):
            frames.append(
                pd.DataFrame({"series": series, "region": region, "period": period, "value": value})
            )
    return pd.concat(frames, ignore_index=True)


def run(observations):
    models = {"history": Model(), "claims": Model(("initial_claims",))}
    return run_monthly_backtest(observations, "snap_households", models, FIRST, TEST_FROM)


@pytest.fixture(scope="module")
def result(observations):
    return run(observations)


def test_a_real_driver_improves_the_forecast(result):
    errors = result.errors()

    assert errors["claims"] < errors["history"]
    assert errors["claims"] < errors["baseline"]


def test_values_published_later_do_not_change_a_forecast(observations, result):
    cutoff = pd.Timestamp("2013-01-01")
    changed = observations.copy()
    lags = changed["series"].map({"initial_claims": 7 + 10, "snap_households": 31 + 100})
    later = changed["period"] + pd.to_timedelta(lags, unit="D") > cutoff
    changed.loc[later, "value"] *= 5

    before = result.forecasts[result.forecasts["as_of"] <= cutoff]
    after = run(changed).forecasts
    after = after[after["as_of"] <= cutoff]

    columns = list(result.methods)
    assert later.any() and len(before) > 0
    pd.testing.assert_frame_equal(before[columns], after[columns])


def test_the_baseline_repeats_last_year_at_the_recent_level():
    months = pd.date_range("2024-01-01", "2025-12-01", freq="MS")
    history = pd.DataFrame({"PA": [*range(100, 112), *range(200, 224, 2)]}, index=months)

    forecast = monthly_baseline(history, pd.DatetimeIndex(["2026-03-01"]))

    assert forecast.loc["2026-03-01", "PA"] == pytest.approx(204 * 2)


def test_a_missing_month_takes_the_value_before_it():
    table = pd.DataFrame(
        {
            "series": "snap_households",
            "region": "PA",
            "period": pd.to_datetime(["2019-01-01", "2019-03-01"]),
            "value": [10.0, 30.0],
        }
    )

    assert wide(table, "snap_households")["PA"].to_list() == [10, 10, 30]


def test_errors_can_be_limited_to_a_period(result):
    late = result.forecasts[result.forecasts["as_of"] >= "2013-01-01"]

    errors = result.errors(start=date(2013, 1, 1))

    expected = (late["baseline"] / late["actual"] - 1).abs().mean()
    assert errors["baseline"] == pytest.approx(expected)
