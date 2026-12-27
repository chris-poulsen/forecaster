import sqlite3
from contextlib import closing
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

import pandas as pd
import pytest

from forecaster.events import policy
from forecaster.stories import (
    Approval,
    AssumedEvent,
    Channel,
    Correction,
    Report,
    Story,
    StoryEvent,
    is_approved,
    load_all,
    phases,
)
from forecaster.stories.approvals import version
from forecaster.stories.store import CREATE, FileStore, TableStore
from forecaster.stories.story import from_fema, from_policy

SOURCE = (Report("Example", "https://example.org"),)


def event(day: str, signal: str, known: str | None = None, **more) -> StoryEvent:
    starts = date.fromisoformat(day)
    return StoryEvent(
        id=f"{day}-{signal}",
        title="Made up",
        known=date.fromisoformat(known) if known else starts,
        starts=starts,
        category="public health",
        reports=SOURCE,
        signal=signal,
        **more,
    )


def story(*events: StoryEvent, **more) -> Story:
    return Story("made-up", "Made up", "", date(2026, 1, 1), events, (), **more)


def names(found) -> list[tuple[str, str]]:
    return [(phase.name, phase.starts.isoformat()) for phase in found]


def test_one_binding_decision_changes_the_phase_but_one_opinion_does_not():
    opinion = story(event("2020-01-01", "worse"), event("2020-01-10", "worse", region="PA"))
    decision = story(event("2020-01-01", "worse"), event("2020-01-10", "worse", binding=True))

    assert names(phases(opinion, date(2020, 1, 20))) == [("emerging", "2020-01-01")]
    assert names(phases(opinion, date(2020, 1, 20), "PA"))[-1] == ("escalating", "2020-01-10")
    assert names(phases(decision, date(2020, 1, 20)))[-1] == ("escalating", "2020-01-10")


def test_two_signs_must_agree_and_be_close_together():
    start = event("2020-01-01", "worse", binding=True)
    close = story(start, event("2020-01-10", "better"), event("2020-02-10", "better"))
    split = story(start, event("2020-01-10", "better"), event("2020-01-20", "worse"))
    apart = story(start, event("2020-01-10", "better"), event("2020-04-10", "better"))

    assert names(phases(close, date(2020, 2, 10)))[-1] == ("easing", "2020-02-10")
    assert names(phases(split, date(2020, 2, 10)))[-1] == ("escalating", "2020-01-01")
    assert names(phases(apart, date(2020, 4, 10)))[-1] == ("sustained", "2020-03-10")


def test_a_quiet_story_settles_fades_and_can_return():
    quiet = story(event("2020-01-01", "worse", binding=True), event("2022-01-01", "worse"))

    assert names(phases(quiet, date(2022, 1, 1))) == [
        ("escalating", "2020-01-01"),
        ("sustained", "2020-03-01"),
        ("dormant", "2020-12-31"),
        ("emerging", "2022-01-01"),
    ]


def test_an_announced_end_is_known_before_it_happens():
    ending = story(
        event("2020-01-01", "worse", binding=True),
        event("2020-06-01", "over", known="2020-02-01", binding=True),
    )

    assert names(phases(ending, date(2020, 1, 31))) == [("escalating", "2020-01-01")]
    assert names(phases(ending, date(2020, 2, 1)))[-1] == ("dormant", "2020-06-01")


def test_a_phase_waits_until_its_event_is_public():
    late = story(event("2020-01-01", "worse"), event("2020-01-05", "worse", known="2020-02-01"))

    assert names(phases(late, date(2020, 3, 1)))[-1] == ("escalating", "2020-02-01")


@pytest.mark.parametrize("covid", [s for s in load_all() if s.id == "covid-19"])
def test_later_events_never_change_what_was_known_earlier(covid):
    today = date(2026, 12, 27)
    final = phases(covid, today)
    day = date(2020, 1, 1)
    while day < date(2023, 9, 1):
        then = phases(covid, day)
        # Rewriting everything that was not yet public must change nothing.
        rewritten = replace(
            covid,
            events=tuple(
                e if e.known <= day else replace(e, signal="worse", binding=True)
                for e in covid.events
            ),
            corrections=(Correction("dormant", day, today, "Someone", "Hindsight"),),
        )
        assert phases(rewritten, day) == then
        started = [phase for phase in then if phase.starts <= day]
        assert started == [phase for phase in final if phase.starts <= day]
        day += timedelta(days=1)


def test_every_drafted_story_is_complete():
    for drafted in load_all():
        assert drafted.owner == "public"
        assert drafted.channels and drafted.uncertain
        assert all(e.owner == "public" and e.reports for e in drafted.events)
        assert all(e.known <= drafted.drafted for e in drafted.events)
        assert drafted.corrections == ()


def test_covid_returns_in_waves_and_ends_with_the_emergency():
    covid = next(s for s in load_all() if s.id == "covid-19")
    found = names(phases(covid, date(2026, 12, 27)))

    assert [name for name, _ in found].count("escalating") == 5
    assert found[-1] == ("dormant", "2023-05-11")


def test_rule_changes_and_fema_declarations_fit_the_format():
    change = policy.load()[0]
    assert from_policy(change).known == change.announced

    rows = pd.DataFrame(
        {
            "state": ["PA", "PA", "NY"],
            "incidentId": ["1", "1", "2"],
            "declarationType": ["EM", "DR", "DR"],
            "declarationDate": ["2020-03-13T00", "2020-03-30T00", "2020-03-20T00"],
            "incidentType": ["Biological"] * 3,
            "incidentBeginDate": ["2020-01-20T00"] * 3,
            "placeCode": ["99001"] * 3,
            "designatedArea": ["Adams"] * 3,
        }
    )
    found = from_fema(rows, ["1"])

    assert [(e.region, e.starts, e.known) for e in found] == [
        ("PA", date(2020, 1, 20), date(2020, 3, 13))
    ]
    assert from_fema(rows, ["1"], as_of=date(2020, 3, 12)) == []


def test_an_event_can_name_the_series_that_measures_it():
    assert event("2020-01-01", "none", series="food_prices").series == "food_prices"
    with pytest.raises(ValueError, match="series"):
        event("2020-01-01", "none", series="stock_prices")


def test_a_channel_needs_a_direction_and_a_lag():
    with pytest.raises(ValueError, match="direction"):
        Channel("snap_households", "Jobs", "sideways", (0, 3), "")
    with pytest.raises(ValueError, match="lag"):
        Channel("snap_households", "Jobs", "up", (3, 0), "")


def test_an_assumed_event_needs_a_likelihood_and_a_range():
    def assume(likelihood, effect):
        return AssumedEvent(
            "food bank", "Plant closes", date(2027, 3, 1), likelihood, "snap_households", effect
        )

    assert assume(0.4, (0.01, 0.05)).comment == ""
    with pytest.raises(ValueError, match="likelihood"):
        assume(40, (0.01, 0.05))
    with pytest.raises(ValueError, match="effect"):
        assume(0.4, (0.05, 0.01))


def test_a_forecast_needs_both_approvals_and_either_can_be_undone():
    made = story(event("2020-01-01", "worse", binding=True))
    now = datetime(2020, 1, 10, tzinfo=UTC)

    def approve(day: int, yes: bool = True, forecast: str | None = None) -> Approval:
        when = datetime(2020, 1, day, tzinfo=UTC)
        return Approval(made.id, version(made, when), "Reviewer", when, yes, forecast)

    assert not is_approved([], made, now)
    assert is_approved([approve(2)], made, now)
    assert not is_approved([approve(2)], made, now, "food bank")
    assert is_approved([approve(2), approve(3, forecast="food bank")], made, now, "food bank")
    assert not is_approved([approve(4, yes=False), approve(2)], made, now)
    assert not is_approved([approve(12)], made, now)


def test_a_change_of_phase_needs_a_new_approval_but_a_routine_event_does_not():
    first = event("2020-01-01", "worse", binding=True)
    made = story(first)
    now = datetime(2020, 1, 20, tzinfo=UTC)
    approval = Approval(made.id, version(made, now), "Reviewer", now, True)

    assert is_approved([approval], story(first, event("2020-01-10", "none")), now)
    assert not is_approved([approval], story(first, event("2020-01-10", "over")), now)


def test_a_lapse_in_funding_starts_and_ends_a_shutdown():
    shutdowns = next(s for s in load_all() if s.id == "government-shutdowns")

    during, after = phases(shutdowns, date(2025, 10, 5)), phases(shutdowns, date(2025, 11, 12))

    assert during[-1].name == "escalating"
    assert after[-1].name == "dormant"


def decisions() -> list[Approval]:
    when = datetime(2026, 12, 27, 4, 0, tzinfo=UTC)
    return [
        Approval("covid-19", "abc", "Sam", when, True, comment="Looks right, mostly"),
        Approval("covid-19", "abc", "Sam", when + timedelta(hours=1), False, "food bank"),
    ]


def test_a_file_keeps_every_decision(tmp_path):
    saved = FileStore(tmp_path / "data" / "approvals.csv")
    assert saved.read() == []

    for approval in decisions():
        saved.add([approval])

    assert saved.read() == decisions()


def test_the_table_only_gains_rows_and_text_cannot_change_the_statement(tmp_path):
    path = tmp_path / "approvals.db"
    statements = []

    class Connection:
        """Runs the statements in SQLite, which has no true or false or time type."""

        def __enter__(self):
            self.db = sqlite3.connect(path)
            return self

        def __exit__(self, *error):
            self.db.commit()
            self.db.close()

        def cursor(self):
            cursor = self.db.cursor()

            class Cursor:
                def execute(self, statement, given=None):
                    statements.append(statement)
                    values = {
                        k: v.isoformat() if isinstance(v, datetime) else v
                        for k, v in (given or {}).items()
                    }
                    cursor.execute(statement, values)

                def fetchall(self):
                    return [
                        (*row[:3], datetime.fromisoformat(row[3]), bool(row[4]), *row[5:])
                        for row in cursor.fetchall()
                    ]

                def close(self):
                    cursor.close()

            return closing(Cursor())

    with Connection() as connection, connection.cursor() as cursor:
        cursor.execute(CREATE.format(table="approvals"))
    saved = TableStore(Connection, "approvals")
    hostile = replace(decisions()[0], comment="'); DROP TABLE approvals; --")

    saved.add(decisions())
    saved.add([hostile])
    saved.add([])

    assert saved.read() == [*decisions(), hostile]
    assert not any("DROP" in statement for statement in statements)
