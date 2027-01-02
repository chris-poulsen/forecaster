"""Daily forecasting, on synthetic figures: calls that are busier at weekends and in summer."""

import numpy as np
import pandas as pd

from forecaster import method


def calls(days: int, noise: float = 0.0) -> pd.DataFrame:
    index = pd.date_range("2021-01-04", periods=days, freq="D")
    week = np.where(index.day_of_week >= 5, 130.0, 100.0)
    year = 1 + 0.2 * np.sin(2 * np.pi * index.dayofyear / 365)
    jitter = np.random.default_rng(0).normal(0, noise, days)
    return pd.DataFrame({"city": week * year + jitter}, index=index)


def test_weekends_stay_busier_than_weekdays():
    result = method.run(calls(6 * 364, noise=5), "day", 14)
    values = result.values.set_index("period")["mid"]
    weekend = values.index.day_of_week >= 5
    assert len(values) == 14
    assert values[weekend].mean() > 1.2 * values[~weekend].mean()
    assert result.misses[result.method.id] <= result.misses["no-change-v1"]
    assert "last week" in result.describe() or result.method.id == "no-change-v1"


def test_a_short_daily_history_repeats_the_week():
    history = calls(20)
    result = method.run(history, "day", 7)
    assert result.method.id == "no-change-v1"
    assert result.values["mid"].tolist() == history["city"].iloc[-7:].tolist()


def test_later_days_do_not_change_a_daily_forecast():
    history = calls(5 * 364, noise=5)
    later = history.copy()
    later.iloc[-100:] *= 5
    first = method.run(history.iloc[:-100], "day", 14)
    again = method.run(later.iloc[:-100], "day", 14)
    pd.testing.assert_frame_equal(first.values, again.values)


def test_tests_do_not_all_start_on_the_same_weekday():
    history = calls(12 * 364)
    origins, _ = method._replay(history, "day", 7)
    assert len(set(history.index[origins].day_of_week)) == 7
