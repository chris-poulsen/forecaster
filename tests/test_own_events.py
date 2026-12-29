"""Plans that a person brings. Everything here is made up."""

from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from forecaster import method, own_events
from forecaster.own_events import GUESS, MEASURED, UNHELPFUL, UNKNOWN, WEAK, Event

WEEKS = pd.date_range("2024-01-01", periods=156, freq="7D")


def campaign(week: int, kind: str = "Flyer", weeks: int = 2, guess: float | None = None) -> Event:
    start = (WEEKS[0] + pd.Timedelta(weeks=week)).date()
    return Event(kind, start, start + timedelta(days=7 * weeks - 1), guess)


def figures(events=(), size: float = 0.0, noise: float = 0.03) -> pd.Series:
    values = 100 * np.exp(np.random.default_rng(3).normal(0, noise, len(WEEKS)))
    for event in events:
        values = values * (1 + size * own_events.share(event, WEEKS, "week"))
    return pd.Series(values, WEEKS)


PAST = [campaign(week) for week in (30, 60, 90, 120)]


def test_a_week_partly_covered_counts_in_part():
    # Friday to the next Sunday, then a single day.
    long = Event("Flyer", date(2024, 1, 5), date(2024, 1, 14))
    short = Event("Fair", date(2024, 1, 10), date(2024, 1, 10))

    assert own_events.share(long, WEEKS[:3], "week") == pytest.approx([3 / 7, 1, 0])
    assert own_events.share(short, WEEKS[:3], "week").tolist() == [0, 1, 0]


def test_past_plans_set_the_size_of_a_coming_one():
    coming = campaign(158)
    found = own_events.forecast(figures(PAST, 0.4), "week", 12, [*PAST, coming])

    (effect,) = found.effects
    assert effect.basis == MEASURED
    assert effect.past == 4
    assert effect.size == pytest.approx(0.4, abs=0.05)
    assert effect.low < 0.4 < effect.high
    lift = found.values["mid"] / found.without
    assert lift.iloc[2:4].to_numpy() == pytest.approx(1 + effect.size)
    assert lift.drop(lift.index[2:4]).to_numpy() == pytest.approx(1)
    # The campaigns do not raise the level of the weeks without one.
    assert found.without.to_numpy() == pytest.approx(100, abs=5)


def test_plans_that_did_nothing_are_not_counted():
    # Up one time and down the next, so knowing the earlier ones misleads.
    history = figures()
    for event, size in zip(PAST, (0.4, -0.3, 0.4, -0.3), strict=True):
        history = history * (1 + size * own_events.share(event, WEEKS, "week"))
    found = own_events.forecast(history, "week", 12, [*PAST, campaign(158)])

    assert found.effects[0].basis == UNHELPFUL
    assert found.values["mid"].to_numpy() == pytest.approx(found.without.to_numpy())


def test_one_or_two_past_dates_are_weak_evidence():
    found = own_events.forecast(figures(PAST[:2], 0.4), "week", 12, [*PAST[:2], campaign(158)])

    (effect,) = found.effects
    assert effect.basis == WEAK
    assert effect.low == 0
    assert effect.high == pytest.approx(2 * effect.size)


def test_a_new_kind_needs_a_guess():
    unknown = own_events.forecast(figures(), "week", 12, [campaign(158)])
    guessed = own_events.forecast(figures(), "week", 12, [campaign(158, guess=0.5)])

    assert [e.basis for e in unknown.effects] == [UNKNOWN]
    assert unknown.values["mid"].to_numpy() == pytest.approx(unknown.without.to_numpy())
    assert [e.basis for e in guessed.effects] == [GUESS]
    lift = guessed.values["mid"] / guessed.without
    assert lift.iloc[2:4].to_numpy() == pytest.approx(1.5)
    wide = guessed.values["high"] - guessed.values["low"]
    assert wide.iloc[2] > wide.iloc[0]


def test_a_guess_is_used_instead_of_past_dates():
    found = own_events.forecast(
        figures(PAST, 0.4), "week", 12, [*PAST, campaign(158, "flyer ", guess=1.0)]
    )

    assert [e.basis for e in found.effects] == [MEASURED, GUESS]
    assert (found.values["mid"] / found.without).max() == pytest.approx(2.0)


def test_a_closure_does_not_go_below_zero():
    found = own_events.forecast(figures(PAST, -1.0), "week", 12, [*PAST, campaign(158)])

    assert found.effects[0].size == pytest.approx(-1)
    assert found.values["mid"].iloc[2:4].to_numpy() == pytest.approx(0)
    assert (found.values >= 0).all(axis=None)
    assert found.without.min() > 80


def test_later_figures_do_not_change_what_was_known():
    history = figures(PAST, 0.4)
    changed = history.copy()
    changed.iloc[100:] *= 5

    before, after = (
        own_events.forecast(table.iloc[:100], "week", 12, PAST) for table in (history, changed)
    )

    pd.testing.assert_frame_equal(before.values, after.values)
    # A campaign that is listed but has not happened yet is not measured.
    assert before.effects[0].past == 3


def test_a_plan_is_tested_only_on_those_before_it():
    # The first is far from the rest, which only the order of time shows.
    assert own_events._helps([0.2, 0.2, 0.2])
    assert not own_events._helps([1.0, 0.1, 0.1])
    assert own_events._helps([0.1, 0.1, 1.0])


def test_the_order_of_the_list_does_not_matter():
    history = figures(PAST, 0.4)

    first, second = (own_events.effects(history, rows, "week") for rows in (PAST, PAST[::-1]))

    assert first == second


def test_without_plans_it_is_the_ordinary_forecast():
    history = figures()
    found = own_events.forecast(history, "week", 12, [])
    usual = method.run(history.to_frame(), "week", 12)

    assert found.values["mid"].to_numpy() == pytest.approx(usual.values["mid"].to_numpy())
    assert found.values["low"].to_numpy() == pytest.approx(usual.values["low"].to_numpy())
