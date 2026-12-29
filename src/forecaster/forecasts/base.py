"""The base case saved each time new figures arrive.

``forecaster.method`` tests simple methods on the series' own past, picks one and gives a range.
Every series goes through the same steps.
"""

from datetime import date, datetime

import numpy as np
import pandas as pd

from forecaster import method
from forecaster.forecasts import book
from forecaster.forecasts.record import Forecast
from forecaster.series.observations import LENGTHS
from forecaster.targets import SNAP, Target

STALE_AFTER = 6
"""A state with no figure in this many months before the latest one is left out."""


def forecast(outcomes: pd.DataFrame, read_at: datetime, target: Target = SNAP) -> method.Result:
    """Forecast each state over the periods after the latest one known.

    A period that had not ended when the data was read is ignored.
    """
    today = pd.Timestamp(read_at.date())
    month = pd.to_datetime(outcomes["month"])
    ended = month + LENGTHS[target.frequency] <= today
    known = outcomes.assign(period=month)[ended]
    if known.empty:
        raise ValueError("there are no figures to forecast from")
    latest = known.groupby("region")["period"].max()
    current = latest.index[latest > latest.max() - pd.DateOffset(months=STALE_AFTER)]
    history = method.prepare(known[known["region"].isin(current)], target.frequency)
    return method.run(history, target.frequency, target.ahead)


def why(data_to: date, previous: Forecast | None, target: Target, chosen: method.Method) -> str:
    """Say what led to a new version."""
    month = target.period(data_to)
    if previous is None:
        return f"First saved version, with {target.figures} to {month}."
    switched = ""
    if chosen.id != previous.method:
        switched = f" The tests now favor another method: {chosen.title.lower()}."
    if data_to > previous.data_to:
        return f"New {target.figures} to {month}.{switched}"
    if switched:
        return switched.strip()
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
    result = forecast(outcomes, read_at, target)
    values = book.check_values(result.values.rename(columns={"period": "month"}), target.frequency)
    data_to = (values["month"].min() - LENGTHS[target.frequency]).date()
    saved = [f for f in store.forecasts() if f.series == target.series]
    previous = saved[-1] if saved else None
    reason = why(data_to, previous, target, result.method)
    if previous:
        if data_to < previous.data_to:
            return None
        cases = store.cases(previous.ref)
        before = store.values(next(case.ref for case in cases if case.kind == "base"))
        columns = ["low", "mid", "high"]
        same = (
            previous.method == result.method.id
            and len(before) == len(values)
            and (before[["region", "month"]] == values[["region", "month"]]).all(axis=None)
        )
        if same:
            now, then = values[columns].astype(float), before[columns].astype(float)
            if np.allclose(now, then, equal_nan=True):
                return None
            added = then["low"].isna().all() and now["low"].notna().any()
            if added and data_to == previous.data_to and np.allclose(now["mid"], then["mid"]):
                reason = "Adds a range, from how far off past forecasts were."
    return book.save(
        store,
        values,
        series=target.series,
        forecast_type=target.forecast_type,
        method=result.method.id,
        description=reason,
        case_title=result.method.title,
        case_description=f"{result.describe()} {target.assumes}",
        data_to=data_to,
        data_read_at=read_at,
        run_by=run_by,
        replaces=previous.number if previous else None,
    )
