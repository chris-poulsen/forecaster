import io
import json
from datetime import date

import pandas as pd
import pytest

from forecaster.series import CATALOGUE, bea, bls, for_state, from_outcomes, known_as_of, validate
from forecaster.series.sources import collect
from forecaster.states import CENSUS_REGIONS, STATES


def frame(*rows) -> pd.DataFrame:
    table = pd.DataFrame(rows, columns=["series", "region", "period", "value"])
    return table.assign(period=pd.to_datetime(table["period"]))


def replies(change=None) -> list[dict]:
    """A made-up reply for every BLS series, with ``change`` applied to Pennsylvania's rate."""
    items = [
        {"year": "2025", "period": "M11", "value": "4.2", "footnotes": [{"code": "P"}]},
        {"year": "2025", "period": "M10", "value": "-", "footnotes": [{"code": "X"}]},
        {"year": "2025", "period": "M13", "value": "4.0", "footnotes": [{}]},
    ]
    series = [{"seriesID": i, "data": items} for i in bls.SERIES]
    if change is not None:
        series = [
            {**s, "data": change} if s["seriesID"] == "LAUST420000000000003" else s for s in series
        ]
    return [{"status": "REQUEST_SUCCEEDED", "Results": {"series": series}}]


def test_series_with_different_frequencies_share_one_table():
    weekly = pd.DataFrame({"region": ["PA"], "week": [pd.Timestamp("2026-01-05")], "value": [9]})

    table = from_outcomes("initial_claims", weekly, "week")

    assert table.to_dict("records") == [
        {
            "series": "initial_claims",
            "region": "PA",
            "period": pd.Timestamp("2026-01-05"),
            "value": 9,
        }
    ]


@pytest.mark.parametrize(
    "row, message",
    [
        (("unemployment_rate", "PA", "2026-01-02", 4.0), "right day"),
        (("initial_claims", "PA", "2026-01-01", 4.0), "right day"),
        (("personal_income", "PA", "2026-02-01", 4.0), "right day"),
        (("population", "PA", "2026-04-01", 4.0), "right day"),
        (("mystery", "PA", "2026-01-01", 4.0), "unknown"),
        (("unemployment_rate", "ZZ", "2026-01-01", 4.0), "unknown"),
        (("unemployment_rate", "south", "2026-01-01", 4.0), "unknown"),
        (("food_prices", "PA", "2026-01-01", 4.0), "unknown"),
        (("unemployment_rate", "PA", "2026-01-01", None), "empty"),
    ],
)
def test_rows_that_break_the_format_are_rejected(row, message):
    with pytest.raises(ValueError, match=message):
        validate(frame(row))


def test_only_published_periods_are_known():
    past = [
        ("unemployment_rate", "PA", "2026-01-01", 4.0),
        ("initial_claims", "PA", "2026-03-02", 1),
    ]
    later = ("unemployment_rate", "PA", "2026-02-01", 5.0)
    changed = ("unemployment_rate", "PA", "2026-02-01", 9.0)
    day = date(2026, 3, 19)

    known = known_as_of(frame(*past, later), day)

    assert sorted(known["series"]) == ["initial_claims", "unemployment_rate"]
    pd.testing.assert_frame_equal(known, known_as_of(frame(*past, changed), day))


def test_bls_reply_is_read_without_unavailable_months_or_annual_averages():
    table = bls.parse(replies())

    assert len(table) == len(bls.SERIES)
    assert set(table["period"]) == {pd.Timestamp("2025-11-01")}


def test_a_state_missing_from_the_bls_reply_is_an_error():
    with pytest.raises(ValueError, match="nothing for 1 series"):
        bls.parse(replies(change=[]))


def test_a_malformed_bls_value_is_an_error():
    with pytest.raises(ValueError):
        bls.parse(replies(change=[{"year": "2025", "period": "M11", "value": "n/a"}]))


def test_bls_requests_stay_within_the_limits():
    bodies = bls.requests(2026)

    assert all(len(b["seriesid"]) <= 50 for b in bodies)
    assert all(int(b["endyear"]) - int(b["startyear"]) < 20 for b in bodies)
    covered = {(s, y) for b in bodies for s in b["seriesid"] for y in (b["startyear"],)}
    assert len(covered) == len(bls.SERIES) * 3


def test_the_key_is_kept_out_of_error_messages(monkeypatch, tmp_path):
    monkeypatch.setenv(bls.KEY_NAME, "abc123")
    refusal = {"status": "REQUEST_NOT_PROCESSED", "message": ["limit for key abc123 reached"]}
    monkeypatch.setattr(
        bls.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(json.dumps(refusal).encode())
    )

    with pytest.raises(OSError, match=r"limit for key \[key\]"):
        bls.fetch(tmp_path / "bls.json")


def test_one_bad_source_does_not_stop_the_others(tmp_path, monkeypatch):
    monkeypatch.delenv(bls.KEY_NAME, raising=False)
    good = frame(("unemployment_rate", "PA", "2026-01-01", 4.0))

    def broken(folder):
        raise OSError("no answer")

    result = collect(
        tmp_path, {"good": lambda _: good, "broken": broken, "unset": lambda f: bls.fetch(f / "b")}
    )

    assert len(result.observations) == 1
    assert result.failed == {"broken": "OSError: no answer"}
    assert list(result.skipped) == ["unset"]


def test_a_state_gets_its_regions_prices():
    prices = frame(
        ("food_prices", "south", "2026-01-01", 310.0),
        ("food_prices", "northeast", "2026-01-01", 320.0),
        ("unemployment_rate", "PA", "2026-01-01", 4.0),
    )

    assert list(for_state(prices, "food_prices", "PA")) == [320.0]
    assert list(for_state(prices, "unemployment_rate", "PA")) == [4.0]
    assert for_state(prices, "food_prices", "PR").empty


def test_every_state_but_not_territories_has_one_region():
    in_regions = [state for states in CENSUS_REGIONS.values() for state in states]

    assert len(in_regions) == len(set(in_regions)) == 51
    assert set(STATES) - set(in_regions) == {"GU", "PR", "VI"}


def test_every_bls_series_is_in_the_catalogue():
    assert {name for name, _ in bls.SERIES.values()} <= set(CATALOGUE)
    assert bls.SERIES["CUUR0300SAF11"] == ("food_prices", "south")


@pytest.mark.parametrize("day, known", [(date(2027, 1, 8), 0), (date(2027, 1, 9), 1)])
def test_a_quarter_is_known_only_after_it_ends_and_is_published(day, known):
    income = frame(("personal_income", "PA", "2026-07-01", 1.0))

    assert len(known_as_of(income, day)) == known


def bea_table(**changes) -> pd.DataFrame:
    """A made-up table in BEA's layout, with ``changes`` applied to Pennsylvania's row."""
    areas = [("00000", "United States"), *((f, "State") for f in bea.STATES_BY_FIPS)]
    rows = [
        {"GeoFIPS": f' "{fips}"', "GeoName": name, "LineCode": line, "2026:Q2": "5", "2026:Q3": "6"}
        for fips, name in areas
        for line in ("10", "2110")
    ]
    for row in rows:
        if "42000" in row["GeoFIPS"]:
            row.update({key.replace("_", ":"): value for key, value in changes.items()})
    return pd.DataFrame([*rows, {"GeoFIPS": "Note: See the included footnote file."}])


def test_bea_table_keeps_only_states_and_chosen_lines():
    table = bea.parse(bea_table(**{"2026_Q3": "(NA)"}), {"10": "personal_income"})

    assert set(table["series"]) == {"personal_income"}
    assert len(table) == 2 * len(bea.STATES_BY_FIPS) - 1
    assert for_state(table, "personal_income", "PA").to_dict() == {pd.Timestamp("2026-04-01"): 5}


def test_a_malformed_bea_value_is_an_error():
    with pytest.raises(ValueError):
        bea.parse(bea_table(**{"2026_Q3": "6 est."}), {"10": "personal_income"})


def test_a_state_missing_from_the_bea_table_is_an_error():
    with pytest.raises(ValueError, match="nothing for 1 series"):
        bea.parse(bea_table(LineCode="99"), {"10": "personal_income"})
