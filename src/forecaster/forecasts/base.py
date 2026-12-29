"""The base case saved each time new figures arrive.

Both methods assume that nothing changes. For SNAP each state stays at its latest published
figure. For a series that swings with the time of year, the latest figure is carried forward with
each month's usual swing. The Track record page shows how each has done. Only six months ahead have
been tested, though two years are saved.
"""

from datetime import date, datetime

import numpy as np
import pandas as pd

from forecaster import season
from forecaster.forecasts import book
from forecaster.forecasts.record import Forecast
from forecaster.targets import SNAP, Target

MONTHS_AHEAD = 24
STALE_AFTER = 6
"""A state with no figure in this many months before the latest one is left out."""


def no_change(outcomes: pd.DataFrame, read_at: datetime, seasonal: bool = False) -> pd.DataFrame:
    """Carry each state's latest figure over the months after the latest one known.

    ``seasonal`` adds back the usual swing of each month, measured from the state's own figures.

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
    if not seasonal:
        values = latest[["region", "value"]].rename(columns={"value": "mid"})
        return values.merge(pd.DataFrame({"month": months}), how="cross")
    parts = []
    for row in latest.itertuples():
        own = known[known["region"] == row.region].set_index("month")["value"].sort_index()
        history = own.to_frame("mid")
        ahead = season.carry_forward(history, months).rename_axis("month").reset_index()
        parts.append(ahead.assign(region=row.region))
    return pd.concat(parts, ignore_index=True)[["region", "mid", "month"]]


def why(data_to: date, previous: Forecast | None, target: Target) -> str:
    """Say what led to a new version."""
    month = f"{data_to:%B %Y}"
    if previous is None:
        return f"First saved version, with {target.figures} to {month}."
    if data_to > previous.data_to:
        return f"New {target.figures} to {month}."
    return f"Revised {target.figures} to {month}."


def update(
    store: book.Store,
    outcomes: pd.DataFrame,
    read_at: datetime,
    run_by: str,
    target: Target = SNAP,
) -> Forecast | None:
    """Save a new base case if the figures changed it, and return it.

    Returns None when the latest saved forecast already says the same, so running this again
    adds nothing.
    """
    values = book.check_values(no_change(outcomes, read_at, target.seasonal))
    data_to = (values["month"].min() - pd.DateOffset(months=1)).date()
    saved = [f for f in store.forecasts() if (f.series, f.method) == (target.series, target.method)]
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
        series=target.series,
        forecast_type=target.forecast_type,
        method=target.method,
        description=why(data_to, previous, target),
        case_title=target.base_title,
        case_description=target.base_description,
        data_to=data_to,
        data_read_at=read_at,
        run_by=run_by,
        replaces=previous.number if previous else None,
    )
