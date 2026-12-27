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
    assert links == ["Overview", "Stories", "Events", "Data", "Track record", "How it works"]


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


def test_stories_are_shown_as_unapproved_drafts():
    def page():
        import sys
        from pathlib import Path

        import pandas as pd

        sys.path.insert(0, str(Path.cwd() / "app"))
        import stories_view

        months = pd.date_range("2019-01-01", "2024-12-01", freq="MS")
        snap = pd.DataFrame({"region": "PA", "month": months, "value": 100.0})
        ledger = pd.DataFrame({"incident": ["2020030901", "1"]})
        stories_view.show("PA", snap, ledger)

    app = AppTest.from_function(page, default_timeout=30).run()

    assert not app.exception
    assert "Nobody has approved them" in app.warning[0].value
    app.selectbox[0].set_value("COVID-19").run()
    assert app.dataframe[0].value["Phase"].iloc[-1] == "Dormant"
    assert app.caption[-1].value.startswith("1 FEMA declaration")
