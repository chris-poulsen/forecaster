import pandas as pd
import pytest

from forecaster.series import medicaid
from forecaster.series.observations import for_state

AREAS = [state for state in medicaid.STATES if state not in medicaid.TERRITORIES]


def source(*changes) -> pd.DataFrame:
    """Made-up rows in the source's layout: one for every state, then ``changes``."""
    rows = [(state, "202601", "U", "100") for state in AREAS] + list(changes)
    columns = [
        "State Abbreviation",
        "Reporting Period",
        "Preliminary or Updated",
        "Total Medicaid and CHIP Enrollment",
    ]
    return pd.DataFrame(rows, columns=columns)


def enrolled(*changes) -> dict:
    values = for_state(medicaid.parse(source(*changes)), "medicaid_enrollment", "PA")
    return {f"{month:%Y-%m}": value for month, value in values.items()}


def test_the_updated_count_replaces_the_preliminary_one_in_any_order():
    rows = [("PA", "202602", "U", "210"), ("PA", "202602", "P", "200")]

    assert enrolled(*rows) == enrolled(*reversed(rows)) == {"2026-01": 100, "2026-02": 210}


def test_the_newest_month_may_have_only_a_preliminary_count():
    assert enrolled(("PA", "202602", "P", "200"))["2026-02"] == 200


def test_a_month_updated_to_zero_is_left_out():
    rows = [("PA", "202602", "P", "0"), ("PA", "202602", "U", "0"), ("PA", "201309", "U", "90")]

    assert enrolled(*rows) == {"2026-01": 100}


def test_a_malformed_value_is_an_error():
    with pytest.raises(ValueError):
        medicaid.parse(source(("PA", "202602", "U", "200*")))


def test_a_missing_state_is_an_error():
    table = source()

    with pytest.raises(ValueError, match="PA"):
        medicaid.parse(table[table["State Abbreviation"] != "PA"])
