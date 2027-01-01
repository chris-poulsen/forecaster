"""Checks that the guided tour still matches the app.

These cannot tell whether a stop's words are still true, or how it looks. Reread a stop, and look
at it, when you change the page it is on.
"""

import ast
import sys
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest
from streamlit.util import calc_hash

from forecaster import dashboard, forecasts
from forecaster.forecasts import base
from forecaster.states import STATES
from forecaster.targets import SNAP

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

import export_tour  # noqa: E402
import tour  # noqa: E402

APP = ROOT / "app" / "streamlit_app.py"


def menu() -> set[str]:
    """Return the address of every page, read from the app's menu without running it."""
    tree = ast.parse(APP.read_text(encoding="utf-8"))
    return {
        node.args[1].value
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "Page"
    }


def keys(app: AppTest) -> set[str]:
    """Return the keys of every container and control that was drawn."""
    found, waiting = set(), [app._tree]
    while waiting:
        node = waiting.pop()
        identity = getattr(getattr(node, "proto", None), "id", "")
        if isinstance(identity, str) and identity.startswith("$$ID-"):
            found.add(identity.split("-", 2)[2])
        waiting += list(getattr(node, "children", {}).values())
    return found


def test_every_page_is_a_stop_or_is_left_out_on_purpose():
    stops = {stop.page for stop in tour.STOPS}

    assert stops | set(tour.SKIPPED) == menu()
    assert not stops & set(tour.SKIPPED)
    assert len(tour.BY_NAME) == len(tour.STOPS)


def test_the_text_version_matches():
    assert export_tour.OUT.read_text(encoding="utf-8") == export_tour.written(), (
        "Run `python app/export_tour.py`"
    )


@pytest.fixture
def app(monkeypatch, tmp_path):
    """Run the app on synthetic figures, with a saved SNAP forecast."""
    months = pd.date_range("1990-01-01", "2026-09-01", freq="MS")
    snap = pd.concat(
        pd.DataFrame({"region": state, "month": months, "value": 100_000.0 + range_ * 10})
        for state in STATES
        for range_ in [pd.Series(range(len(months)))]
    )
    weeks = pd.date_range("2023-01-02", periods=150, freq="W-MON")
    claims = pd.DataFrame({"region": "PA", "week": weeks, "value": 1000.0})
    monkeypatch.setattr("forecaster.outcomes.snap.load", lambda _: snap.copy())
    monkeypatch.setattr("forecaster.outcomes.claims.load", lambda _: claims.copy())

    read_csv, exists = pd.read_csv, Path.exists

    one = dict.fromkeys(dashboard.DECLARATION_COLUMNS, "1") | {
        "state": "PA",
        "declarationType": "DR",
        "declarationDate": "2026-01-02",
        "incidentType": "Flood",
        "incidentBeginDate": "2026-01-01",
        "designatedArea": "Statewide",
        "declarationTitle": "A made-up flood",
    }

    def declarations(path, *args, **options):
        if Path(str(path)).name == "fema_declarations.csv":
            return pd.DataFrame([one])
        return read_csv(path, *args, **options)

    monkeypatch.setattr(pd, "read_csv", declarations)
    medicaid = pd.DataFrame(
        {"series": "medicaid_enrollment", "region": "PA", "period": months, "value": 1.0}
    )
    monkeypatch.setattr("forecaster.series.medicaid.load", lambda _: medicaid.copy())
    # Of the files that may have been downloaded on this computer, only that one is looked for,
    # and it does not have to be there.
    data, stat = ROOT / "data", Path.stat
    monkeypatch.setattr(
        Path,
        "exists",
        lambda p: p.name == "medicaid.csv" if p.parent == data else exists(p),
    )
    monkeypatch.setattr(
        Path,
        "stat",
        lambda p, **options: stat(APP if p == data / "medicaid.csv" else p, **options),
    )

    store = forecasts.FileStore(tmp_path)
    base.update(store, snap, datetime(2026, 12, 1, tzinfo=UTC), "test", SNAP)
    monkeypatch.setattr(
        forecasts.store.FileStore, "__init__", lambda self, _: self.__dict__.update(store.__dict__)
    )
    st.cache_data.clear()
    yield AppTest.from_file(str(APP), default_timeout=60)
    st.cache_data.clear()


def visit(app: AppTest, page: str) -> AppTest:
    app._page_hash = calc_hash("" if page == "home" else page)
    app.run()
    assert not app.exception
    return app


@pytest.mark.parametrize("stop", tour.STOPS, ids=lambda stop: stop.name)
def test_every_stop_finds_what_it_points_at(app, stop):
    for name, value in stop.params.items():
        app.query_params[name] = value
    app.query_params[tour.PARAMETER] = stop.name

    found = keys(visit(app, stop.page))

    assert stop.outline in found
    assert not stop.control or stop.control in found
    assert f"**{stop.title}**" in [one.value for one in app.markdown]


def test_the_button_starts_the_tour_and_next_moves_on(app):
    visit(app, "home").button(key="tour_start").click().run()

    assert app.title[0].value == "Where things stand today"
    assert app.query_params[tour.PARAMETER] in (["home"], "home")

    app.button(key="tour_next").click().run()
    assert app.title[0].value == "Major events that may affect SNAP"

    app.button(key="tour_back").click().run()
    assert app.title[0].value == "Where things stand today"

    app.button(key="tour_end").click().run()
    assert tour.PARAMETER not in app.query_params
    assert "tour_card" not in keys(app)
    assert not app.exception
