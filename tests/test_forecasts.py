import sqlite3
from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from forecaster import forecasts, warehouse
from forecaster.forecasts import base, store

READ = datetime(2026, 12, 28, 12, tzinfo=UTC)


class SQLite:
    """Runs the table store's statements for real. SQLite has no dates or identity columns."""

    def __init__(self, path: Path):
        self.db = sqlite3.connect(path)
        for create in store.CREATE:
            create = create.replace(
                "BIGINT GENERATED ALWAYS AS IDENTITY", "INTEGER PRIMARY KEY AUTOINCREMENT"
            )
            self.db.execute(create.format(schema="main"))
        self.parameters: list[int] = []

    def __enter__(self):
        return self

    def __exit__(self, *error):
        self.db.commit()

    def cursor(self):
        outer, cursor = self, self.db.cursor()

        class Cursor:
            def __enter__(self):
                return self

            def __exit__(self, *error):
                cursor.close()

            def execute(self, statement, given=None):
                given = given or {}
                outer.parameters.append(len(given))
                cursor.execute(
                    statement,
                    {k: v.isoformat() if isinstance(v, date) else v for k, v in given.items()},
                )

            def fetchall(self):
                return cursor.fetchall()

        return Cursor()


@pytest.fixture(params=["files", "tables"])
def saved(request, tmp_path):
    if request.param == "files":
        return forecasts.FileStore(tmp_path)
    database = SQLite(tmp_path / "forecasts.db")
    return forecasts.TableStore(lambda: database, "main")


def households(last: str = "2026-09-01", pa: float = 100.0) -> pd.DataFrame:
    months = pd.date_range("2025-01-01", last, freq="MS")
    return pd.concat(
        pd.DataFrame({"region": region, "month": months, "value": value})
        for region, value in (("PA", pa), ("OH", 50.0))
    )


def scaled(store_, number: int, factor: float) -> pd.DataFrame:
    forecast = forecasts.find(store_, number)
    (case,) = [c for c in store_.cases(forecast.ref) if c.kind == "base"]
    values = store_.values(case.ref)
    return values.assign(mid=values["mid"] * factor, low=None, high=None)


def scenario(store_, number: int, factor: float) -> forecasts.Case:
    return forecasts.add_scenario(
        store_,
        number,
        scaled(store_, number, factor),
        title="Made up",
        description="A made-up scenario.",
        made_by="test",
    )


def test_the_base_case_repeats_the_latest_figure_for_two_years(saved):
    forecast = base.update(saved, households(), READ, "test")

    assert forecast.id == "F-0001"
    (read,) = saved.forecasts()
    assert read == forecast
    (case,) = saved.cases(read.ref)
    assert case.label == "Base"
    values = saved.values(case.ref)
    assert len(values) == 48
    assert values["month"].min() == pd.Timestamp("2026-10-01")
    assert values["month"].max() == pd.Timestamp("2028-09-01")
    assert set(values.loc[values["region"] == "PA", "mid"]) == {100.0}
    # Figures that never moved leave no misses, so the range has no width.
    assert (values["low"] == values["mid"]).all() and (values["high"] == values["mid"]).all()


def test_a_new_number_only_when_the_figures_change_the_forecast(saved):
    base.update(saved, households(), READ, "test")

    assert base.update(saved, households(), READ, "test") is None
    newer = base.update(saved, households("2026-10-01"), READ, "test")
    revised = base.update(saved, households("2026-10-01", pa=101.0), READ, "test")
    stale = base.update(saved, households("2026-08-01"), READ, "test")

    assert (newer.id, newer.replaces) == ("F-0002", 1)
    assert (revised.id, revised.replaces) == ("F-0003", 2)
    assert stale is None


def test_figures_for_months_not_yet_ended_change_nothing():
    later = households("2027-06-01")
    later.loc[later["month"] >= "2026-12-01", "value"] = 999.0

    expected = base.forecast(households("2026-11-01"), READ).values

    pd.testing.assert_frame_equal(base.forecast(later, READ).values, expected)


def test_a_version_with_the_old_fault_is_replaced_and_says_why(saved, monkeypatch):
    """The old method restarted its second year from the first year's level."""
    months = pd.date_range("2010-01-01", "2026-11-01", freq="MS")
    values = 100 * 1.003 ** pd.RangeIndex(len(months)).to_numpy()
    growing = pd.DataFrame({"region": "PA", "month": months, "value": values})
    new = base.update(saved, growing, READ, "test")
    assert new.method == "last-year-v2"
    old = replace(new, method="last-year-v1")
    monkeypatch.setattr(saved, "forecasts", lambda: [old])
    values = saved.values(saved.cases(new.ref)[0].ref)
    monkeypatch.setattr(saved, "values", lambda ref: values.assign(mid=values["mid"] * 0.99))

    assert "We fixed a fault" in base.update(saved, growing, READ, "test").description


def test_a_state_that_stopped_reporting_is_left_out():
    figures = households()
    figures = figures[(figures["region"] == "PA") | (figures["month"] < "2026-01-01")]

    assert set(base.forecast(figures, READ).values["region"]) == {"PA"}


def test_scenarios_are_labelled_by_whether_they_are_higher_or_lower(saved):
    base.update(saved, households(), READ, "test")

    labels = [scenario(saved, 1, factor).label for factor in (1.1, 0.9, 1.2, 0.8)]

    assert labels == ["U1", "D1", "U2", "D2"]
    ref = saved.forecasts()[0].ref
    assert sorted(case.label for case in saved.cases(ref)) == ["Base", "D1", "D2", "U1", "U2"]


def test_the_total_decides_for_a_scenario_that_crosses_the_base_case(saved):
    base.update(saved, households(), READ, "test")
    values = scaled(saved, 1, 1.0)
    values.loc[values["month"] < "2027-01-01", "mid"] *= 0.9
    values.loc[values["month"] >= "2027-01-01", "mid"] *= 1.1

    case = forecasts.add_scenario(
        saved, 1, values, title="Dip", description="Falls, then rises.", made_by="test"
    )

    assert case.label == "U1"


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda v: v, "same total"),
        (lambda v: v[v["region"] == "PA"], "same areas and months"),
        (lambda v: v.assign(mid=-1.0), "not negative"),
        (lambda v: v.assign(mid=v["mid"] * 2, low=v["mid"] * 3), "range must contain"),
    ],
)
def test_a_scenario_that_cannot_be_compared_is_refused(saved, change, message):
    base.update(saved, households(), READ, "test")

    with pytest.raises(ValueError, match=message):
        forecasts.add_scenario(
            saved, 1, change(scaled(saved, 1, 1.0)), title="t", description="d", made_by="test"
        )

    assert len(saved.cases(saved.forecasts()[0].ref)) == 1


def test_a_case_needs_a_description_and_a_known_forecast(saved):
    base.update(saved, households(), READ, "test")

    with pytest.raises(ValueError, match="description"):
        forecasts.add_scenario(
            saved, 1, scaled(saved, 1, 1.1), title="t", description=" ", made_by="test"
        )
    with pytest.raises(ValueError, match="F-0009"):
        forecasts.add_scenario(
            saved, 9, scaled(saved, 1, 1.1), title="t", description="d", made_by="test"
        )


def test_a_half_saved_forecast_is_not_listed(saved, monkeypatch):
    def fail(*_):
        raise RuntimeError("lost the connection")

    monkeypatch.setattr(saved, "add_forecast", fail)

    with pytest.raises(RuntimeError):
        base.update(saved, households(), READ, "test")

    assert saved.forecasts() == []


def test_large_saves_stay_within_the_parameter_limit(tmp_path):
    database = SQLite(tmp_path / "forecasts.db")
    saved = forecasts.TableStore(lambda: database, "main")

    base.update(saved, households(), READ, "test")

    assert max(database.parameters) <= 255


def test_the_load_creates_the_forecast_tables():
    class Cursor:
        statements: list[str] = []

        def execute(self, statement):
            self.statements.append(statement)

        def fetchall(self):
            return []

    warehouse.load(Cursor(), [])

    for name in ("forecast_versions", "forecast_cases", "forecast_values", "scenario_answers"):
        assert any(f"workspace.forecaster.{name} " in s for s in Cursor.statements)


def forecast_page():
    import os
    import sys
    from pathlib import Path

    import pandas as pd

    sys.path.insert(0, str(Path.cwd() / "app"))
    import streamlit as st
    import versions_view
    import workflow_view

    from forecaster import assumptions
    from forecaster.forecasts import FileStore

    months = pd.date_range("2025-01-01", "2026-09-01", freq="MS")
    snap = pd.DataFrame({"region": "PA", "month": months, "value": 100.0})
    store = FileStore(Path(os.environ["TEST_FORECASTS"]))
    if os.environ["TEST_PART"] == "versions":
        versions_view.show(store, store.forecasts())
    else:
        st.query_params["series"] = "snap_households"
        st.query_params["step"] = "use"
        decisions = assumptions.FileStore(Path(os.environ["TEST_FORECASTS"]))
        workflow_view.show("PA", {"snap_households": snap}, store, decisions, None)


def page(folder: Path, monkeypatch, part: str = "forecast") -> AppTest:
    import streamlit as st

    st.cache_data.clear()
    monkeypatch.setenv("TEST_FORECASTS", str(folder))
    monkeypatch.setenv("TEST_PART", part)
    app = AppTest.from_function(forecast_page, default_timeout=30).run()
    assert not app.exception
    return app


def test_the_page_lists_ids_and_keeps_scenarios_off_until_chosen(tmp_path, monkeypatch):
    saved = forecasts.FileStore(tmp_path)
    base.update(saved, households("2026-08-01"), READ, "test")
    base.update(saved, households(), READ, "test")
    scenario(saved, 2, 1.1)

    app = page(tmp_path, monkeypatch)

    assert app.multiselect[0].value == []
    cases = [text.value for text in app.markdown if text.value.startswith("**F-")]
    assert cases[0].startswith("**F-0002 Base** · Main forecast  \n**No change.**")
    assert cases[1].startswith(
        "**F-0002 U1** · Upside · chance not yet researched · 10.0% higher than the "
        "main forecast on average"
    )
    app.multiselect[0].select("U1").run()
    assert not app.exception


def test_each_version_says_why_it_was_saved_and_who_ran_it(saved):
    base.update(saved, households("2026-08-01"), READ, "Sam")
    base.update(saved, households(), READ, "Alex")
    base.update(saved, households(pa=101.0), READ, "Alex")

    versions = saved.forecasts()

    assert [v.run_by for v in versions] == ["Sam", "Alex", "Alex"]
    assert [v.description for v in versions] == [
        "First saved version, with SNAP figures to August 2026.",
        "New SNAP figures to September 2026.",
        "Revised SNAP figures to September 2026.",
    ]
    assert {v.forecast_type for v in versions} == {"SNAP households, monthly"}
    assert len(saved.cases()) == 3


def test_versions_are_listed_and_searched(tmp_path, monkeypatch):
    saved = forecasts.FileStore(tmp_path)
    base.update(saved, households("2026-08-01"), READ, "Sam")
    base.update(saved, households(), READ, "Alex")
    scenario(saved, 2, 1.1)

    app = page(tmp_path, monkeypatch, "versions")

    table = app.dataframe[0].value
    assert table["ID"].tolist() == ["F-0002", "F-0001"]
    assert table["Status"].tolist() == ["Latest", "Replaced by F-0002"]
    assert table["Cases"].tolist() == ["Base, U1", "Base"]
    app.text_input[0].set_value("sam").run()
    assert app.dataframe[0].value["ID"].tolist() == ["F-0001"]


@pytest.mark.parametrize(
    ("event", "actor", "expected"),
    [
        ("schedule", "someone", "Weekly load (automatic)"),
        ("workflow_dispatch", "someone", "someone"),
        ("", "", "Weekly load, run by hand"),
    ],
)
def test_the_load_records_who_started_it(monkeypatch, event, actor, expected):
    monkeypatch.setenv("GITHUB_EVENT_NAME", event)
    monkeypatch.setenv("GITHUB_ACTOR", actor)

    assert warehouse.run_by() == expected
