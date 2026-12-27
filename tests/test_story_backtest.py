"""All outcomes here are synthetic. The stories are real."""

from dataclasses import replace
from datetime import date

import numpy as np
import pandas as pd
import pytest

from forecaster.backtest import stories as story_test
from forecaster.backtest.monthly import Model, run_monthly_backtest
from forecaster.stories import load_all, phase_inputs

MODELS = {
    "history": Model(),
    "with stories": Model(stories=True),
    "no change and stories": Model(stories=True, corrects="unchanged"),
}
FIRST, TEST_FROM = date(2012, 1, 1), date(2019, 1, 1)


@pytest.fixture(scope="module")
def observations() -> pd.DataFrame:
    """SNAP that grows by 2% a month while COVID-19 is active, with some noise."""
    months = pd.date_range("2009-01-01", "2024-06-01", freq="MS")
    covid = [story for story in load_all() if story.id == "covid-19"]
    active = phase_inputs(covid, months)["covid-19: active"].to_numpy()
    random = np.random.default_rng(3)
    frames = []
    for region in ("PA", "OH", "TX"):
        growth = 0.02 * active + random.normal(0, 0.002, len(months))
        value = 50_000 * np.exp(np.cumsum(growth))
        frames.append(
            pd.DataFrame(
                {"series": "snap_households", "region": region, "period": months, "value": value}
            )
        )
    return pd.concat(frames, ignore_index=True)


def run(observations, stories):
    return run_monthly_backtest(
        observations, "snap_households", MODELS, FIRST, TEST_FROM, stories
    ).forecasts


def test_a_story_that_matters_improves_the_forecast(observations):
    result = run_monthly_backtest(
        observations, "snap_households", MODELS, FIRST, TEST_FROM, load_all()
    )
    errors = result.errors(date(2021, 1, 1), date(2022, 6, 1))

    assert errors["no change and stories"] < errors["unchanged"]


def test_stories_change_nothing_before_one_has_been_learned_from(observations):
    covid = [story for story in load_all() if story.id == "covid-19"]
    forecasts = run(observations, covid)
    # COVID-19 began in 2020, so the first fit that can include it is in January 2021.
    early = forecasts[forecasts["as_of"] < "2021-01-01"]

    np.testing.assert_allclose(early["with stories"], early["history"])
    np.testing.assert_allclose(early["no change and stories"], early["unchanged"])


def test_later_events_and_outcomes_do_not_change_a_forecast(observations):
    cutoff = pd.Timestamp("2021-10-01")
    changed = observations.copy()
    later = changed["period"] + pd.Timedelta(days=31 + 100) > cutoff
    changed.loc[later, "value"] *= 5
    stories = [
        replace(
            story,
            events=tuple(
                replace(event, signal="worse", binding=True)
                if event.known > cutoff.date()
                else event
                for event in story.events
            ),
        )
        for story in load_all()
    ]

    before, after = run(observations, load_all()), run(changed, stories)
    before, after = (rows[rows["as_of"] <= cutoff] for rows in (before, after))

    assert len(before) > 0
    pd.testing.assert_frame_equal(before[list(MODELS)], after[list(MODELS)])


def test_stories_need_to_be_given(observations):
    with pytest.raises(ValueError, match="none were given"):
        run(observations, [])


def test_wrong_dates_keep_every_story_whole():
    days = pd.date_range("2015-01-01", "2026-09-01", freq="MS")
    phases = phase_inputs(load_all(), days)

    moved = story_test.shifted(phases, 12)

    pd.testing.assert_series_equal(moved.sum(), phases.sum())
    assert (
        moved["covid-19: active"].loc["2021-02-01"],
        phases["covid-19: active"].loc["2020-02-01"],
    ) == (1, 1)
    assert not moved.loc[:"2018-12-01"].any(axis=None)
