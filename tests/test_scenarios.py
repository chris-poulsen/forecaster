"""All figures here are synthetic, apart from the scenario files."""

import os
import re
from dataclasses import replace
from datetime import UTC, date, datetime
from itertools import pairwise
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest
from test_forecasts import SQLite

from forecaster import forecasts, scenarios
from forecaster.forecasts import base
from forecaster.forecasts.record import Answer
from forecaster.scenarios.scenario import effect
from forecaster.targets import TARGETS

READ = datetime(2026, 12, 28, 12, tzinfo=UTC)
DATA_TO = date(2026, 9, 1)
LIBRARY = {scenario.id: scenario for scenario in scenarios.load_all()}
RECESSION, PANDEMIC = LIBRARY["recession"], LIBRARY["pandemic"]
SNAP_LAW, RULE = LIBRARY["snap-law-continues"], LIBRARY["snap-eligibility-rule"]
VERSIONS = {
    "pandemic": "a60cd67b26f0",
    "recession": "9edb29bc88dd",
    "snap-law-continues": "d35732cb17ba",
    "unemployment-pandemic": "12cf0c9bacc4",
    "unemployment-recession": "4be29f2b09db",
}


def households(last: str = "2026-09-01") -> pd.DataFrame:
    """SNAP that grows 1% a month, and 2% for two years after each recession and COVID began."""
    months = pd.date_range("1989-01-01", last, freq="MS")
    fast = np.zeros(len(months), dtype=bool)
    for case in RECESSION.cases + PANDEMIC.cases:
        began = pd.Timestamp(case.began)
        fast |= (months > began) & (months <= began + pd.DateOffset(months=24))
    level = np.exp(np.cumsum(np.where(fast, 0.02, 0.01)))
    return pd.concat(
        pd.DataFrame({"region": region, "month": months, "value": size * level})
        for region, size in (("PA", 100.0), ("OH", 50.0))
    )


@pytest.fixture(params=["files", "tables"])
def store(request, tmp_path):
    if request.param == "files":
        return forecasts.FileStore(tmp_path)
    database = SQLite(tmp_path / "forecasts.db")
    return forecasts.TableStore(lambda: database, "main")


def planned(store, scenario=PANDEMIC, **settings) -> forecasts.Case:
    forecast = store.forecasts()[-1]
    given = {"starts": date(2027, 3, 1), "strength": 1.0, "reviewer": "Sam"} | settings
    return scenarios.plan(store, forecast, scenario, households(), **given)


def test_every_suggestion_reads_and_has_a_size():
    assert set(LIBRARY) == {
        "snap-eligibility-rule",
        "recession",
        "pandemic",
        "snap-law-continues",
        "unemployment-recession",
        "unemployment-pandemic",
    }
    assert len(RECESSION.cases) == 3


def test_an_estimate_builds_to_its_size_and_spares_untouched_states():
    """The country loses what the estimate says, though Kansas loses nothing."""
    outcomes = pd.concat(
        pd.DataFrame({"region": region, "month": pd.to_datetime(["2026-09-01"]), "value": size})
        for region, size in (("PA", 900.0), ("KS", 100.0))
    )
    months = pd.date_range("2026-10-01", periods=26, freq="MS")
    expected = pd.concat(
        pd.DataFrame({"region": region, "month": months, "mid": size})
        for region, size in (("PA", 900.0), ("KS", 100.0))
    ).reset_index(drop=True)

    values = scenarios.apply(RULE, expected, outcomes, DATA_TO)
    whole = values.groupby("month")[["low", "mid", "high"]].sum()

    assert whole.loc["2027-10-01", "mid"] == pytest.approx(1000)
    assert whole.loc["2028-04-01", "mid"] == pytest.approx(1000 - 169 / 2)
    assert whole.iloc[-1].tolist() == pytest.approx([1000 - 253.5, 831, 1000 - 84.5])
    assert set(values.loc[values["region"] == "KS", "low"]) == {100.0}


def test_an_estimate_ignores_later_figures():
    expected = base.forecast(households(), READ).values.rename(columns={"period": "month"})
    figures = households("2028-09-01")
    figures.loc[figures["month"] > "2026-09-01", "value"] *= 3

    first, second = (
        scenarios.apply(RULE, expected, one, DATA_TO) for one in (households(), figures)
    )
    pd.testing.assert_frame_equal(first, second)


def test_an_estimate_must_be_in_its_quote():
    with pytest.raises(ValueError, match="quote must hold the size"):
        replace(RULE.estimate, percent_lower=20)
    with pytest.raises(ValueError, match="either past cases or an estimate"):
        replace(RULE, cases=PANDEMIC.cases)


def test_earlier_answers_still_stand():
    """A new way to size a scenario must not send the old ones back for review."""
    assert {id: one.version for id, one in LIBRARY.items() if one.cases} == VERSIONS


def test_only_the_change_after_the_trend_is_left():
    curve = effect(PANDEMIC, households(), DATA_TO)

    assert curve["mid"].iloc[[0, 12, 24]].tolist() == pytest.approx([0, 0.12, 0.24])
    assert curve["low"].iloc[24] == pytest.approx(0.12)
    assert curve["high"].iloc[24] == pytest.approx(0.36)


def test_a_case_already_under_way_is_read_from_the_same_point_on():
    # Fourteen months after the law. The past case grew steadily, so each month adds 1%.
    curve = effect(SNAP_LAW, households(), DATA_TO)

    assert curve["mid"].iloc[[0, 24]].tolist() == pytest.approx([0, 0.24])


def test_later_figures_do_not_change_the_effect():
    figures = households("2028-09-01")
    changed = figures.copy()
    changed.loc[changed["month"] > "2026-09-01", "value"] *= 3

    for scenario in (RECESSION, PANDEMIC, SNAP_LAW):
        pd.testing.assert_frame_equal(
            effect(scenario, figures, DATA_TO), effect(scenario, changed, DATA_TO)
        )


def test_the_effect_starts_once_and_never_repeats():
    expected = base.forecast(households(), READ).values.rename(columns={"period": "month"})

    values = scenarios.apply(PANDEMIC, expected, households(), DATA_TO, date(2027, 3, 1))

    ratio = (values["mid"] / expected["mid"])[values["region"] == "PA"].to_numpy()
    # October 2026 to March 2027 are unchanged, and each month after adds 1%.
    assert ratio[:6].tolist() == pytest.approx([1] * 6)
    assert np.log(ratio[6:]).tolist() == pytest.approx([0.01 * n for n in range(1, 19)])


def test_half_the_strength_is_half_the_effect():
    expected = base.forecast(households(), READ).values.rename(columns={"period": "month"})
    start = date(2026, 10, 1)

    whole = scenarios.apply(PANDEMIC, expected, households(), DATA_TO, start)
    half = scenarios.apply(PANDEMIC, expected, households(), DATA_TO, start, 0.5)

    assert np.log(half["mid"] / expected["mid"]).to_numpy() == pytest.approx(
        np.log(whole["mid"] / expected["mid"]).to_numpy() / 2
    )


def test_planning_saves_a_labelled_case_and_the_answer(store):
    base.update(store, households(), READ, "test")

    case = planned(store, strength=0.5, comment="Worth preparing for")

    assert (case.label, case.title) == ("U1", "Another pandemic starts")
    assert "Starts in March 2027. At 50% of the size seen before." in case.description
    (answer,) = store.answers()
    assert (answer.answer, answer.starts, answer.strength, answer.forecast) == (
        "plan",
        date(2027, 3, 1),
        0.5,
        1,
    )
    assert not scenarios.is_waiting(PANDEMIC, store.answers())
    with pytest.raises(ValueError, match="already saved"):
        planned(store, strength=0.5)


def test_a_scenario_put_away_returns_only_when_it_changes(store):
    base.update(store, households(), READ, "test")
    assert scenarios.is_waiting(RECESSION, store.answers())

    scenarios.put_away(store, RECESSION, "not expected", "Sam", "The economy looks fine")

    assert not scenarios.is_waiting(RECESSION, store.answers())
    assert store.answers()[0].comment == "The economy looks fine"
    assert scenarios.is_waiting(replace(RECESSION, signs="Job losses began"), store.answers())
    assert len(store.cases()) == 1


def test_planned_scenarios_carry_over_once_to_a_new_forecast(store):
    base.update(store, households(), READ, "test")
    planned(store)
    planned(store, RECESSION, starts=date(2026, 10, 1))
    scenarios.put_away(store, SNAP_LAW, "not expected", "Sam")
    later = datetime(2027, 1, 28, 12, tzinfo=UTC)
    new = base.update(store, households("2026-10-01"), later, "test")

    figures = households("2026-10-01")
    notes = scenarios.carry_over(store, new, scenarios.load_all(), figures)
    again = scenarios.carry_over(store, new, scenarios.load_all(), figures)

    # The recession was to start in October, which the figures now cover.
    assert sorted(notes) == [
        "A recession begins: not carried over, because its start has passed",
        "Another pandemic starts: carried over as F-0002 U1",
    ]
    assert again == ["A recession begins: not carried over, because its start has passed"]
    assert [case.label for case in store.cases(new.ref)] == ["Base", "U1"]


@pytest.mark.parametrize("change", [{"answer": "maybe"}, {"reviewer": " "}, {"answer": "plan"}])
def test_an_answer_must_be_complete(change):
    given = {"scenario": "x", "version": "1", "answer": "not expected", "reviewer": "Sam"}
    with pytest.raises(ValueError):
        Answer(**{**given, "answered": READ, **change})


def scenarios_page():
    import os
    import sys
    from pathlib import Path

    import pandas as pd

    sys.path.insert(0, str(Path.cwd() / "app"))
    import scenarios_view

    from forecaster.forecasts import FileStore
    from forecaster.targets import SNAP

    folder = Path(os.environ["TEST_FORECASTS"])
    snap = pd.read_csv(folder / "snap.csv", parse_dates=["month"])
    store = FileStore(folder)
    scenarios_view.show("PA", SNAP, snap, store, store.forecasts()[-1])


@pytest.fixture
def page(tmp_path, monkeypatch) -> AppTest:
    import streamlit as st

    st.cache_data.clear()
    monkeypatch.setenv("TEST_FORECASTS", str(tmp_path))
    households().to_csv(tmp_path / "snap.csv", index=False)
    base.update(forecasts.FileStore(tmp_path), households(), READ, "test")
    app = AppTest.from_function(scenarios_page, default_timeout=30).run()
    assert not app.exception
    return app


def press(app: AppTest, label: str) -> AppTest:
    return next(button for button in app.button if button.label == label).click().run()


def statuses(app: AppTest) -> dict[str, str]:
    """Return what is said under each scenario, after its likelihood and direction."""
    offered = app.radio[0]
    captions = [" · ".join(text.split(" · ")[2:]) for text in offered.proto.captions]
    return dict(zip(offered.options, captions, strict=True))


def test_the_page_records_each_kind_of_answer(page):
    assert set(statuses(page).values()) == {""}
    press(page, "Plan for it")
    assert "Type your name" in page.warning[-1].value

    page.text_input(key="scenario_reviewer").set_value("Sam")
    press(page, "Plan for it")
    assert not page.exception
    assert page.success[0].value.startswith("Saved as F-0001 U1")

    page.radio[0].set_value("recession").run()
    press(page, "I don't expect this")
    assert not page.exception
    assert statuses(page)[SNAP_LAW.title].startswith("Planning for it, Sam")
    assert statuses(page)["A recession begins"].startswith("Not expected, Sam")
    saved = forecasts.FileStore(Path(os.environ["TEST_FORECASTS"]))
    assert len(saved.answers()) == 2


def test_every_what_if_says_how_likely_it_is(page):
    captions = page.radio[0].proto.captions
    assert all(
        re.match(
            r"\d+% chance by \w+ 2028 · \d+\.\d% (higher|lower) than the main forecast in", text
        )
        for text in captions
    )
    page.radio(key="scenario_of_snap_households").set_value("pandemic").run()
    words = " ".join(one.value for one in page.markdown)
    assert "We estimate a **4% chance** that a new pandemic as severe as COVID-19 starts" in words
    assert "Our confidence in this estimate is medium." in words


def test_a_forecast_has_no_more_what_ifs_than_it_has_colors():
    import what_if_colors

    for target in TARGETS.values():
        suggested = [one for one in LIBRARY.values() if one.series == target.series]
        colors = what_if_colors.of(target)
        assert len(suggested) <= what_if_colors.MOST == len(what_if_colors.free(target))
        assert len(set(colors.values())) == len(suggested)
        assert target.color not in colors.values()


def test_labels_at_the_ends_of_lines_do_not_cover_each_other():
    import forecasts_view

    ends = [19.4, 19.5, 16.7, 16.6, 19.4]
    moved = forecasts_view.spread(ends, 8)
    places = sorted(
        value / 8 * forecasts_view.PLOT_HEIGHT + move
        for value, move in zip(ends, moved, strict=True)
    )
    assert moved[0] == 0
    assert all(b - a >= forecasts_view.LABEL_HEIGHT - 0.01 for a, b in pairwise(places))


def test_a_likelihood_past_its_review_date_asks_for_a_new_look(page, monkeypatch):
    import scenarios_view

    assert not page.warning
    monkeypatch.setattr(scenarios_view, "today", lambda: date(2028, 1, 1))
    assert "due for an update" in page.run().warning[0].value


def test_a_what_if_without_a_likelihood_says_so(page, monkeypatch):
    monkeypatch.setattr(scenarios, "load_likelihoods", dict)
    page.run()
    assert not page.exception
    assert all("Chance not yet researched" in text for text in page.radio[0].proto.captions)


def test_rewording_keeps_answers_until_the_idea_changes():
    for one in LIBRARY.values():
        assert one.version == one.reworded[1]
        assert replace(one, signs="Something new happened").version not in one.reworded


def test_every_suggested_scenario_has_one_likelihood():
    known = scenarios.load_likelihoods()

    assert set(known) == set(LIBRARY)
    assert known["pandemic"] is known["unemployment-pandemic"]
    for one in LIBRARY.values():
        assert scenarios.of_saved(one.series, one.title) is not None
    assert scenarios.of_saved(PANDEMIC.series, "Something nobody suggested") is None


@pytest.mark.parametrize(
    "change",
    [
        {"low": 0},
        {"high": 100},
        {"mid": 99},
        {"sure": "certain"},
        {"sources": ()},
        {"researched": date(2020, 1, 1)},
        {"review": date(2040, 1, 1)},
    ],
)
def test_a_likelihood_that_cannot_be_right_is_refused(change):
    with pytest.raises(ValueError):
        replace(scenarios.load_likelihoods()["pandemic"], **change)


def test_the_page_says_an_estimate_cannot_be_checked(page):
    page.radio(key="scenario_of_snap_households").set_value(RULE.id).run()

    assert not page.exception
    words = " ".join(one.value for one in page.markdown)
    assert "16.9 percent" in words and "no past figures can check that estimate" in words
    assert "Same as the estimate" in page.selectbox(key=f"strength_{RULE.id}").options
