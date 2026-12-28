"""The base case saved each time new figures arrive.

The only method so far assumes that nothing changes: each state stays at its latest published
figure. In the backtest no tested model has done better since 2020, or over all years since 2000,
though some did from 2000 to 2019 (see the Track record page). Only six months ahead have been
tested, though two years are saved.
"""

from datetime import date, datetime

import numpy as np
import pandas as pd

from forecaster.forecasts import book
from forecaster.forecasts.record import Forecast

SERIES = "snap_households"
FORECAST_TYPE = "SNAP households, monthly"
METHOD = "no-change-v1"
MONTHS_AHEAD = 24
STALE_AFTER = 6
"""A state with no figure in this many months before the latest one is left out."""

TITLE = "Nothing changes"
DESCRIPTION = (
    "Each state stays at its latest published number of households. Since 2020, no method "
    "tested has been more accurate. It assumes no new recession, pandemic or rule change."
)


def no_change(outcomes: pd.DataFrame, read_at: datetime) -> pd.DataFrame:
    """Carry each state's latest figure over the months after the latest one known.

    A month that had not ended when the data was read is ignored.
    """
    today = pd.Timestamp(read_at.date())
    month = pd.to_datetime(outcomes["month"])
    known = outcomes.assign(month=month)[month + pd.DateOffset(months=1) <= today]
    if known.empty:
        raise ValueError("there are no figures to forecast from")
    latest = known.sort_values("month").groupby("region").tail(1)
    last = latest["month"].max()
    latest = latest[latest["month"] > last - pd.DateOffset(months=STALE_AFTER)]
    months = pd.date_range(last + pd.DateOffset(months=1), periods=MONTHS_AHEAD, freq="MS")
    values = latest[["region", "value"]].rename(columns={"value": "mid"})
    return values.merge(pd.DataFrame({"month": months}), how="cross")


def why(data_to: date, previous: Forecast | None) -> str:
    """Say what led to a new version."""
    month = f"{data_to:%B %Y}"
    if previous is None:
        return f"First saved version, with SNAP figures to {month}."
    if data_to > previous.data_to:
        return f"New SNAP figures to {month}."
    return f"Revised SNAP figures to {month}."


def update(
    store: book.Store, outcomes: pd.DataFrame, read_at: datetime, run_by: str
) -> Forecast | None:
    """Save a new base case if the figures changed it, and return it.

    Returns None when the latest saved forecast already says the same, so running this again
    adds nothing.
    """
    values = book.check_values(no_change(outcomes, read_at))
    data_to = (values["month"].min() - pd.DateOffset(months=1)).date()
    saved = [f for f in store.forecasts() if (f.series, f.method) == (SERIES, METHOD)]
    previous = saved[-1] if saved else None
    if previous:
        if data_to < previous.data_to:
            return None
        cases = store.cases(previous.ref)
        before = store.values(next(case.ref for case in cases if case.kind == "base"))
        same = (
            len(before) == len(values)
            and (before[["region", "month"]] == values[["region", "month"]]).all(axis=None)
            and np.allclose(before["mid"], values["mid"].astype(float))
        )
        if same:
            return None
    return book.save(
        store,
        values,
        series=SERIES,
        forecast_type=FORECAST_TYPE,
        method=METHOD,
        description=why(data_to, previous),
        case_title=TITLE,
        case_description=DESCRIPTION,
        data_to=data_to,
        data_read_at=read_at,
        run_by=run_by,
        replaces=previous.number if previous else None,
    )
