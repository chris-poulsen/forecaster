import pandas as pd
import pytest

from forecaster.outcomes import claims


def report(*rows) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["st", "rptdate", "c3"])


def test_saturday_weeks_become_the_monday_inside_them():
    outcomes = claims.parse(report(("AK", "2026-12-12", 432), ("AK", "2026-12-05", 487)))

    assert list(outcomes["week"]) == [pd.Timestamp("2026-11-30"), pd.Timestamp("2026-12-07")]
    assert list(outcomes["value"]) == [487, 432]


def test_weeks_without_claims_are_left_out():
    outcomes = claims.parse(report(("VI", "2026-12-05", 0), ("VI", "2026-12-12", None)))

    assert outcomes.empty


@pytest.mark.parametrize(
    "bad",
    [
        ("AK", "2026-12-11", 1),
        ("AK", "not a date", 1),
        ("AK", "2026-12-12", "many"),
    ],
)
def test_malformed_rows_are_rejected(bad):
    with pytest.raises(ValueError):
        claims.parse(report(("AK", "2026-12-05", 2), bad))
