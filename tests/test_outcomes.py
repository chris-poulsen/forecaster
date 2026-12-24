from datetime import date

import pandas as pd
import pytest

from forecaster.outcomes import known_as_of, validate, week_start


def table(weeks: list[str], values: list[float]) -> pd.DataFrame:
    return pd.DataFrame({"region": "North", "week": pd.to_datetime(weeks), "value": values})


def test_week_start_is_monday():
    assert week_start(date(2024, 1, 7)) == pd.Timestamp("2024-01-01")
    assert week_start(date(2024, 1, 8)) == pd.Timestamp("2024-01-08")


def test_known_as_of_waits_for_week_to_end_and_be_published():
    outcomes = table(["2024-01-01", "2024-01-08"], [10, 20])

    assert known_as_of(outcomes, date(2024, 1, 7)).empty
    assert len(known_as_of(outcomes, date(2024, 1, 8))) == 1
    assert known_as_of(outcomes, date(2024, 1, 8), lag_days=3).empty


@pytest.mark.parametrize(
    ("bad", "message"),
    [
        (table(["2024-01-02"], [10]), "Monday"),
        (table(["2024-01-01"], [0]), "positive"),
        (table(["2024-01-01"], [float("nan")]), "positive"),
        (table(["2024-01-01", "2024-01-01"], [1, 2]), "more than one row"),
        (table(["2024-01-01"], [10]).drop(columns="value"), "missing columns"),
    ],
)
def test_validate_rejects_bad_tables(bad, message):
    with pytest.raises(ValueError, match=message):
        validate(bad)
