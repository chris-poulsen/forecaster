"""A person's own copy of a shared forecast. All figures here are synthetic."""

import json
from dataclasses import replace
from datetime import UTC, date, datetime

import numpy as np
import pandas as pd
import pytest
from test_scenarios import households
from test_targets import folder, show, visit  # noqa: F401

from forecaster import assumptions, forecasts, own_copy
from forecaster.forecasts import base
from forecaster.own_copy import Copy, OwnChange, Problem

READ = datetime(2026, 12, 28, 12, tzinfo=UTC)
SNAP_FALL = next(one for one in assumptions.load_all() if one.id == "snap-fall-continues")


@pytest.fixture
def shared(tmp_path):
    store, outcomes = forecasts.FileStore(tmp_path), households()
    base.update(store, outcomes, READ, "test")
    forecast = store.forecasts()[-1]
    _, plain, _ = base.saved_values(store, forecast)
    known = own_copy.sizes([SNAP_FALL], [], outcomes, forecast.data_to)
    return outcomes, forecast, plain, known


def start(shared, approved=()) -> Copy:
    _, forecast, _, known = shared
    return own_copy.start("snap_households", forecast.id, known, dict(approved))


def run(copy, shared, outcomes=None) -> pd.DataFrame:
    was, forecast, plain, known = shared
    return own_copy.forecast(
        copy, known, plain, was if outcomes is None else outcomes, forecast.data_to
    )


def switched_on(copy: Copy, **changes) -> Copy:
    return replace(copy, choices=(replace(copy.choices[0], included=True, **changes),))


def test_an_untouched_copy_matches_the_shared_forecast(shared):
    pd.testing.assert_frame_equal(run(start(shared), shared), shared[2])


def test_a_copy_with_the_approved_sizes_matches_the_shared_forecast(shared):
    outcomes, forecast, plain, known = shared
    _, answers, effect = known[SNAP_FALL.id]
    copy = start(
        shared, {SNAP_FALL.id: {"percent": effect["mid"] * 100, "months": answers["timing"].mid}}
    )
    expected = assumptions.apply([(SNAP_FALL, answers)], plain, outcomes, forecast.data_to)

    assert copy.choices[0].included
    np.testing.assert_allclose(run(copy, shared)["mid"], expected["mid"])


def test_a_larger_size_moves_the_forecast_further_and_keeps_its_range_in_order(shared):
    copy = switched_on(start(shared))
    small = run(switched_on(copy, percent=5.0), shared)
    large = run(switched_on(copy, percent=20.0), shared)

    assert large["mid"].iloc[-1] < small["mid"].iloc[-1] < shared[2]["mid"].iloc[-1]
    assert (large["low"] <= large["mid"]).all() and (large["mid"] <= large["high"]).all()


def test_an_own_change_builds_up_from_its_start(shared):
    _, _, plain, _ = shared
    change = OwnChange("Made-up closure", "higher", 10.0, date(2027, 1, 1), 2)
    share = run(replace(start(shared), own=(change,)), shared)["mid"] / plain["mid"]

    assert share[plain["month"] < "2027-01-01"].eq(1).all()
    assert share[plain["month"] > "2027-06-01"].to_numpy() == pytest.approx(1.1)


def test_a_copy_never_changes_the_shared_forecast(shared):
    before = shared[2].copy()
    run(switched_on(start(shared), percent=50.0), shared)
    pd.testing.assert_frame_equal(shared[2], before)


def test_later_figures_do_not_change_a_copy(shared):
    outcomes, forecast, _, _ = shared
    later = outcomes.copy()
    later.loc[later["month"] > pd.Timestamp(forecast.data_to), "value"] *= 9
    extra = later[later["month"] == later["month"].max()].assign(
        month=later["month"].max() + pd.DateOffset(months=1), value=9e9
    )
    copy = switched_on(start(shared), percent=12.0)

    pd.testing.assert_frame_equal(run(copy, shared), run(copy, shared, pd.concat([later, extra])))


def test_a_file_brings_back_the_same_copy_and_holds_no_figures(shared):
    change = OwnChange("Made-up closure", "lower", 3.5, date(2027, 2, 1), 6)
    copy = replace(switched_on(start(shared), percent=11.0), own=(change,))
    saved = own_copy.to_file(copy)

    assert own_copy.from_file(saved.encode()) == copy
    assert set(json.loads(saved)) == {"format", "version", "series", "made_from", "choices", "own"}


@pytest.mark.parametrize(
    "broken",
    [
        b"not json",
        b"[]",
        b"\xff\xfe",
        b"{}",
        b"x" * 200_000,
        b"[" * 50_000,
    ],
)
def test_other_files_are_refused_in_plain_words(broken):
    with pytest.raises(Problem, match="not a copy saved"):
        own_copy.from_file(broken)


@pytest.mark.parametrize("percent", [-1, 101, float("nan"), float("inf"), "many"])
def test_a_file_with_an_impossible_size_is_refused(shared, percent):
    raw = json.loads(own_copy.to_file(start(shared)))
    raw["choices"][0]["percent"] = percent
    with pytest.raises(Problem):
        own_copy.from_file(json.dumps(raw).encode())


def test_opening_an_old_copy_says_what_changed_and_switches_nothing_on(shared):
    fresh = start(shared, {SNAP_FALL.id: {"percent": 9.0, "months": 20.0}})
    titles = {SNAP_FALL.id: "The fall"}

    empty, notes = own_copy.refresh(replace(fresh, made_from="F-0000", choices=()), fresh, titles)
    assert not empty.choices[0].included and len(notes) == 2

    old = switched_on(fresh, percent=4.0, version="older")
    kept, notes = own_copy.refresh(old, fresh, titles)
    assert kept.choices[0].percent == 4.0 and kept.choices[0].version == fresh.choices[0].version
    assert "has changed since" in notes[0]


def test_the_page_changes_only_the_copy(folder):  # noqa: F811
    saved = {path: path.read_bytes() for path in folder.rglob("*") if path.is_file()}
    app = visit("one", series="snap_households")
    show(app, "Your copy")
    assert app.query_params["step"] == "your-copy"
    before = app.session_state["copy_of_snap_households"]
    assert not any(choice.included for choice in before.choices)

    app.toggle[0].set_value(True).run()
    app.number_input[0].set_value(15.0).run()
    app.number_input[0].set_value(16.0).run()
    app.text_input[0].set_value("[Made](http://x) up").run()
    next(button for button in app.button if button.label == "Add it").click().run()

    assert not app.exception
    copy = app.session_state["copy_of_snap_households"]
    assert copy.choices[0].included and copy.choices[0].percent == 16.0
    assert copy.own[0].title == "[Made](http://x) up"
    assert any("\\[Made\\]" in text.value for text in app.markdown)

    show(app, "Versions")
    show(app, "Your copy")
    assert app.session_state["copy_of_snap_households"] == copy
    next(button for button in app.button if button.label == "Start over").click().run()
    assert app.session_state["copy_of_snap_households"] == before
    assert saved == {path: path.read_bytes() for path in folder.rglob("*") if path.is_file()}


def test_a_change_without_a_name_is_explained(folder):  # noqa: F811
    app = visit("one", series="unemployment_rate", step="your-copy")
    next(button for button in app.button if button.label == "Add it").click().run()
    assert any("Give the change a name" in info.value for info in app.info)
