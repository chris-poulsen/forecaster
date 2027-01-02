"""Runs the app's pages without the network or Databricks."""

import importlib
from pathlib import Path

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest
from streamlit.util import calc_hash

from forecaster import suggestions
from forecaster.series import CATALOGUE, library
from forecaster.series.catalogue import SUGGESTED

APP = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"


@pytest.fixture
def app() -> AppTest:
    return AppTest.from_file(str(APP), default_timeout=30)


def visit(app: AppTest, path: str) -> AppTest:
    """Open a page by its address. AppTest has no public way to do this for pages in a menu."""
    app._page_hash = calc_hash(path)
    app.run()
    assert not app.exception
    return app


def few_observations() -> pd.DataFrame:
    """Two years of monthly figures for one count and one index."""
    months = pd.date_range("2025-01-01", periods=24, freq="MS")
    parts = [("medicaid_enrollment", ["PA", "OH"]), ("food_prices", ["northeast", "midwest"])]
    return pd.concat(
        pd.DataFrame({"series": series, "region": region, "period": months, "value": range(1, 25)})
        for series, regions in parts
        for region in regions
    )


@pytest.fixture
def figures(monkeypatch):
    """Serve the app a few series in place of the downloaded files."""
    table = few_observations().assign(loaded_at=pd.Timestamp("2026-12-28"))

    def read(path, *_, **__):
        return table

    st.cache_data.clear()
    monkeypatch.setattr("forecaster.series.medicaid.load", read)
    exists = Path.exists
    monkeypatch.setattr(
        Path,
        "exists",
        lambda path: path.name == "medicaid.csv" if path.parent.name == "data" else exists(path),
    )
    stat = Path.stat
    monkeypatch.setattr(
        Path,
        "stat",
        lambda path, **options: stat(APP if path.name == "medicaid.csv" else path, **options),
    )
    yield
    st.cache_data.clear()


PAGES = {
    "home": "Where things stand today",
    "overview": "SNAP and unemployment: how they have changed",
    "compare": "Compare public figures side by side",
    "map": "Public figures on a map",
    "stories": "Major events that may affect SNAP",
    "events": "Disasters, rule changes and other dated events",
    "event-checks": "Which kinds of events really change the figures?",
    "series-links": "Does one figure help forecast another?",
    "library": "All the public figures we collect",
    "assumptions": "Open questions behind the forecasts",
    "story-reviews": "Check the event timelines that AI wrote",
    "suggestions": "New public data that AI suggests adding",
    "forecasts": "Forecasts of public figures",
    "own-numbers": "Forecast your own numbers",
    "how-it-works": "How the forecasts are made",
}


@pytest.mark.parametrize("path", PAGES)
def test_every_page_opens_under_its_own_title(app, figures, path):
    visit(app, "" if path == "home" else path)

    assert app.title[0].value == PAGES[path]
    areas = [link.proto.label for link in app.sidebar.get("page_link")]
    assert areas == ["Home", "Learn", "Research", "Forecast"]


def test_the_pages_of_an_area_are_one_click_apart(app, figures):
    visit(app, "event-checks")

    links = [link.proto.label for link in app.main.get("page_link")]
    assert links[1:10] == [
        "Trends",
        "Compare",
        "Map",
        "Event timelines",
        "All events",
        "What affects what",
        "Data library",
        "Events",
        "Other figures",
    ]


def test_the_state_is_kept_in_the_address(app, figures):
    app.query_params["state"] = "OH"
    visit(app, "forecasts")
    assert app.selectbox(key="state").value == "OH"

    app.selectbox(key="state").set_value("PA").run()
    assert app.query_params["state"] == "PA"
    app.selectbox(key="state").set_value("US").run()
    assert "state" not in app.query_params


def test_the_library_lists_every_series(app, figures):
    visit(app, "library")

    assert app.title[0].value == PAGES["library"]
    table = app.dataframe[0].value
    assert len(table) == len(CATALOGUE) - len(SUGGESTED)
    assert table.loc["medicaid_enrollment", "Latest"] == pd.Timestamp("2026-12-01")


def test_an_approved_suggestion_joins_the_library(app, figures, monkeypatch, tmp_path):
    store = suggestions.FileStore(tmp_path / "source_approvals.csv")
    monkeypatch.setattr(
        suggestions.FileStore, "__init__", lambda self, _: setattr(self, "path", store.path)
    )
    visit(app, "suggestions")
    assert app.title[0].value == PAGES["suggestions"]

    app.button(key="yes_continued_claims").click().run()
    assert app.warning[0].value == "Type your name first."
    assert not store.path.exists()

    app.text_input(key="reviewer_continued_claims").set_value("Sam")
    app.button(key="yes_continued_claims").click().run()
    assert app.success[0].value.startswith("Approved")

    visit(app, "library")
    listed = set(app.dataframe[0].value.index)
    assert listed & set(SUGGESTED) == {"continued_claims"}


def test_an_update_drops_what_the_old_code_kept(app, monkeypatch):
    """A result kept from before could lack a column that the new code reads."""
    calls = []

    @st.cache_data
    def kept():
        return calls.append(1)

    monkeypatch.syspath_prepend(str(APP.parent))
    fresh = importlib.import_module("fresh")
    for changed, expected in ((False, 1), (True, 2)):
        kept()
        monkeypatch.setattr(fresh, "forget_changed_code", lambda _, changed=changed: changed)
        visit(app, "how-it-works")
        kept()
        assert len(calls) == expected


def test_the_library_can_be_searched(app, figures):
    visit(app, "library")
    app.text_input[0].set_value("food price").run()

    assert list(app.dataframe[0].value.index) == ["food_prices"]

    app.text_input[0].set_value("nothing like this").run()
    assert not app.exception
    assert app.info[0].value.startswith("Nothing matches")


def test_chosen_series_are_compared_and_stay_chosen(app, figures):
    app.session_state["compared"] = ["medicaid_enrollment", "food_prices", "rent_prices"]
    visit(app, "compare")

    assert app.multiselect[0].value == ["medicaid_enrollment", "food_prices", "rent_prices"]
    assert "no figures to show" in app.info[0].value
    assert "BLS.gov cannot vouch" in app.caption[-2].value
    assert "retrieved" in app.caption[-2].value

    app.multiselect[0].unselect("rent_prices").run()
    app.segmented_control(key="compare_view").set_value("Together, as % change").run()
    assert not app.exception
    assert app.subheader[0].value.startswith("Change since")

    visit(app, "library")
    ticked = app.dataframe[0].value["Compare"]
    assert set(ticked[ticked].index) == {"medicaid_enrollment", "food_prices"}


def test_compare_starts_with_a_suggested_set(app, figures):
    visit(app, "compare")
    first = app.multiselect[0].value
    assert first == ["snap_households", "medicaid_enrollment", "unemployment_rate", "food_prices"]
    assert app.pills(key="compare_set").value == "Need and its drivers"

    app.pills(key="compare_set").set_value("Cost of living").run()
    assert not app.exception
    assert "rent_prices" in app.multiselect[0].value

    app.multiselect[0].unselect("rent_prices").run()
    assert app.pills(key="compare_set").value is None


def test_an_emptied_comparison_stays_empty(app, figures):
    visit(app, "compare")
    app.multiselect[0].set_value([]).run()
    visit(app, "library")
    visit(app, "compare")

    assert app.multiselect[0].value == []
    assert app.info[0].value.startswith("Choose at least one set")


def test_suggested_sets_need_no_approval(monkeypatch):
    monkeypatch.syspath_prepend(str(APP.parent))
    sets = importlib.import_module("compare_view").SETS

    for ids, _ in sets.values():
        assert set(ids) <= set(CATALOGUE) - set(SUGGESTED)
        assert len(ids) <= library.MOST_COMPARED


def test_how_it_works_lists_what_the_forecast_uses(app):
    visit(app, "how-it-works")

    assert app.title[0].value == PAGES["how-it-works"]
    used = app.dataframe[-1].value.set_index("Data")["Used in forecasts?"]
    assert used["Households receiving SNAP"] == "Forecast target"
    assert used["Initial unemployment claims"] == "Forecast target"
    assert used["Personal income"] == "Forecast target"
    assert used["Rent prices"] == "Forecast target"
    assert used["Population at midyear"] == "Not yet"


def test_the_chosen_state_survives_a_visit_to_a_page_without_it(app, figures):
    visit(app, "compare")
    app.selectbox(key="state").set_value("PA").run()
    visit(app, "how-it-works")
    assert not app.selectbox
    visit(app, "compare")

    assert app.selectbox(key="state").value == "PA"


def stories_page():
    import os
    import sys
    from pathlib import Path

    import pandas as pd

    sys.path.insert(0, str(Path.cwd() / "app"))
    import stories_view
    import streamlit as st

    from forecaster.stories.store import FileStore

    months = pd.date_range("2018-01-01", "2024-12-01", freq="MS")
    snap = pd.DataFrame({"region": "PA", "month": months, "value": 100.0})
    ledger = pd.DataFrame({"incident": ["2020030901", "1"]})

    def read():
        stories_view.show("PA", snap, ledger)

    def review():
        stories_view.reviews(FileStore(Path(os.environ["TEST_APPROVALS"])), shown)

    shown = st.Page(read, title="Stories", url_path="read")
    st.navigation([st.Page(review, title="Reviews", default=True), shown]).run()


@pytest.fixture
def stories(tmp_path, monkeypatch) -> AppTest:
    monkeypatch.setenv("TEST_APPROVALS", str(tmp_path / "approvals.csv"))
    app = AppTest.from_function(stories_page, default_timeout=30).run()
    assert not app.exception
    return app


def reviews(app: AppTest) -> dict[str, str]:
    return app.dataframe[0].value.set_index("Event timeline")["Review"].to_dict()


def test_a_story_shows_its_phases_and_declarations(stories):
    visit(stories, "read")
    stories.selectbox[0].set_value("COVID-19").run()

    assert stories.query_params["story"] == "covid-19"
    assert stories.dataframe[0].value["Phase"].iloc[-1] == "Dormant"
    assert stories.caption[-1].value.startswith("1 FEMA declaration")


def test_a_replaced_date_says_so_in_its_story(stories):
    stories.query_params["story"] = "snap-law-2025"
    visit(stories, "read")

    table = stories.dataframe[1].value
    replaced = table[pd.to_datetime(table["Date"]) == "2027-10-01"]
    assert replaced["Status"].tolist() == ["Replaced, now 1 Oct 2029"]


def test_several_stories_can_be_approved_and_undone(stories):
    assert set(reviews(stories).values()) == {"Waiting for review"}

    stories.multiselect[0].set_value(["COVID-19", "2025 SNAP law"])
    stories.text_input[0].set_value("Sam")
    stories.button[0].click().run()

    assert not stories.exception
    assert stories.success[0].value.startswith("Approved")
    assert reviews(stories)["COVID-19"].startswith("Approved by Sam, ")
    assert reviews(stories)["2025 SNAP law"].startswith("Approved by Sam, ")
    assert reviews(stories)["Government shutdowns"] == "Waiting for review"

    stories.multiselect[0].set_value(["COVID-19"])
    stories.button[1].click().run()

    assert reviews(stories)["COVID-19"].startswith("Approval undone by Sam, ")
    assert reviews(stories)["2025 SNAP law"].startswith("Approved by Sam, ")


def test_an_approval_needs_a_name(stories):
    stories.multiselect[0].set_value(["COVID-19"])
    stories.button[0].click().run()

    assert "type your name" in stories.warning[-1].value
    assert reviews(stories)["COVID-19"] == "Waiting for review"


@pytest.mark.parametrize(
    ("reason", "shown"),
    [
        (
            "[INSUFFICIENT_PERMISSIONS] Insufficient privileges: secret detail",
            "not allowed to write",
        ),
        ("Connection lost: secret detail", "The app's log gives the reason"),
    ],
)
def test_a_failed_save_says_why_without_details(stories, monkeypatch, reason, shown):
    def refuse(*_):
        raise RuntimeError(reason)

    monkeypatch.setattr("forecaster.stories.store.FileStore.add", refuse)
    stories.multiselect(key="to_review").select("COVID-19")
    stories.text_input(key="reviewer").input("Sam")
    next(button for button in stories.button if button.label == "Approve").click().run()
    (error,) = stories.error
    assert shown in error.value
    assert "secret detail" not in error.value


def track_record():
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path.cwd() / "app"))
    import backtest_view

    from forecaster.targets import SNAP

    backtest_view.show("US", SNAP)


def test_track_record_compares_forecasts_with_and_without_stories():
    app = AppTest.from_function(track_record, default_timeout=30).run()

    assert not app.exception
    table = next(d.value for d in app.dataframe if "All since 2021" in d.value.index)
    assert {"Past growth", "Past growth, with events"} <= set(table.columns)


def test_event_checks_show_a_scorecard_and_who_decided(app):
    visit(app, "event-checks")

    [scorecard] = [one.value for one in app.markdown if "**Makes sense.**" in one.value]
    assert len(scorecard.splitlines()) == 8
    assert "Decided by Python, then AI." in scorecard


def test_series_links_show_every_link_and_the_law(app):
    visit(app, "series-links")

    [table] = [one.value for one in app.dataframe if "If known" in one.value]
    assert len(table) == 14
    assert "Waiting" in set(table["Result"])
    assert any("too little history to tell" in one.value for one in app.markdown)
