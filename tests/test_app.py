"""Runs the app's pages without the network or Databricks."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest
from streamlit.util import calc_hash

from forecaster.series import CATALOGUE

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


def test_the_menu_lists_every_page(app):
    visit(app, "how-it-works")

    links = [link.proto.label for link in app.sidebar.get("page_link")]
    assert links == [
        "Overview",
        "Stories",
        "Events",
        "Data",
        "Forecasts",
        "Scenarios",
        "Versions",
        "Track record",
        "How it works",
    ]


def test_data_lists_every_series(app):
    visit(app, "data")

    assert app.title[0].value == "Data"
    assert len(app.dataframe[0].value) == len(CATALOGUE)


def test_how_it_works_lists_what_the_forecast_uses(app):
    visit(app, "how-it-works")

    assert app.title[0].value == "How it works"
    used = app.dataframe[0].value.set_index("Data")["Used in forecasts?"]
    assert used["Households receiving SNAP"] == "Forecast target"
    assert used["Initial unemployment claims"] == "Being tested"
    assert used["Rent prices"] == "Not yet"


def test_the_chosen_state_survives_a_visit_to_a_page_without_it(app):
    visit(app, "track-record")
    assert app.title[0].value == "All states"
    app.sidebar.selectbox[0].set_value("PA").run()
    visit(app, "how-it-works")
    assert not app.sidebar.selectbox
    visit(app, "track-record")

    assert app.title[0].value == "Pennsylvania"


def stories_page():
    import os
    import sys
    from pathlib import Path

    import pandas as pd

    sys.path.insert(0, str(Path.cwd() / "app"))
    import stories_view

    from forecaster.stories.store import FileStore

    months = pd.date_range("2018-01-01", "2024-12-01", freq="MS")
    snap = pd.DataFrame({"region": "PA", "month": months, "value": 100.0})
    ledger = pd.DataFrame({"incident": ["2020030901", "1"]})
    stories_view.show("PA", snap, ledger, FileStore(Path(os.environ["TEST_APPROVALS"])))


@pytest.fixture
def stories(tmp_path, monkeypatch) -> AppTest:
    monkeypatch.setenv("TEST_APPROVALS", str(tmp_path / "approvals.csv"))
    app = AppTest.from_function(stories_page, default_timeout=30).run()
    assert not app.exception
    return app


def reviews(app: AppTest) -> dict[str, str]:
    return app.dataframe[0].value.set_index("Story")["Review"].to_dict()


def test_a_story_shows_its_phases_and_declarations(stories):
    stories.selectbox[0].set_value("COVID-19").run()

    assert stories.dataframe[1].value["Phase"].iloc[-1] == "Dormant"
    assert stories.caption[-1].value.startswith("1 FEMA declaration")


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


def test_track_record_compares_forecasts_with_and_without_stories(app):
    visit(app, "track-record")

    assert not app.exception
    table = next(d.value for d in app.dataframe if "All since 2021" in d.value.index)
    assert {"Past growth", "Past growth, with stories"} <= set(table.columns)
