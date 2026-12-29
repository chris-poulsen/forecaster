"""More than one forecast series. All figures here are synthetic."""

from datetime import UTC, date, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest
from test_scenarios import households

from forecaster import forecasts, scenarios, targets
from forecaster.forecasts import base
from forecaster.scenarios.scenario import effect
from forecaster.targets import SNAP, TARGETS, UNEMPLOYMENT

READ = datetime(2026, 12, 28, 12, tzinfo=UTC)
LIBRARY = {scenario.id: scenario for scenario in scenarios.load_all()}
PANDEMIC = LIBRARY["unemployment-pandemic"]


def observations(last: str = "2026-11-01", season: float = 0.0, shock: float = 2.0):
    """Unemployment of 4% in PA and 8% in OH, with ``shock`` times as much in the COVID months."""
    months = pd.date_range("1976-01-01", last, freq="MS")
    swing = 1 + season * np.sin(2 * np.pi * months.month / 12)
    raised = np.zeros(len(months), dtype=bool)
    for case in LIBRARY["unemployment-recession"].cases + PANDEMIC.cases:
        began = pd.Timestamp(case.began)
        raised |= (months > began) & (months <= began + pd.DateOffset(months=24))
    rows = []
    for region, rate, people in (("PA", 4.0, 960.0), ("OH", 8.0, 2760.0), ("PR", 50.0, 500.0)):
        values = rate * swing * np.where(raised, shock, 1.0)
        for series, value in (("unemployment_rate", values), ("employment", people)):
            table = pd.DataFrame({"region": region, "period": months, "value": value})
            rows.append(table.assign(series=series))
    return pd.concat(rows, ignore_index=True)


def rates(**settings) -> pd.DataFrame:
    return targets.history(observations(**settings), UNEMPLOYMENT)


def test_a_rate_is_combined_by_labor_force_and_leaves_out_territories():
    outcomes = rates(shock=1.0)

    together = targets.actual(outcomes, UNEMPLOYMENT, "US")

    # PA has 1,000 in its labor force and OH has 3,000.
    assert together.iloc[-1] == pytest.approx(7.0)
    assert targets.actual(outcomes, UNEMPLOYMENT, "PR").iloc[-1] == 50.0


def test_each_series_keeps_its_own_versions_and_wording(tmp_path):
    store = forecasts.FileStore(tmp_path)
    snap = pd.DataFrame(
        {"region": "PA", "month": pd.date_range("2025-01-01", "2026-09-01", freq="MS"), "value": 9}
    )

    base.update(store, snap, READ, "test")
    base.update(store, rates(), READ, "test", UNEMPLOYMENT)
    again = base.update(store, rates(), READ, "test", UNEMPLOYMENT)

    first, second = store.forecasts()
    assert again is None
    assert (first.series, second.series) == (SNAP.series, UNEMPLOYMENT.series)
    assert second.id == "F-0002"
    assert second.replaces is None
    assert second.description == "First saved version, with unemployment figures to November 2026."


def test_the_time_of_year_is_not_mistaken_for_an_effect():
    flat = rates(season=0.2, shock=1.0)

    curve = effect(PANDEMIC, flat, date(2026, 11, 1))

    assert curve["mid"].to_numpy() == pytest.approx(np.zeros(25), abs=1e-9)


def test_later_figures_do_not_change_a_rate_scenario():
    figures = rates(last="2028-11-01", season=0.2)
    changed = figures.copy()
    changed.loc[changed["month"] > "2026-11-01", "value"] *= 3

    for scenario in (s for s in LIBRARY.values() if s.series == UNEMPLOYMENT.series):
        pd.testing.assert_frame_equal(
            effect(scenario, figures, date(2026, 11, 1)),
            effect(scenario, changed, date(2026, 11, 1)),
        )


def test_every_scenario_belongs_to_a_forecast_series():
    assert {scenario.series for scenario in LIBRARY.values()} == set(TARGETS)


def two_series_page():
    import os
    import sys
    from pathlib import Path

    import pandas as pd

    sys.path.insert(0, str(Path.cwd() / "app"))
    import forecasts_view
    import scenarios_view
    import streamlit as st

    from forecaster.forecasts import FileStore

    folder = Path(os.environ["TEST_FORECASTS"])
    histories = {
        name: pd.read_csv(folder / f"{name}.csv", parse_dates=["month"])
        for name in ("snap_households", "unemployment_rate")
    }
    st.session_state.setdefault("series", list(histories))
    view = scenarios_view if os.environ["TEST_PAGE"] == "scenarios" else forecasts_view
    view.show("US", histories, FileStore(folder))


@pytest.fixture
def folder(tmp_path, monkeypatch) -> Path:
    import streamlit as st

    st.cache_data.clear()
    snap = households()
    store = forecasts.FileStore(tmp_path)
    for target, outcomes in ((SNAP, snap), (UNEMPLOYMENT, rates())):
        outcomes.to_csv(tmp_path / f"{target.series}.csv", index=False)
        base.update(store, outcomes, READ, "test", target)
    monkeypatch.setenv("TEST_FORECASTS", str(tmp_path))
    return tmp_path


def run(page: str, monkeypatch) -> AppTest:
    monkeypatch.setenv("TEST_PAGE", page)
    app = AppTest.from_function(two_series_page, default_timeout=30).run()
    assert not app.exception
    return app


def test_each_chosen_series_gets_a_card(folder, monkeypatch):
    app = run("forecasts", monkeypatch)

    assert [title.value for title in app.subheader] == [
        ":material/shopping_basket: SNAP households",
        ":material/work: Unemployment rate",
    ]


def test_scenarios_are_listed_for_every_chosen_series(folder, monkeypatch):
    app = run("scenarios", monkeypatch)

    listed = app.dataframe[0].value
    assert listed["Series"].value_counts().to_dict() == {
        "SNAP households": 3,
        "Unemployment rate": 2,
    }
