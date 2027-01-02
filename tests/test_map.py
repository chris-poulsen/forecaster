import sys
from pathlib import Path

import pandas as pd

from forecaster.series import CATALOGUE
from forecaster.states import STATES

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

import map_view  # noqa: E402


def figures(regions: list[str]) -> pd.DataFrame:
    rows = [
        (region, pd.Timestamp(period), value)
        for region in regions
        for period, value in (("2025-07-01", 100.0), ("2026-07-01", 110.0))
    ]
    return pd.DataFrame(rows, columns=["region", "period", "value"])


def test_a_change_is_in_percent_for_a_count_and_points_for_a_rate():
    data = figures(["PA", "OH"])
    households, latest = map_view.values(data, CATALOGUE["snap_households"], map_view.CHANGE)
    rate, _ = map_view.values(data, CATALOGUE["unemployment_rate"], map_view.CHANGE)
    assert latest == pd.Timestamp("2026-07-01")
    assert round(households["PA"], 1) == 10.0
    assert rate["PA"] == 10.0


def test_a_date_that_few_areas_have_is_not_used():
    data = figures(["PA", "OH", "NY", "NJ"])
    early = pd.DataFrame([("PA", pd.Timestamp("2026-08-01"), 5.0)], columns=data.columns)
    assert map_view.latest_period(pd.concat([data, early])) == pd.Timestamp("2026-07-01")


def test_areas_without_a_figure_are_drawn_empty_and_not_as_zero():
    found = pd.Series({"06037": 2.0})
    series = CATALOGUE["unemployment_rate"]
    empty, shown = map_view.chart(found, series, map_view.CHANGE, "CA", "light").data
    assert list(shown.locations) == ["06037"]
    assert len(empty.locations) == 57 and "06037" not in empty.locations
    assert shown.zmin == -shown.zmax


def test_every_state_and_its_counties_have_outlines():
    states = {f["id"] for f in map_view.shapes("US")["features"]}
    assert set(STATES) - states == {"GU", "VI"}
    assert len(map_view.shapes("CA")["features"]) == 58
    assert len(map_view.shapes("PR")["features"]) == 78
