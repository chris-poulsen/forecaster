import pandas as pd
import pytest

from forecaster import warehouse
from forecaster.events import fema
from forecaster.series import local

HOUSEHOLDS = local.SNAP_HOUSEHOLDS


def office(label: str, households: int) -> list:
    return [label, *[None] * (HOUSEHOLDS - 1), households]


def test_county_offices_are_added_up():
    rows = [
        ["SNAP report"],
        office("0603701 CA EBT LOS ANGELES COUNTY DPSS", 100),
        office("0603702 CA EBT LOS ANGELES COUNTY SOUTH", 20),
        office("0602901 CA EBT KERN CO DHS", 30),
    ]
    assert local.parse_snap_month(rows) == {"06037": 120.0, "06029": 30.0}


def test_a_shortened_county_name_still_counts():
    rows = [office("0607105 CA EBT SAN BRNDINO CO DPSS AU", 200)]
    assert local.parse_snap_month(rows) == {"06071": 200.0}


def test_a_state_that_reports_as_one_office_gives_no_counties():
    # The code looks like Albany County's, but the office is the state's.
    assert local.parse_snap_month([office("3600101 NY EBT NEW YORK STATE", 900)]) == {}
    rows = [
        office("1000101 DE EBT KENT CO OFFICE", 10),
        office("1009901 DE EBT STATE OFFICE", 90),
    ]
    assert local.parse_snap_month(rows) == {}


def test_a_county_with_an_office_under_another_name_is_left_out():
    rows = [
        office("0603701 CA EBT LOS ANGELES COUNTY", 500),
        office("0602901 CA EBT KERN CO", 30),
        office("0602902 CA EBT RIDGE OFFICE", 5),
    ]
    assert local.parse_snap_month(rows) == {"06037": 500.0}


def test_bea_keeps_counties_and_drops_totals():
    table = pd.DataFrame(
        {
            "GeoFIPS": [' "06000"', ' "06037"', ' "06037"', ' "51901"', "note"],
            "LineCode": ["1", "1", "2", "1", None],
            "2024": ["9", "7", "5", "3", None],
            "2025": ["9", "(NA)", "6", "3", None],
        }
    )
    found = local.parse_bea(table)
    assert list(zip(found["series"], found["region"], found["value"], strict=True)) == [
        ("personal_income", "06037", 7.0),
        ("population", "06037", 5.0),
        ("population", "06037", 6.0),
    ]


def test_bls_ids_and_missing_counties():
    assert local.bls_ids()["LAUCN060370000000003"] == ("unemployment_rate", "06037")
    assert len(local.bls_requests(2027)) < 200
    item = {"year": "2026", "period": "M10", "value": "5.1"}
    reply = {"Results": {"series": [{"seriesID": "LAUCN060370000000003", "data": [item]}]}}
    with pytest.raises(ValueError, match="only 1 counties"):
        local.parse_bls([reply])


def test_disasters_are_listed_by_county():
    row = {
        "state": "CA",
        "incidentId": "7",
        "declarationType": "DR",
        "declarationDate": "2025-01-08T00:00:00.000Z",
        "incidentType": "Fire",
        "incidentBeginDate": "2025-01-07T00:00:00.000Z",
        "placeCode": "99037",
        "designatedArea": "Los Angeles (County)",
        "fipsStateCode": "06",
        "fipsCountyCode": "037",
    }
    later = row | {"declarationDate": "2025-02-01T00:00:00.000Z"}
    statewide = row | {"fipsCountyCode": "000"}
    found = fema.by_county(pd.DataFrame([later, row, statewide]))
    assert found.to_dict("records") == [
        {
            "id": "fema-7-CA",
            "county": "06037",
            "category": "fire",
            "start": "2025-01-07",
            "declared": "2025-01-08",
        }
    ]


def test_county_figures_load_into_their_own_table(tmp_path, capsys):
    class Cursor:
        statements = []

        def execute(self, statement):
            self.statements.append(statement)

        def fetchall(self):
            return []

        def fetchone(self):
            return (0,)

    rows = pd.DataFrame(
        {
            "series": ["population"],
            "level": ["county"],
            "region": ["06037"],
            "period": [pd.Timestamp("2025-01-01")],
            "value": [1.0],
        }
    )
    warehouse.load_observations(Cursor(), rows, tmp_path, name="local_observations")
    sql = " ".join(Cursor.statements)
    assert "CREATE OR REPLACE TABLE workspace.forecaster.local_observations AS" in sql
    assert "level STRING" in sql and "local_observations_history" in sql
    assert "forecaster.local_observations: 0 rows" in capsys.readouterr().out
