from datetime import date

import pandas as pd
import pytest

from forecaster.events import fema


def row(incident, state, kind, declared, incident_type, began, place, area="Some County"):
    values = [incident, state, kind, declared, incident_type, began, place, area]
    names = [
        "incidentId",
        "state",
        "declarationType",
        "declarationDate",
        "incidentType",
        "incidentBeginDate",
        "placeCode",
        "designatedArea",
    ]
    return dict(zip(names, values, strict=True))


def table(*rows) -> pd.DataFrame:
    return pd.DataFrame(list(rows))


EM = row("1", "FL", "EM", "2020-09-01T00:00:00.000Z", "Hurricane", "2020-08-30", "99001")
DR = row("1", "FL", "DR", "2020-10-15T00:00:00.000Z", "Severe Storm", "2020-09-01", "99001")
DR2 = row("1", "FL", "DR", "2020-10-15T00:00:00.000Z", "Severe Storm", "2020-09-01", "99003")


def test_counties_and_declarations_of_one_incident_become_one_event():
    [event] = fema.parse(table(EM, DR, DR2))

    assert event.id == "fema-1-FL"
    assert event.region == "FL"
    assert event.category == "severe_storm"
    assert event.start == date(2020, 8, 30)
    assert event.severity == fema.severity(2)


def test_later_declarations_do_not_change_an_earlier_view():
    before = fema.parse(table(EM), as_of=date(2020, 9, 15))

    assert fema.parse(table(EM, DR, DR2), as_of=date(2020, 9, 15)) == before
    assert before[0].category == "hurricane"


def test_statewide_is_the_highest_severity():
    statewide = row("2", "TX", "DR", "2021-02-19", "Snowstorm", "2021-02-11", "0", "Statewide")

    assert fema.parse(table(statewide))[0].severity == 1.0


def test_a_statewide_fire_grant_counts_as_one_area():
    fire = row("3", "CA", "FM", "2003-10-26", "Fire", "2003-10-21", "0", "Statewide")

    assert fema.parse(table(fire))[0].severity == fema.severity(1)


def test_declarations_without_county_records_are_left_out():
    old = row("4", "GA", "DR", "1953-05-02", "Tornado", "1953-05-02", "0", "Statewide")

    assert fema.parse(table(old)) == []


def test_severity_grows_with_area_and_stops_at_one():
    assert 0 < fema.severity(1) < fema.severity(10) < fema.severity(100) == 1.0
    assert fema.severity(500) == 1.0


@pytest.mark.parametrize(
    "bad",
    [
        {**EM, "incidentBeginDate": "not a date"},
        {**EM, "incidentType": None},
    ],
)
def test_malformed_rows_are_rejected(bad):
    with pytest.raises(ValueError):
        fema.parse(table(DR, bad))
