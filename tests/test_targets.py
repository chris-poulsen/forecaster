"""More than one forecast series. All figures here are synthetic."""

import json
from datetime import UTC, date, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest
from streamlit.util import calc_hash
from test_scenarios import households

from forecaster import forecasts, scenarios, targets
from forecaster.forecasts import base
from forecaster.scenarios.scenario import effect
from forecaster.series import CATALOGUE
from forecaster.series.catalogue import SUGGESTED
from forecaster.targets import CLAIMS, INCOME, SNAP, TARGETS, UNEMPLOYMENT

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
    assert {scenario.series for scenario in LIBRARY.values()} == {SNAP.series, UNEMPLOYMENT.series}


def test_every_series_is_forecast_except_yearly_ones_and_rules():
    left_out = set(CATALOGUE) - set(TARGETS)

    assert left_out == {"population", "people_in_poverty", "poverty_rate", "snap_time_limit_waiver"}
    for target in TARGETS.values():
        assert target.forecast_type and target.assumes and target.noun


PRICES = TARGETS["food_prices"]


def prices() -> pd.DataFrame:
    months = pd.date_range("2010-01-01", "2026-11-01", freq="MS")
    levels = {"northeast": 100.0, "midwest": 200.0, "south": 300.0, "west": 400.0}
    return pd.concat(
        pd.DataFrame({"region": region, "month": months, "value": level})
        for region, level in levels.items()
    )


def test_a_price_is_averaged_and_a_state_gets_its_region(tmp_path):
    store = forecasts.FileStore(tmp_path)
    saved = base.update(store, prices(), READ, "test", PRICES)
    values = store.values(store.cases(saved.ref)[0].ref)

    assert targets.actual(prices(), PRICES, "US").iloc[-1] == 250
    assert targets.combine(values, PRICES, "US").iloc[-1] == pytest.approx(250)
    assert targets.actual(prices(), PRICES, "PA").iloc[-1] == 100
    assert targets.combine(values, PRICES, "PA").iloc[-1] == pytest.approx(100)
    # Territories are in no census region.
    assert targets.combine(values, PRICES, "PR").empty
    assert PRICES.format(251.26) == "251.3"


def steady(target, last: str) -> pd.DataFrame:
    """Two states that grow 1% each period and swing through the year."""
    step = {"week": "W-MON", "quarter": "QS"}[target.frequency]
    periods = pd.date_range(end=last, periods=12 * target.per_year, freq=step)
    values = 100 * 1.01 ** np.arange(len(periods))
    values *= 1 + 0.1 * np.sin(2 * np.pi * np.arange(len(periods)) / target.per_year)
    parts = [pd.DataFrame({"region": region, "month": periods}) for region in ("PA", "OH")]
    return pd.concat(part.assign(value=values) for part in parts)


@pytest.mark.parametrize(
    ("target", "last", "first_ahead", "named"),
    [
        (CLAIMS, "2026-12-14", "2026-12-21", "the week of 14 December 2026"),
        (INCOME, "2026-07-01", "2026-10-01", "July to September 2026"),
    ],
)
def test_weekly_and_quarterly_series_are_saved(tmp_path, target, last, first_ahead, named):
    store = forecasts.FileStore(tmp_path)

    saved = base.update(store, steady(target, last), READ, "test", target)

    values = store.values(store.cases(saved.ref)[0].ref)
    assert values["month"].min() == pd.Timestamp(first_ahead)
    assert values["month"].nunique() == target.ahead
    assert saved.data_to == date.fromisoformat(last)
    assert saved.description == f"First saved version, with {target.figures} to {named}."
    assert base.update(store, steady(target, last), READ, "test", target) is None


@pytest.mark.parametrize(
    ("target", "last", "unfinished"),
    [(CLAIMS, "2026-12-14", "2026-12-28"), (INCOME, "2026-07-01", "2026-10-01")],
)
def test_a_period_still_under_way_does_not_change_the_forecast(target, last, unfinished):
    figures = steady(target, last)
    later = figures.groupby("region").tail(1).assign(month=pd.Timestamp(unfinished), value=1e9)

    with_later = base.forecast(pd.concat([figures, later]), READ, target)

    pd.testing.assert_frame_equal(with_later.values, base.forecast(figures, READ, target).values)


def test_money_is_written_in_words():
    assert INCOME.format(26_123_456_789) == "$26.1 trillion"
    assert INCOME.format(812_345_000) == "$812 billion"


def workspace():
    import os
    import sys
    from pathlib import Path

    import pandas as pd

    sys.path.insert(0, str(Path.cwd() / "app"))
    import streamlit as st
    import workflow_view
    import workspace_view

    from forecaster import assumptions
    from forecaster.forecasts import FileStore
    from forecaster.series.catalogue import SUGGESTED
    from forecaster.targets import TARGETS

    folder = Path(os.environ["TEST_FORECASTS"])
    histories = {
        path.stem: pd.read_csv(path, parse_dates=["month"])
        for path in folder.glob("*.csv")
        if path.stem in TARGETS
    }
    state = os.environ.get("TEST_STATE", "US")
    store = FileStore(folder)
    listed = st.Page(
        lambda: workspace_view.show_list(state, histories, store, one, frozenset(SUGGESTED)),
        title="All",
        default=True,
    )
    one = st.Page(
        lambda: workflow_view.show(
            state, histories, store, assumptions.FileStore(folder / "assumptions"), listed
        ),
        title="One",
        url_path="one",
    )
    st.navigation([listed, one], position="hidden").run()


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


def visit(path: str = "", **address) -> AppTest:
    app = AppTest.from_function(workspace, default_timeout=30)
    app._page_hash = calc_hash(path)
    for name, value in address.items():
        app.query_params[name] = value
    app.run()
    assert not app.exception
    return app


def show(app: AppTest, part: str) -> AppTest:
    """Choose a step of a forecast's page, or what lies behind it."""
    next(button for button in app.button if button.label == part).click().run()
    assert not app.exception
    return app


def test_every_forecast_is_listed_with_what_waits_for_an_answer(folder):
    app = visit()

    assert [title.value for title in app.subheader][:4] == [
        ":material/shopping_basket: SNAP households",
        ":material/work: Unemployment rate",
        ":material/assignment: Unemployment claims",
        ":material/payments: Personal income",
    ]
    # Nobody has approved the suggested series here, so they are not listed.
    assert len(app.subheader) == len(set(TARGETS) - set(SUGGESTED))
    texts = [text.value for text in app.markdown]
    assert any("**F-0001**" in text and "4 what-if scenarios" in text for text in texts)
    assert any("**F-0002**" in text and "2 what-if scenarios" in text for text in texts)


@pytest.mark.parametrize("query", ["unemployment rate", "f-0002"])
def test_a_forecast_is_found_by_name_or_id(folder, query):
    app = visit()
    app.text_input[0].set_value(query).run()

    assert [title.value for title in app.subheader] == [":material/work: Unemployment rate"]


def test_the_address_opens_one_forecast_with_all_its_parts(folder):
    app = visit("one", series="unemployment_rate")

    assert any("Saved as F-0002" in text.value for text in app.caption)
    show(app, "4. Try what-ifs")
    assert len(app.radio[0].options) == 2
    assert app.query_params["step"] == "what-ifs"
    # Every what-if is on the chart at once, in a color of its own, with its chance beside it.
    figure = json.loads(app.get("plotly_chart")[0].proto.spec)
    drawn = [one["line"] for one in figure["data"] if "chance: " in one.get("name", "")]
    assert len({line["color"] for line in drawn}) == len(drawn) == 2
    assert sorted(line["width"] for line in drawn) == [2, 4]
    assert sum("% chance" in note["text"] for note in figure["layout"]["annotations"]) == 2
    show(app, "Track record")
    assert any("average error of past forecasts" in title.value for title in app.subheader)
    show(app, "Versions")
    assert app.dataframe[0].value["ID"].tolist() == ["F-0002"]


def test_a_version_with_the_old_fault_warns_about_its_second_year(folder):
    versions = folder / "forecast_versions.csv"
    table = pd.read_csv(versions)
    versions.write_text(table.assign(method="last-year-v1").to_csv(index=False))

    app = visit("one", series="unemployment_rate")

    assert any("second year starts from the wrong level" in one.value for one in app.warning)


def test_a_regional_price_has_a_page_for_a_state(folder, monkeypatch):
    prices().to_csv(folder / "food_prices.csv", index=False)
    base.update(forecasts.FileStore(folder), prices(), READ, "test", PRICES)
    monkeypatch.setenv("TEST_STATE", "PA")

    app = visit("one", series="food_prices")

    assert "Northeast" in app.caption[0].value
    assert any("Saved as F-0003" in text.value for text in app.caption)
    assert "state by state yet" in show(app, "Track record").info[0].value
    app = visit()
    app.text_input[0].set_value("prices").run()
    assert len(app.subheader) == 3
    assert "Northeast" in " ".join(text.value for text in app.caption)


@pytest.mark.parametrize("address", [{}, {"series": "no_such_series"}])
def test_an_unknown_forecast_points_to_the_list(folder, address):
    assert "Choose a forecast" in visit("one", **address).info[0].value


def test_a_forecast_not_saved_yet_still_has_a_card_and_a_page(folder):
    for file in folder.glob("forecast_*.csv"):
        file.unlink()

    assert [text.value for text in visit().markdown].count("No forecast saved yet.") == len(
        set(TARGETS) - set(SUGGESTED)
    )
    app = visit("one", series="snap_households")
    assert "No forecast of the households" in app.info[0].value
    assert any(
        "average error of past forecasts" in title.value
        for title in show(app, "Track record").subheader
    )
