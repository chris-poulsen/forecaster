import sys
from pathlib import Path

import numpy as np
import pandas as pd

from forecaster.targets import TARGETS

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

import county_view  # noqa: E402


def county(last: str) -> pd.DataFrame:
    """Synthetic monthly unemployment for one county."""
    months = pd.date_range("2008-01-01", last, freq="MS")
    values = 5 + np.sin(np.arange(len(months)) * np.pi / 6)
    return pd.DataFrame({"region": "06037", "period": months, "value": values})


def test_only_monthly_county_figures_are_forecast():
    assert county_view.FORECAST == {"unemployment_rate", "employment"}
    assert county_view.FORECAST <= set(TARGETS)


def test_a_county_is_forecast_two_years_ahead_from_what_had_ended():
    target = TARGETS["unemployment_rate"]
    known = county("2026-06-01")
    later = county("2026-12-01")
    later.loc[later["period"] > "2026-06-01", "value"] *= 5
    first = county_view.run("unemployment_rate", "06037", known, "2026-07-15", target)
    again = county_view.run("unemployment_rate", "06037", later, "2026-07-15", target)
    assert len(first.values) == 24
    pd.testing.assert_frame_equal(first.values, again.values)
