from datetime import date

import pandas as pd
import pytest

from forecaster import areas, own_data
from forecaster.series import validate, validate_local
from forecaster.states import STATES


def local(**changes) -> pd.DataFrame:
    row = {
        "series": "unemployment_rate",
        "level": "county",
        "region": "06037",
        "period": pd.Timestamp("2026-10-01"),
        "value": 5.0,
    }
    return pd.DataFrame([row | changes])


def test_a_code_says_what_kind_of_area_it_is():
    assert [areas.level_of(code) for code in ("west", "CA", "06037", "0644000")] == [
        "census region",
        "state",
        "county",
        "city",
    ]
    assert areas.state_of("06037") == "CA"
    assert areas.name_of("0644000") == "Los Angeles city, California"
    assert areas.name_of("06037") == "Los Angeles County, California"
    with pytest.raises(ValueError):
        areas.level_of("99999")


def test_every_state_has_counties_and_names_within_a_state_differ():
    for state in STATES:
        found = areas.within(state)
        assert found or state in ("GU", "VI"), state
        counties = [name for code, name in found.items() if len(code) == 5]
        cities = [name for code, name in found.items() if len(code) == 7]
        assert len(set(counties)) == len(counties) and len(set(cities)) == len(cities), state


def test_connecticut_has_both_counties_and_planning_regions():
    names = areas.within("CT").values()
    assert "Hartford County" in names and "Capitol Planning Region" in names


def test_local_figures_need_a_matching_level_and_stay_out_of_the_state_table():
    assert len(validate_local(local())) == 1
    for wrong in ({"level": "city"}, {"region": "CA", "level": "state"}, {"region": "00000"}):
        with pytest.raises(ValueError):
            validate_local(local(**wrong))
    with pytest.raises(ValueError):
        validate(local().drop(columns="level"))


def test_a_saved_forecast_keeps_its_area():
    today = date(2027, 1, 1)
    table = own_data.example(today)
    figures = own_data.check(table, "Week starting", "Meal sign-ups", own_data.TOTAL, today)
    version = own_data.forecast(figures, 13, today)
    plan = own_data.Plan("Meals", (version,), "06037")
    assert own_data.from_file(own_data.to_file(plan).encode()).area == "06037"
    assert own_data.replan(plan, (), today).area == "06037"
    older = own_data.Plan("Meals", (version,))
    assert '"area"' not in own_data.to_file(older)
    with pytest.raises(own_data.Problem):
        own_data.from_file(own_data.to_file(plan).replace('"06037"', '"nowhere"').encode())
