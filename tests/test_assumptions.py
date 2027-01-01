"""All figures here are synthetic, apart from the proposals in the library."""

import os
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest
from streamlit.util import calc_hash
from test_forecasts import SQLite

from forecaster import assumptions, forecasts, scenarios
from forecaster.assumptions import Answer, Decision, Source
from forecaster.assumptions import assumption as module
from forecaster.assumptions.decisions import Added
from forecaster.forecasts import base
from forecaster.targets import SNAP, TARGETS

READ = datetime(2026, 12, 28, 12, tzinfo=UTC)
NOW = datetime(2026, 12, 30, 12, tzinfo=UTC)
TODAY = NOW.date()
LIBRARY = {assumption.id: assumption for assumption in assumptions.load_all()}
MEDICAID = LIBRARY["medicaid-work-rule-2027"]
# As first proposed. Its research is from after NOW, when these tests decide.
SNAP_FALL = replace(LIBRARY["snap-fall-continues"], findings=())
ENROLLED = TARGETS["medicaid_enrollment"]


def answer(question: str, **given) -> Answer:
    return Answer(
        question,
        **{
            "text": "Because",
            "basis": "judgment",
            "known_on": TODAY,
            "answered_by": "Ana",
            "answered": NOW,
            **given,
        },
    )


ANSWERS = {
    "past_case": answer("past_case", low=5, mid=10, high=20),
    "timing": answer("timing", mid=10),
}


def flat(level: float = 1000, last: str = "2026-09-01", regions=("PA", "OH")) -> pd.DataFrame:
    months = pd.date_range("2016-01-01", last, freq="MS")
    return pd.concat(
        pd.DataFrame({"region": region, "month": months, "value": float(level)})
        for region in regions
    )


def forecast_from(data_to: str, level: float = 1000, months: int = 24) -> pd.DataFrame:
    after = pd.date_range(data_to, periods=months + 1, freq="MS")[1:]
    return pd.concat(
        pd.DataFrame({"region": r, "month": after, "low": level, "mid": level, "high": level})
        for r in ("PA", "OH")
    ).reset_index(drop=True)


def decide(assumption, choice="approve", added=(), when=NOW) -> Decision:
    code = assumptions.answers_code(assumptions.current(assumption, added))
    return Decision(assumption.id, assumption.version, code, choice, "Ana", when)


def approved(assumption, answers=ANSWERS) -> assumptions.Approved:
    return assumptions.Approved(assumption, answers, decide(assumption))


def test_rewording_keeps_an_approval_until_the_idea_changes():
    for one in LIBRARY.values():
        assert one.version == one.reworded[1]
        assert replace(one, reason="Something new happened").version not in one.reworded


def test_every_proposal_is_complete():
    scenario_ids = {scenario.id for scenario in scenarios.load_all()}
    for assumption in LIBRARY.values():
        answers = assumptions.current(assumption, [])
        assert assumptions.sized(answers)
        assert answers["wrong_if"].day > assumption.drafted
        assert set(assumption.overlaps) <= scenario_ids
        assert assumption.known_on <= assumption.drafted


def test_the_effect_builds_and_is_the_size_asked_for():
    plain = forecast_from("2026-09-01")
    result = assumptions.apply([(SNAP_FALL, ANSWERS)], plain, flat(), date(2026, 9, 1))
    ohio = result[result["region"] == "OH"].set_index("month")

    # It starts in October 2026 and takes 10 months to reach 10%.
    assert ohio["mid"].iloc[0] == pytest.approx(990)
    assert ohio["mid"].iloc[9] == ohio["mid"].iloc[-1] == pytest.approx(900)
    assert ohio["low"].iloc[-1] == pytest.approx(800)
    assert ohio["high"].iloc[-1] == pytest.approx(950)


def test_only_the_effect_still_to_come_is_added():
    """By December three tenths has happened, so the figures already hold it."""
    seen = flat(last="2026-12-01")
    seen.loc[seen["month"] >= "2026-10-01", "value"] = 970.0
    plain = forecast_from("2026-12-01", level=970)

    result = assumptions.apply([(SNAP_FALL, ANSWERS)], plain, seen, date(2026, 12, 1))

    assert result["mid"].iloc[23] == pytest.approx(900)


def test_an_effect_that_is_over_adds_nothing():
    plain = forecast_from("2028-01-01")
    result = assumptions.apply([(SNAP_FALL, ANSWERS)], plain, flat(), date(2028, 1, 1))

    assert result["mid"].tolist() == plain["mid"].tolist()


def test_figures_after_the_forecast_date_change_nothing():
    plain, data_to = forecast_from("2026-09-01"), date(2026, 9, 1)
    later = flat(last="2027-06-01")
    later.loc[later["month"] > "2026-09-01", "value"] = 5.0

    now = assumptions.apply([(SNAP_FALL, ANSWERS)], plain, flat(), data_to)
    pd.testing.assert_frame_equal(
        now, assumptions.apply([(SNAP_FALL, ANSWERS)], plain, later, data_to)
    )
    early = replace(SNAP_FALL, starts=date(2027, 3, 1))
    pd.testing.assert_frame_equal(
        assumptions.apply([(early, ANSWERS)], plain, flat(), data_to),
        assumptions.apply([(early, ANSWERS)], plain, later, data_to),
    )


def test_reach_and_share_give_the_size_only_where_it_applies():
    only = replace(MEDICAID, states=("PA",), starts=date(2026, 10, 1))
    answers = {
        "reach": answer("reach", mid=400),
        "share": answer("share", low=25, mid=50, high=50),
        "timing": answer("timing", mid=1),
    }
    plain = forecast_from("2026-09-01")
    result = assumptions.apply([(only, answers)], plain, flat(), date(2026, 9, 1))
    last = result.groupby("region").last()

    assert last["mid"].to_dict() == pytest.approx({"PA": 800, "OH": 1000})
    assert last.loc["PA", "high"] == pytest.approx(900)


def test_two_ranges_combine_and_a_missing_one_stays_missing():
    plain = forecast_from("2026-09-01")
    plain["low"], plain["high"] = 970.0, 1030.0
    wide = answer("past_case", low=6, mid=10, high=14)
    answers = {"past_case": wide, "timing": answer("timing", mid=1)}

    result = assumptions.apply([(SNAP_FALL, answers)], plain, flat(), date(2026, 9, 1))
    both = assumptions.apply([(SNAP_FALL, answers)] * 2, plain, flat(), date(2026, 9, 1))
    none = assumptions.apply(
        [(SNAP_FALL, answers)],
        plain.assign(low=np.nan, high=np.nan),
        flat(),
        date(2026, 9, 1),
    )

    assert result["low"].iloc[0] == pytest.approx(900 - 50)
    assert both["low"].iloc[0] == pytest.approx(800 - np.hypot(30, 80))
    assert none["low"].isna().all() and none["mid"].iloc[0] == pytest.approx(900)


@pytest.mark.parametrize(
    "wrong",
    [
        {"question": "share", "mid": 120},
        {"question": "share", "low": 30, "mid": 20},
        {"question": "share"},
        {"question": "wrong_if"},
        {"question": "states", "basis": "researched"},
        {"question": "states", "basis": "guess"},
        {"question": "states", "text": " "},
        {"question": "states", "answered_by": ""},
        {"question": "states", "sources": (Source("CBO", "https://a", date(2027, 1, 1), "x"),)},
    ],
)
def test_a_bad_answer_is_refused(wrong):
    with pytest.raises(ValueError):
        answer(**wrong)


def active(decisions, added=(), as_of=TODAY, library=(SNAP_FALL,)):
    return assumptions.active(library, added, decisions, SNAP.series, as_of)


def test_only_an_approval_that_stands_is_used():
    yes = decide(SNAP_FALL)
    later = NOW + timedelta(hours=1)

    assert not active([])
    assert [a.assumption.id for a in active([yes])] == [SNAP_FALL.id]
    assert not active([yes, decide(SNAP_FALL, "withdraw", when=later)])
    assert not active([yes, decide(SNAP_FALL, "decline", when=later)])
    # Asking for research leaves it in place.
    assert active([yes, decide(SNAP_FALL, "research", when=later)])
    assert not active([yes], library=[replace(SNAP_FALL, reason="Another")])
    assert not assumptions.active([SNAP_FALL], [], [yes], "medicaid_enrollment", TODAY)


def test_an_approval_keeps_the_answers_it_was_given_for():
    yes = decide(SNAP_FALL)
    bigger = Added(SNAP_FALL.id, answer("past_case", mid=50, answered=NOW + timedelta(minutes=5)))

    ((one),) = active([yes], [bigger])
    assert one.answers["past_case"].mid == 9.3
    assert "new answers" in assumptions.status(SNAP_FALL, [bigger], [yes], TODAY)

    again = decide(SNAP_FALL, added=[bigger], when=NOW + timedelta(hours=1))
    ((one),) = active([yes, again], [bigger])
    assert one.answers["past_case"].mid == 50


def test_nothing_public_later_is_used():
    yes = decide(SNAP_FALL, when=datetime(2026, 1, 1, tzinfo=UTC))

    assert not active([yes], as_of=date(2026, 6, 1))
    assert not active([decide(SNAP_FALL)], as_of=date(2026, 12, 29))


def test_an_approval_without_a_size_is_not_used():
    unsized = replace(SNAP_FALL, proposed=SNAP_FALL.proposed[1:])
    yes = decide(unsized)

    assert not active([yes], library=[unsized])
    assert assumptions.status(unsized, [], [], TODAY) == "Needs a size"
    assert "needs a size" in assumptions.status(unsized, [], [yes], TODAY)


def test_the_status_says_where_it_stands():
    def status(*choices, today=TODAY):
        rows = [
            decide(SNAP_FALL, choice, when=NOW + timedelta(hours=n))
            for n, choice in enumerate(choices)
        ]
        return assumptions.status(SNAP_FALL, [], rows, today)

    assert status() == "Waiting for your answer"
    assert status("approve") == "In the main forecast"
    assert status("approve", today=date(2027, 8, 1)) == "In the main forecast, review due"
    assert status("decline") == "Declined"
    assert status("approve", "withdraw") == "Withdrawn"
    assert status("research") == "Researching"


@pytest.fixture(params=["files", "tables"])
def store(request, tmp_path):
    if request.param == "files":
        return assumptions.FileStore(tmp_path)
    database = SQLite(tmp_path / "test.db")
    for create in assumptions.CREATE:
        database.db.execute(create.format(schema="main"))
    return assumptions.TableStore(lambda: database, "main")


def test_decisions_and_answers_come_back_as_they_were_saved(store):
    source = Source("CBO", "https://cbo.gov", date(2026, 2, 1), 'Said "39.3", twice')
    added = [
        Added("a", answer("share", low=1, mid=2.5, high=3, basis="researched", sources=(source,))),
        Added("a", answer("wrong_if", day=date(2027, 7, 1))),
    ]
    for one in added:
        store.add_answer(one)
    decision = replace(decide(SNAP_FALL), comment="Fine, for now")
    store.decide(decision)

    assert store.answers() == added
    assert store.decisions() == [decision]
    # The approval must still match after a round trip.
    assert active(store.decisions())


def test_a_forecast_is_saved_with_and_without(tmp_path):
    store = forecasts.FileStore(tmp_path)
    first = base.update(store, flat(), READ, "test")
    chosen = [approved(SNAP_FALL)]

    second = base.reapply(store, flat(), "Ana", SNAP, chosen)
    values, plain, _ = base.saved_values(store, second)

    assert second.replaces == first.number and second.as_of == datetime.now(UTC).date()
    assert plain["mid"].iloc[-1] == 1000 and values["mid"].iloc[-1] == pytest.approx(900)
    assert {case.label for case in store.cases(second.ref)} == {"Base", "Without assumptions"}
    assert "approved by Ana" in second.description
    # The weekly load finds the same thing and adds nothing.
    assert base.reapply(store, flat(), "Ana", SNAP, chosen) is None
    assert base.update(store, flat(), READ, "test", SNAP, chosen) is None

    third = base.reapply(store, flat(), "Ana", SNAP, [])
    assert base.saved_values(store, third)[0]["mid"].iloc[-1] == 1000
    assert "includes none" in third.description
    assert [case.kind for case in store.cases(third.ref)] == ["base"]


def test_a_scenario_already_in_the_base_is_not_added_on_top(tmp_path):
    from test_scenarios import SNAP_LAW, households

    store = forecasts.FileStore(tmp_path)
    first = base.update(store, households(), READ, "test")
    starts = scenarios.first_month(SNAP_LAW, first.data_to)
    scenarios.plan(
        store, first, SNAP_LAW, households(), starts=starts, strength=1.0, reviewer="Ana"
    )
    chosen = [approved(SNAP_FALL)]
    second = base.reapply(store, households(), "Ana", SNAP, chosen)

    notes = scenarios.carry_over(
        store, second, scenarios.load_all(), households(), assumptions.overlapped(chosen)
    )

    assert "the base case has it" in notes[0]
    assert {case.kind for case in store.cases(second.ref)} == {"base", "without"}


def page():
    import os
    from pathlib import Path

    import assumptions_view
    import pandas as pd
    import streamlit as st

    from forecaster import assumptions
    from forecaster.forecasts import FileStore
    from forecaster.targets import TARGETS

    folder = Path(os.environ["TEST_FOLDER"])
    figures = pd.read_csv(folder / "figures.csv", parse_dates=["month"])
    saved, store = FileStore(folder), assumptions.FileStore(folder)

    def weigh():
        target = TARGETS[st.query_params["series"]]
        latest = [one for one in saved.forecasts() if one.series == target.series][-1]
        state = os.environ.get("TEST_STATE", "US")
        assumptions_view.weigh(state, target, figures, saved, store, latest, questions)

    forecast = st.Page(weigh, title="Forecast", url_path="forecast")
    questions = st.Page(
        lambda: assumptions_view.show(store, questions, forecast), title="Questions", default=True
    )
    st.navigation([questions, forecast]).run()


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1] / "app"))
    monkeypatch.setitem(os.environ, "TEST_FOLDER", str(tmp_path))
    # The page keeps what it read, whichever store it came from.
    st.cache_data.clear()
    figures = flat(level=30_000_000)
    figures.to_csv(tmp_path / "figures.csv", index=False)
    for target in (SNAP, ENROLLED):
        base.update(forecasts.FileStore(tmp_path), figures, READ, "test", target)
    return tmp_path


def visit(path: str = "", **address) -> AppTest:
    app = AppTest.from_function(page, default_timeout=30)
    app._page_hash = calc_hash(path)
    for name, value in address.items():
        app.query_params[name] = value
    app.run()
    assert not app.exception
    return app


def weigh(assumption) -> AppTest:
    return visit("forecast", series=assumption.series)


def badges(app: AppTest) -> str:
    return " ".join(one.value for one in app.markdown if "-badge[" in one.value)


def test_approving_on_the_page_changes_the_forecast_and_withdrawing_undoes_it(folder):
    store = forecasts.FileStore(folder)
    app = weigh(SNAP_FALL)

    app.button(key=f"approve_{SNAP_FALL.id}").click().run()
    assert "name" in app.warning[0].value and len(store.forecasts()) == 2

    app.text_input(key=f"decider_{SNAP_FALL.id}").set_value("Ana")
    app.button(key=f"approve_{SNAP_FALL.id}").click().run()
    assert not app.exception
    assert "F-0003" in app.success[0].value
    assert "In the main forecast" in badges(app)
    assert app.button(key=f"approve_{SNAP_FALL.id}").disabled
    values, plain, _ = base.saved_values(store, store.forecasts()[-1])
    assert values["mid"].sum() < plain["mid"].sum()

    app.text_input(key=f"decider_{SNAP_FALL.id}").set_value("Ana")
    app.button(key=f"decline_{SNAP_FALL.id}").click().run()
    assert "Withdrawn" in app.success[0].value and "F-0004" in app.success[0].value


def test_declining_changes_no_forecast(folder):
    app = weigh(MEDICAID)
    app.text_input(key=f"decider_{MEDICAID.id}").set_value("Ana")
    app.text_input(key=f"why_{MEDICAID.id}").set_value("Too soon")
    app.button(key=f"decline_{MEDICAID.id}").click().run()

    assert "Declined" in badges(app)
    assert "Too soon" in " ".join(text.value for text in app.caption)
    assert len(forecasts.FileStore(folder).forecasts()) == 2


def test_an_answer_can_be_added_and_a_bad_one_is_explained(folder):
    app = visit(assumption=MEDICAID.id, question=f"{MEDICAID.id}.share")
    save = next(button for button in app.button if button.label == "Save answer")
    save.click().run()
    assert "name" in app.warning[0].value

    app.text_input(key=f"answerer_{MEDICAID.id}").set_value("Ana")
    app.text_area(key=f"text_share_{MEDICAID.id}").set_value("A careful look")
    app.number_input(key=f"mid_share_{MEDICAID.id}").set_value(12.0)
    next(button for button in app.button if button.label == "Save answer").click().run()

    assert not app.exception and app.success
    assert assumptions.FileStore(folder).answers()[0].answer.mid == 12
    assert "A careful look" in " ".join(text.value for text in app.markdown)


RESEARCHED = """
researched = 2026-12-30T12:00:00Z
[[answers]]
question = "share"
mid = 20
text = "One in five."
basis = "researched"
known_on = 2026-12-01
sure = "low"
disagree = "Nothing found."
would_change = "New figures."
[[answers.sources]]
publisher = "P"
url = "https://example.org"
published = 2026-12-01
passage = "20 percent of them"
[[not_found]]
question = "timing"
looked = "Two agencies. Neither gives a date."
"""


def test_research_waits_for_approval_and_does_not_end_one(tmp_path):
    (tmp_path / f"{MEDICAID.id}.toml").write_text(RESEARCHED)
    path = module.LIBRARY / f"{MEDICAID.id}.toml"
    before = module.load(path, tmp_path / "none")
    after = module.load(path, tmp_path)
    early = decide(before, when=datetime(2026, 12, 30, 11, tzinfo=UTC))

    assert after.version == before.version
    assert assumptions.current(after, [])["share"].mid == 20
    assert after.not_found[0].question == "timing"
    (kept,) = assumptions.active([after], [], [early], after.series, date(2026, 12, 31))
    assert kept.answers == assumptions.current(before, [])
    status = assumptions.status(after, [], [early], date(2026, 12, 31))
    assert status == "In the main forecast, with new answers to approve"


def test_a_persons_later_answer_counts_over_research():
    answer = replace(MEDICAID.findings[0].answer, answered_by="Ana", answered=datetime.now(UTC))
    added = [Added(MEDICAID.id, answer)]
    assert assumptions.current(MEDICAID, added)["share"].answered_by == "Ana"


def test_research_is_never_dated_ahead():
    """An approval would not count answers from after it was given."""
    times = [f.answer.answered for one in LIBRARY.values() for f in one.findings]
    assert times and max(times) <= datetime.now(UTC)


def test_the_page_shows_how_sure_research_is_and_what_to_ask(folder):
    app = visit(question=f"{MEDICAID.id}.share")

    assert "Medium certainty" in badges(app)
    assert any(MEDICAID.title in one.value for one in app.code)


def test_the_least_certain_question_comes_first(folder):
    import assumptions_view

    listed = assumptions_view.open_questions(list(LIBRARY.values()), [])

    ranks = [one.rank for one in listed]
    assert ranks == sorted(ranks) and len(set(ranks)) > 2
