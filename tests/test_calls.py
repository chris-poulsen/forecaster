"""The emergency call test, on synthetic figures."""

import numpy as np
import pandas as pd
import pytest

from forecaster.backtest import calls as backtest
from forecaster.series import calls


def synthetic(days: int = 3400) -> tuple[pd.Series, pd.DataFrame]:
    index = pd.date_range("2012-01-02", periods=days, freq="D")
    rng = np.random.default_rng(0)
    high = 20 + 10 * np.sin(2 * np.pi * index.dayofyear / 365) + rng.normal(0, 4, days)
    weather = pd.DataFrame({"high": high, "low": high - 8, "rain": 0.0}, index=index)
    usual = np.where(index.day_of_week >= 5, 80.0, 100.0)
    return pd.Series(usual + 3 * np.maximum(high - 27, 0), index=index), weather


def test_weather_helps_where_calls_follow_heat():
    found = backtest.weather_test(*synthetic())
    assert found["weather"].mean() < found["plain"].mean() < found["last_week"].mean() * 1.1


def test_later_days_do_not_change_an_earlier_week():
    values, weather = synthetic()
    later_values, later_weather = values.copy(), weather.copy()
    later_values.iloc[3000:] *= 5
    later_weather.iloc[3000:] += 15
    first = backtest.weather_test(values, weather)
    again = backtest.weather_test(later_values, later_weather)
    done = first["day"] <= values.index[2999 - backtest.AHEAD]
    assert done.sum() > 10
    pd.testing.assert_frame_equal(first[done], again[done])


def test_the_latest_days_are_left_out_and_gaps_refused():
    rows = [{"day": f"2026-01-{d:02d}T00:00:00.000", "calls": "5"} for d in range(1, 11)]
    assert calls.parse_calls(rows).index[-1] == pd.Timestamp("2026-01-08")
    with pytest.raises(ValueError, match="have no calls"):
        calls.parse_calls([rows[0], rows[5], rows[8], rows[9]])


def test_only_daily_totals_are_asked_for():
    for city in calls.CITIES.values():
        url = calls.calls_url(city)
        assert "%24group=day" in url and "address" not in url


def test_flagged_weather_readings_are_dropped():
    table = pd.DataFrame(
        {
            "DATE": [20260101, 20260101, 20260101, 20260102],
            "ELEMENT": ["TMAX", "TMIN", "PRCP", "TMAX"],
            "DATA_VALUE": [150, 50, 30, 999],
            "Q_FLAG": [np.nan, np.nan, np.nan, "X"],
        }
    )
    found = calls.parse_weather(table)
    assert found.to_dict("records") == [{"rain": 3.0, "high": 15.0, "low": 5.0}]
