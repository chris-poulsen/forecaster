"""Changes that people propose for the shared list. All of them are made up."""

from dataclasses import asdict, replace
from datetime import UTC, date, datetime

import pytest
from test_assumptions import store  # noqa: F401
from test_targets import folder, show, visit  # noqa: F401

from forecaster import assumptions
from forecaster.assumptions import Decision
from forecaster.assumptions.decisions import MOST_WAITING, TableStore, propose
from forecaster.assumptions.proposal import Proposal, Refused, as_assumption, can_propose

SENT = datetime(2027, 1, 2, 15, 30, 12, 345, tzinfo=UTC)
CLOSURE = Proposal(
    series="snap_households",
    title="Made-up closure",
    direction="higher",
    low=1.0,
    mid=3.0,
    high=5.0,
    starts=date(2027, 3, 1),
    months=6,
    reason="People lose work.",
    against="They may find other work.",
    review=date(2027, 9, 1),
    proposer="A. Tester",
    proposed=SENT,
)


def approve(one, by: str = "B. Tester", when=datetime(2027, 1, 3, tzinfo=UTC)) -> Decision:
    code = assumptions.answers_code(assumptions.current(one, []))
    return Decision(one.id, one.version, code, "approve", by, when)


def test_a_proposal_changes_a_forecast_only_after_approval(store):  # noqa: F811
    one = propose(store, CLOSURE)
    found = assumptions.listed(store)

    assert found[-1] == one and found[-1].version == one.version
    assert {answer.basis for answer in one.proposed} == {"judgment"}

    def active(day):
        rows = store.answers(), store.decisions()
        return assumptions.active(found, *rows, "snap_households", day)

    assert active(date(2027, 1, 4)) == []
    store.decide(approve(one))
    assert [item.assumption for item in active(date(2027, 1, 4))] == [one]
    assert active(date(2027, 1, 1)) == []  # Nobody knew of it then.


def test_the_same_change_is_listed_once(store):  # noqa: F811
    propose(store, CLOSURE)
    with pytest.raises(Refused, match="already"):
        propose(store, replace(CLOSURE, title="MADE-UP  closure", proposer="Another"))
    assert len(store.proposals()) == 1


def test_only_so_many_can_wait(store):  # noqa: F811
    sent = [propose(store, replace(CLOSURE, title=f"Number {n}")) for n in range(MOST_WAITING)]
    with pytest.raises(Refused, match="Too many"):
        propose(store, CLOSURE)
    store.decide(approve(sent[0]))
    propose(store, CLOSURE)


@pytest.mark.parametrize(
    "change",
    [
        {"title": "[Click](https://example.com)"},
        {"reason": "See www.example.com"},
        {"against": "<b>bold</b>"},
        {"proposer": " "},
        {"title": "x" * 81},
        {"low": 4.0},
        {"mid": 0.0, "low": 0.0},
        {"high": float("nan")},
        {"months": 0.5},
        {"direction": "sideways"},
        {"review": date(2027, 1, 2)},
        {"series": "unemployment_rate"},
        {"series": "food_prices"},
    ],
)
def test_what_cannot_be_shared_is_refused(change):
    with pytest.raises(Refused):
        replace(CLOSURE, **change)


def test_every_allowed_series_makes_a_valid_assumption():
    allowed = [series for series in assumptions.assumption.TARGETS if can_propose(series)]
    assert "snap_households" in allowed
    for series in allowed:
        assert as_assumption(replace(CLOSURE, series=series)).series == series


def test_a_missing_table_means_no_proposals_but_other_failures_are_raised():
    def failing(text):
        def connect():
            raise RuntimeError(text)

        return TableStore(connect, "main")

    assert failing("[TABLE_OR_VIEW_NOT_FOUND] no such table").proposals() == []
    with pytest.raises(RuntimeError):
        failing("connection lost").proposals()


def press(app, label):
    next(button for button in app.button if button.label == label).click().run()
    assert not app.exception


def test_a_change_is_sent_from_a_copy_and_waits_for_approval(folder):  # noqa: F811
    saved = assumptions.FileStore(folder / "assumptions")
    app = visit("one", series="snap_households", step="your-copy")
    app.text_input[0].set_value("Made-up closure").run()
    press(app, "Add it")
    assert saved.proposals() == []
    press(app, "Send it")
    assert any("Not sent" in note.value for note in app.info)

    for box, text in zip(app.text_area, ("People lose work.", "They may not."), strict=True):
        box.set_value(text)
    next(box for box in app.text_input if box.label == "Your name").set_value("A. Tester")
    app.run()
    press(app, "Send it")

    assert [proposal.title for proposal in saved.proposals()] == ["Made-up closure"]
    assert "made_from" not in asdict(saved.proposals()[0])
    choices = app.session_state["copy_of_snap_households"].choices
    assert choices[-1].assumption == saved.proposals()[0].id and not choices[-1].included
    show(app, "3. Known changes")
    assert "Made-up closure" in app.pills[0].options


def test_a_rate_cannot_be_proposed_yet(folder):  # noqa: F811
    app = visit("one", series="unemployment_rate", step="your-copy")
    app.text_input[0].set_value("Made-up closure").run()
    press(app, "Add it")
    assert not any(button.label == "Send it" for button in app.button)
