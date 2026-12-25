import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

import export_backtest  # noqa: E402

from forecaster.backtest.monthly import MonthlyBacktest  # noqa: E402


def result() -> MonthlyBacktest:
    """Two states. Texas has no February forecast, so February cannot be totalled."""
    rows = [
        ("CA", "2024-01-01", "2024-01-01", 100.0, 110.0),
        ("TX", "2024-01-01", "2024-01-01", 200.0, 200.0),
        ("CA", "2024-01-01", "2024-02-01", 100.0, 90.0),
        ("CA", "2024-03-01", "2024-03-01", 100.0, 100.0),
    ]
    frame = pd.DataFrame(rows, columns=["region", "as_of", "month", "actual", "unchanged"])
    frame[["as_of", "month"]] = frame[["as_of", "month"]].apply(pd.to_datetime)
    return MonthlyBacktest(frame, ("unchanged",))


def test_totals_need_every_state_and_only_january_and_july_are_kept():
    paths = export_backtest.paths_table(result())

    total = paths[paths["region"] == "all"]
    assert total[["actual", "unchanged"]].values.tolist() == [[300.0, 310.0]]
    assert set(paths["as_of"].dt.month) == {1}


def test_errors_are_averaged_by_state():
    errors = export_backtest.errors_table(result())

    year = errors[(errors["kind"] == "year") & (errors["span"] == "2024")]
    by_region = year.set_index("region")["error"]
    assert by_region["CA"] == pytest.approx(0.2 / 3)
    assert by_region["TX"] == 0
    assert by_region["all"] == pytest.approx(0.05)
