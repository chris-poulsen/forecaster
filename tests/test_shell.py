"""Checks the words and rows that the pages share, and that Home lists what waits for a person."""

import sys
from datetime import UTC, date, datetime
from pathlib import Path

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from forecaster import assumptions
from forecaster.targets import INCOME, SNAP, UNEMPLOYMENT

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

import home_view  # noqa: E402
import shell  # noqa: E402

LINKS = {name: name for name in ("forecast", "assumptions", "story-reviews", "suggestions")}
TODAY = date(2026, 12, 31)


@pytest.mark.parametrize(
    ("target", "value", "words"),
    [
        (SNAP, 19_382_920, "19.4 million"),
        (SNAP, 669_123, "669,000"),
        (UNEMPLOYMENT, 4.25, "4.2%"),
        (INCOME, 27_600_000_000, "$27.6 trillion"),
    ],
)
def test_figures_are_written_to_be_read_at_a_glance(target, value, words):
    assert shell.in_words(target, value) == words


@pytest.mark.parametrize(
    ("target", "value", "before", "words"),
    [
        (SNAP, 90, 100, "10.0% lower than"),
        (UNEMPLOYMENT, 5.0, 4.0, "1.0 points higher than"),
        (SNAP, 100, 100, "the same as"),
    ],
)
def test_a_change_is_in_points_for_a_rate_and_percent_otherwise(target, value, before, words):
    assert shell.moved(target, value, before) == words


def waiting(added=(), decided=()) -> dict[str, dict]:
    found = {"assumptions": (list(added), list(decided)), "scenarios": [], "stories": []}
    rows = home_view.waiting({**found, "sources": []}, LINKS, TODAY, frozenset())
    return {row["name"]: row for row in rows}


def test_home_lists_each_decision_and_where_to_make_it():
    rows = waiting()

    assert rows["weigh_snap-fall-continues"]["params"] == {
        "series": "snap_households",
        "step": "weigh",
    }
    assert rows["what_ifs_snap_households"]["title"] == "3 what-ifs for SNAP households"
    assert {"stories", "sources"} <= set(rows)


def test_a_decision_leaves_the_list_once_it_is_made():
    one = next(one for one in assumptions.load_all() if one.id == "snap-fall-continues")
    answers = assumptions.current(one, [])
    code = assumptions.answers_code(answers)
    # After every answer, because an approval covers only the answers given before it.
    when = datetime(2026, 12, 31, 23, 59, tzinfo=UTC)
    assert all(answer.answered <= when for answer in answers.values() if answer.answered)
    approved = assumptions.Decision(one.id, one.version, code, "approve", "Ana", when)

    rows = waiting(decided=[approved])

    assert "weigh_snap-fall-continues" not in rows
    # The scenario that the assumption already covers no longer needs an answer.
    assert rows["what_ifs_snap_households"]["title"] == "2 what-ifs for SNAP households"


def test_coming_up_leaves_out_other_states_and_replaced_dates():
    events = pd.DataFrame(
        {
            "began": pd.to_datetime(["2027-10-01", "2029-10-01", "2027-02-01", "2026-01-01"]),
            "state": ["US", "US", "OH", "US"],
            "title": ["Old date", "New date", "Ohio", "Past"],
            "status": ["Replaced, now 1 Oct 2029", "", "", ""],
        }
    )
    now = pd.Timestamp(TODAY)
    assert home_view.coming(events, "PA", now)["title"].tolist() == ["New date"]
    assert home_view.coming(events, "OH", now)["title"].tolist() == ["Ohio", "New date"]


def home():
    import os
    from pathlib import Path

    import home_view
    import pandas as pd
    import streamlit as st

    from forecaster import assumptions, forecasts, suggestions
    from forecaster.stories.store import FileStore

    folder = Path(os.environ["TEST_FOLDER"])
    months = pd.date_range("2024-01-01", periods=30, freq="MS")
    snap = pd.DataFrame({"region": "PA", "month": months, "value": 2_000_000.0})
    events = pd.DataFrame(
        {
            "began": [pd.Timestamp("2099-01-01")],
            "state": "US",
            "title": "Far ahead",
            "status": "",
        }
    )
    stores = {
        "scenarios": forecasts.FileStore(folder),
        "assumptions": assumptions.FileStore(folder),
        "sources": suggestions.FileStore(folder / "sources.csv"),
        "stories": None if "TEST_BROKEN" in os.environ else FileStore(folder / "stories.csv"),
    }
    names = ("forecast", "assumptions", "story-reviews", "suggestions", "events")
    links = {name: st.Page(lambda: None, title=name, url_path=name) for name in names}
    main = st.Page(
        lambda: home_view.show("PA", {"snap_households": snap}, events, stores, links),
        title="Home",
        default=True,
    )
    st.navigation([main, *links.values()]).run()


@pytest.mark.parametrize("broken", [False, True])
def test_home_shows_figures_and_survives_a_store_that_fails(tmp_path, monkeypatch, broken):
    st.cache_data.clear()
    monkeypatch.setenv("TEST_FOLDER", str(tmp_path))
    if broken:
        monkeypatch.setenv("TEST_BROKEN", "yes")

    app = AppTest.from_function(home, default_timeout=30).run()

    assert not app.exception
    assert app.metric[0].value == "2.0 million"
    assert any("Far ahead" in one.value for one in app.markdown)
    links = [link.proto.label for link in app.main.get("page_link")]
    assert "3 what-ifs for SNAP households" in links
    assert ("4 stories to review" in links) is not broken
    assert any("may be short" in one.value for one in app.caption) is broken
    st.cache_data.clear()
