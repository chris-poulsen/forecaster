"""Public series tested against another one. Everything here is made up."""

import numpy as np
import pandas as pd
import pytest

from forecaster import causes, method
from forecaster.causes import NO_DATA, TOO_SHORT, UNHELPFUL, USED

WEEKS = pd.date_range("2021-01-04", periods=300, freq="7D")


def wander(seed: int, index: pd.DatetimeIndex, size: float = 0.05) -> np.ndarray:
    """Return a smooth made-up path in logs, with turns that last some months."""
    steps = np.random.default_rng(seed).normal(0, size, len(index))
    return pd.Series(steps).ewm(span=10).mean().cumsum().to_numpy()


def claims(seed: int = 3) -> pd.Series:
    index = pd.date_range("2018-01-01", WEEKS[-1], freq="7D")
    return pd.Series(1000 * np.exp(wander(seed, index)), index)


def meals(driver: pd.Series, weeks_later: int = 13) -> pd.Series:
    """Return figures that follow the driver a quarter later."""
    followed = np.log(driver / 1000).shift(weeks_later).reindex(WEEKS)
    noise = np.random.default_rng(9).normal(0, 0.02, len(WEEKS))
    return pd.Series(400 * np.exp(followed + noise), WEEKS)


def adjusted(history: pd.Series, public: dict, steps: int = 26) -> tuple:
    result = method.run(history.to_frame(), "week", steps)
    values = result.values.set_index("period")[["low", "mid", "high"]]
    return values, causes.adjust(history, "week", result.method, values, public)


def test_a_series_that_leads_is_used_and_an_unrelated_one_is_not():
    driver = claims()
    months = pd.date_range("2018-01-01", "2026-09-01", freq="MS")
    other = pd.Series(np.exp(wander(4, months)), months)
    values, found = adjusted(meals(driver), {"initial_claims": driver, "snap_households": other})

    verdicts = {cause.series: cause.verdict for cause in found.causes}
    assert verdicts == {"initial_claims": USED, "snap_households": UNHELPFUL}
    used = found.causes[0]
    assert used.after < used.before * 0.95
    change = found.values["mid"].iloc[-1] / values["mid"].iloc[-1] - 1
    assert used.effect == pytest.approx(change) and change != 0


def test_a_forecast_is_unchanged_when_nothing_helps():
    values, found = adjusted(meals(claims(3)), {"initial_claims": claims(4)})

    assert found.causes[0].verdict == UNHELPFUL
    pd.testing.assert_frame_equal(found.values, values)


def test_a_short_history_or_missing_figures_are_not_tested():
    driver = claims()
    _, short = adjusted(meals(driver)[-60:], {"initial_claims": driver})
    _, none = adjusted(meals(driver), {"initial_claims": driver[:"2022-01-01"]})
    _, empty = adjusted(meals(driver), {"initial_claims": pd.Series(dtype=float)})

    assert short.causes[0].verdict == TOO_SHORT
    assert none.causes[0].verdict == NO_DATA
    assert empty.causes[0].verdict == NO_DATA


def test_only_published_figures_are_used():
    driver = claims()
    dates = WEEKS[100:101]
    known = causes.standing(driver, "initial_claims", dates)
    # The latest week published by then ended 10 days or more before it.
    changed = driver.copy()
    changed[dates[0] - pd.Timedelta(days=16) :] *= 9
    assert causes.standing(changed, "initial_claims", dates) == pytest.approx(known)

    changed[dates[0] - pd.Timedelta(days=17) :] *= 9
    changed[dates[0] - pd.Timedelta(days=21) :] *= 9
    assert causes.standing(changed, "initial_claims", dates) != pytest.approx(known)


def test_each_test_learns_only_from_outcomes_that_had_arrived():
    driver = claims()
    history = meals(driver)
    stood = causes.standing(driver, "initial_claims", WEEKS + pd.Timedelta(weeks=1))
    chosen = method.METHODS[0]
    tried = []
    for table in (history, history.where(history.index < WEEKS[200], history * 3)):
        origins, misses = method.replay(table.to_frame(), "week", 4, chosen)
        _, with_it = causes._try(misses, origins, stood[origins], "week")
        tried.append(with_it)

    # Forecasts whose outcomes all came before the change are the same.
    before = 35
    assert tried[0][:before] == pytest.approx(tried[1][:before])
    assert not np.allclose(tried[0][-20:], tried[1][-20:], equal_nan=True)


def test_every_series_offered_can_be_described():
    assert "initial_claims" in causes.offered()
    assert "population" not in causes.offered()
    assert "initial_claims" not in causes.offered({"initial_claims"})
    for verdict in causes.VERDICTS:
        assert causes.Cause("initial_claims", verdict).describe()
