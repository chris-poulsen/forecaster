import pandas as pd
import pytest

from forecaster import dashboard


def claims(*rows) -> pd.DataFrame:
    table = pd.DataFrame(rows, columns=["region", "week", "value"])
    table["week"] = pd.to_datetime(table["week"])
    return table


def declaration(kind, declared, title, area="Lee", place="1"):
    return {
        "state": "FL",
        "incidentId": "1",
        "declarationType": kind,
        "declarationDate": declared,
        "incidentType": "Hurricane",
        "incidentBeginDate": "2022-09-23",
        "placeCode": place,
        "designatedArea": area,
        "declarationTitle": title,
    }


def test_total_leaves_out_a_week_that_states_have_not_all_reported():
    table = claims(
        ("FL", "2026-11-30", 1),
        ("GA", "2026-11-30", 2),
        ("FL", "2026-12-07", 3),
        ("GA", "2026-12-07", 4),
        ("FL", "2026-12-14", 5),
    )

    assert list(dashboard.total_series(table, dashboard.ALL_STATES, "week")) == [3, 7]
    assert list(dashboard.total_series(table, "FL", "week")) == [1, 3, 5]


def test_change_compares_with_the_value_that_much_earlier():
    series = dashboard.total_series(
        claims(("FL", "2026-11-30", 100), ("FL", "2026-12-07", 150)), "FL", "week"
    )

    assert dashboard.change(series, pd.DateOffset(weeks=1)) == 0.5
    assert dashboard.change(series, pd.DateOffset(weeks=52)) is None


def test_ledger_has_one_row_per_incident_named_by_the_major_declaration():
    ledger = dashboard.event_ledger(
        pd.DataFrame(
            [
                declaration("EM", "2022-09-24", "TROPICAL STORM IAN"),
                declaration("DR", "2022-09-29", "HURRICANE IAN", place="2"),
            ]
        )
    )

    [row] = ledger.to_dict("records")
    assert row["title"] == "Hurricane Ian"
    assert row["counties"] == 2
    assert row["declared"] == pd.Timestamp("2022-09-24")


@pytest.mark.parametrize(("period", "start"), [("week", "2022-09-19"), ("month", "2022-09-01")])
def test_hover_labels_list_the_events_of_each_charted_period(period, start):
    events = pd.DataFrame(
        {"began": pd.to_datetime(["2022-09-23"] * 2), "state": "FL", "title": ["A", "B"]}
    )

    marks = dashboard.events_by_period(events, pd.DatetimeIndex([start]), period, shown=1)

    [row] = marks.to_dict("records")
    assert row["label"] == "FL: A<br>and 1 more"
