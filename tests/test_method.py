"""The one method for any series. All figures here are synthetic."""

import numpy as np
import pandas as pd
import pytest

from forecaster import method
from forecaster.season import CYCLE, STEP


def figures(values, frequency: str = "month", areas=("A",)) -> pd.DataFrame:
    index = pd.date_range("2005-01-03" if frequency == "week" else "2005-01-01",
                          periods=len(values), freq=STEP[frequency])  # fmt: skip
    return pd.DataFrame({area: values for area in areas}, index=index, dtype=float)


def noise(size: int, scale: float, seed: int = 1) -> np.ndarray:
    return np.random.default_rng(seed).normal(0, scale, size)


def wander(size: int, scale: float) -> np.ndarray:
    return 100 * np.exp(np.cumsum(noise(size, scale)))


def swing(size: int, cycle: int) -> np.ndarray:
    return 1 + 0.3 * np.sin(2 * np.pi * np.arange(size) / cycle)


@pytest.mark.parametrize("frequency", list(CYCLE))
def test_a_series_with_a_season_gets_a_method_that_knows_it(frequency):
    size, cycle = CYCLE[frequency] * 12, CYCLE[frequency]
    # A few days are too short for the time of year to matter, so look a quarter ahead.
    ahead = 91 if frequency == "day" else 4
    history = figures(wander(size, 0.01) * swing(size, cycle), frequency)
    result = method.run(history, frequency, ahead)

    assert result.method.id in ("same-season-v1", "last-year-v2")
    assert result.tested["miss"].mean() < result.tested["no_change"].mean()


def test_without_a_pattern_nothing_changes():
    result = method.run(figures(wander(180, 0.03)), "month", 6)

    assert result.method.id == "no-change-v1"
    assert result.values["mid"].nunique() == 1


def test_a_noisy_level_is_averaged():
    result = method.run(figures(100 + noise(180, 10)), "month", 6)

    assert result.method.id == "recent-average-v1"


def test_the_range_holds_about_eight_in_ten():
    result = method.run(figures(wander(400, 0.03)), "month", 6)

    assert 0.65 < result.tested["covered"].mean() < 0.95
    values = result.values
    assert (values["low"] < values["mid"]).all() and (values["mid"] < values["high"]).all()
    width = values["high"] - values["low"]
    assert width.is_monotonic_increasing


def test_later_figures_change_no_earlier_forecast_choice_or_range():
    history = figures(wander(200, 0.03) * swing(200, 12))
    changed = history.copy()
    changed.iloc[150:] *= 5
    cut = history.index[149 - 6]

    before = method.run(history, "month", 6).tested
    after = method.run(changed, "month", 6).tested

    # Outcomes of these forecasts were all in before the change.
    pd.testing.assert_frame_equal(before[before["period"] <= cut], after[after["period"] <= cut])
    assert (before["period"] <= cut).sum() > 50
    # Later ones chose from the same misses, so only their scores may differ.
    row = history.index[149]
    chosen = [table.set_index("period").loc[row, "method"] for table in (before, after)]
    assert chosen[0] == chosen[1]


@pytest.mark.parametrize("months", [1, 5, 14])
def test_a_short_history_gets_no_change_and_no_range(months):
    result = method.run(figures(wander(months, 0.03)), "month", 6)

    assert result.method.id == "no-change-v1"
    assert result.values[["low", "high"]].isna().all(axis=None)
    assert "too few figures" in result.describe()


def test_two_years_of_weeks_are_tested_against_the_year_before():
    level = 100 + noise(170, 4)
    result = method.run(figures(level * swing(170, 52), "week"), "week", 13)

    assert result.method.id == "last-year-v2"
    assert "same-season-v1" not in result.misses
    assert result.values["low"].notna().all()


def test_a_year_of_figures_says_that_no_season_can_be_seen():
    result = method.run(figures(100 + noise(24, 4)), "month", 3)

    assert set(result.misses) == {"no-change-v1", "recent-average-v1"}
    assert result.values["low"].notna().all()
    assert "too little history" in result.describe()


def test_zeros_and_an_empty_area_do_not_break_it():
    counts = np.random.default_rng(3).poisson(1.5, 120).astype(float)
    history = figures(counts, areas=("A", "B"))
    history["B"] = 0.0

    values = method.run(history, "month", 6).values

    assert np.isfinite(values["mid"]).all()
    assert (values["low"].dropna() >= 0).all()
    assert (values.loc[values["region"] == "B", "mid"] == 0).all()


def test_the_description_reports_no_change_beside_the_choice():
    text = method.run(figures(wander(144, 0.01) * swing(144, 12)), "month", 6).describe()

    assert "A forecast of no change was off by" in text
    assert "8 in 10" in text


def test_a_second_year_carries_on_from_the_first():
    """Steady growth must not fall back when the second year begins."""
    result = method.run(figures(100 * 1.003 ** np.arange(180)), "month", 24)

    line = result.values["mid"].to_numpy()
    assert result.method.id == "last-year-v2"
    assert np.allclose(line[1:] / line[:-1], 1.003)
    assert np.allclose(line[0], 100 * 1.003**180)
