"""The base case saved each time new figures arrive.

``forecaster.method`` tests simple methods on the series' own past, picks one and gives a range.
Every series goes through the same steps. Approved
assumptions are then added, and the forecast without them is saved beside it.
"""

from collections.abc import Sequence
from datetime import UTC, date, datetime

import numpy as np
import pandas as pd

from forecaster import assumptions, method
from forecaster.assumptions import Approved
from forecaster.forecasts import book
from forecaster.forecasts.record import Case, Forecast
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


def current_id(previous: Forecast) -> str:
    """Return the method's id today. The fault changed nothing in a first year."""
    return method.LAST_YEAR if previous.method == method.FAULTY_LAST_YEAR else previous.method


def had_the_fault(previous: Forecast, target: Target) -> bool:
    return previous.method == method.FAULTY_LAST_YEAR and target.frequency == "month"


def why(data_to: date, previous: Forecast | None, target: Target, chosen: method.Method) -> str:
    """Say what led to a new version."""
    month = target.period(data_to)
    if previous is None:
        return f"First saved version, with {target.figures} to {month}."
    switched = ""
    if had_the_fault(previous, target):
        switched = " We fixed a fault that restarted the second year from the wrong level."
    elif chosen.id != current_id(previous):
        switched = f" The tests now favor another method: {chosen.title.lower()}."
    if data_to > previous.data_to:
        return f"New {target.figures} to {month}.{switched}"
    if switched:
        return switched.strip()
    return f"Revised {target.figures} to {month}."


def same_values(now: pd.DataFrame, before: pd.DataFrame, columns=("low", "mid", "high")) -> bool:
    keys, columns = ["region", "month"], list(columns)
    return (
        len(now) == len(before)
        and bool((now[keys].to_numpy() == before[keys].to_numpy()).all())
        and np.allclose(now[columns].astype(float), before[columns].astype(float), equal_nan=True)
    )


def saved_values(store: book.Store, forecast: Forecast) -> tuple[pd.DataFrame, pd.DataFrame, Case]:
    """Return a forecast's values with and without assumptions, and the case without them."""
    cases = {case.kind: case for case in store.cases(forecast.ref) if case.rank == 0}
    plain = cases.get("without", cases["base"])
    values = store.values(cases["base"].ref)
    return values, (store.values(plain.ref) if "without" in cases else values), plain


def included(approved: Sequence[Approved]) -> str:
    """Name the assumptions in a base case and who approved each."""
    return "; ".join(f"{a.assumption.title} (approved by {a.decision.reviewer})" for a in approved)


def with_assumptions(
    approved: Sequence[Approved],
    plain: pd.DataFrame,
    outcomes: pd.DataFrame,
    data_to: date,
    title: str,
    words: str,
) -> dict:
    """Return what ``book.save`` needs to save a base case with its approved assumptions."""
    if not approved:
        return {"values": plain, "case_title": title, "case_description": words}
    chosen = [(one.assumption, one.answers) for one in approved]
    count = f"{len(approved)} approved assumption{'s' * (len(approved) > 1)}"
    return {
        "values": assumptions.apply(chosen, plain, outcomes, data_to),
        "case_title": f"{title}, plus {count}",
        "case_description": f"{words} Approved assumptions added to that: {included(approved)}.",
        "without": (plain, title, words),
        "as_of": datetime.now(UTC).date(),
    }


def update(
    store: book.Store,
    outcomes: pd.DataFrame,
    read_at: datetime,
    run_by: str,
    target: Target = SNAP,
    approved: Sequence[Approved] = (),
) -> Forecast | None:
    """Save a new base case if the figures or the approved assumptions changed it, and return it.

    Returns None when the latest saved forecast already says the same, so running this again
    adds nothing.
    """
    result = forecast(outcomes, read_at, target)
    plain = book.check_values(result.values.rename(columns={"period": "month"}), target.frequency)
    data_to = (plain["month"].min() - LENGTHS[target.frequency]).date()
    words = f"{result.describe()} {target.assumes}"
    ready = with_assumptions(approved, plain, outcomes, data_to, result.method.title, words)
    saved = [f for f in store.forecasts() if f.series == target.series]
    previous = saved[-1] if saved else None
    reason = why(data_to, previous, target, result.method)
    if previous:
        if data_to < previous.data_to:
            return None
        before, plain_before, _ = saved_values(store, previous)
        if current_id(previous) == result.method.id and same_values(plain, plain_before):
            if same_values(ready["values"], before):
                return None
            reason = changed(approved)
        elif current_id(previous) == result.method.id and same_values(plain, plain_before, ["mid"]):
            added = plain_before["low"].isna().all() and plain["low"].notna().any()
            if added and data_to == previous.data_to:
                reason = "Adds a range, based on the errors of past forecasts."
    return book.save(
        store,
        series=target.series,
        forecast_type=target.forecast_type,
        method=result.method.id,
        description=reason,
        data_to=data_to,
        data_read_at=read_at,
        run_by=run_by,
        replaces=previous.number if previous else None,
        **ready,
    )


def changed(approved: Sequence[Approved]) -> str:
    if not approved:
        return "Approved assumptions changed. It now includes none."
    return f"Approved assumptions changed. It now includes: {included(approved)}."


def reapply(
    store: book.Store,
    outcomes: pd.DataFrame,
    run_by: str,
    target: Target,
    approved: Sequence[Approved],
) -> Forecast | None:
    """Save the latest forecast again with the assumptions approved now, without new figures.

    Returns None when there is no forecast yet, or nothing changes.
    """
    saved = [f for f in store.forecasts() if f.series == target.series]
    if not saved:
        return None
    previous = saved[-1]
    before, plain, case = saved_values(store, previous)
    ready = with_assumptions(
        approved, plain, outcomes, previous.data_to, case.title, case.description
    )
    if same_values(ready["values"], before):
        return None
    return book.save(
        store,
        series=target.series,
        forecast_type=target.forecast_type,
        method=previous.method,
        description=changed(approved),
        data_to=previous.data_to,
        data_read_at=previous.data_read_at,
        run_by=run_by,
        replaces=previous.number,
        **{"as_of": datetime.now(UTC).date(), **ready},
    )
