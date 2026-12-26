"""Runs the app's Forecast pages, which need neither the network nor Databricks."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"


@pytest.fixture
def app(monkeypatch) -> AppTest:
    # The app opens on Analyze, which would read the data. Start on Forecast instead.
    test = AppTest.from_file(str(APP), default_timeout=30)
    test.session_state["mode"] = "Forecast"
    return test


def test_past_results_is_the_first_forecast_page(app):
    app.run()

    assert not app.exception
    assert app.title[0].value == "All states"


def test_how_it_works_lists_what_the_forecast_uses(app):
    app.session_state["forecast_page"] = "How it works"
    app.run()

    assert not app.exception
    assert app.title[0].value == "How it works"
    used = app.dataframe[0].value.set_index("Data")["Used in forecasts?"]
    assert used["Households receiving SNAP"] == "Forecast target"
    assert used["Initial unemployment claims"] == "Being tested"
    assert used["Rent prices"] == "Not yet"


def test_the_chosen_state_survives_a_visit_to_how_it_works(app):
    app.session_state["state"] = "PA"
    app.run()
    app.session_state["forecast_page"] = "How it works"
    app.run()
    app.session_state["forecast_page"] = "Past results"
    app.run()

    assert app.title[0].value == "Pennsylvania"
