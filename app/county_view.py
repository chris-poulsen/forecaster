"""One county's figures on the Trends page, and its forecast on the page of one forecast.

A county is forecast only when someone asks for it. Nothing is saved, and it takes no what-ifs or
assumptions, which are made for whole states.
"""

import logging
from collections.abc import Callable
from datetime import UTC, datetime

import forecasts_view
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from forecaster import areas, method
from forecaster.forecasts import base
from forecaster.series import local
from forecaster.states import STATE_NUMBERS, STATES
from forecaster.targets import Target

PARAMETER = "county"
"""In the address, the chosen county's code."""
WHOLE = "Whole state"
PERCENT = {"unemployment_rate", "poverty_rate"}
FORECAST = frozenset(series for series, every in local.FREQUENCIES.items() if every == "month") - {
    # Published for January and July only, which is too few to forecast by month.
    "snap_households"
}
MISSING = "County figures are not available right now. They arrive with the weekly data load."

Reader = Callable[[str, str], pd.DataFrame]


def pick(series: str, state: str, read: Reader) -> tuple[str, pd.DataFrame] | None:
    """Ask for a county. Return its code and figures, or None to show the whole state."""
    if state not in STATE_NUMBERS or series not in local.FREQUENCIES:
        return None
    try:
        found = read(series, STATE_NUMBERS[state])
    except Exception:
        logging.exception("Could not read county figures")
        st.caption(MISSING)
        return None
    codes = sorted(set(found["region"]), key=areas.name_of)
    if not codes:
        st.caption(f"This figure has no county values for {STATES[state]}.")
        return None
    linked = st.query_params.get(PARAMETER)
    chosen = st.selectbox(
        "County",
        [None, *codes],
        index=codes.index(linked) + 1 if linked in codes else 0,
        format_func=lambda code: WHOLE if code is None else short(code),
        key=f"county_{state}",
        width=320,
    )
    if chosen is None:
        st.query_params.pop(PARAMETER, None)
        return None
    st.query_params[PARAMETER] = chosen
    return chosen, found[found["region"] == chosen].sort_values("period")


def short(code: str) -> str:
    return areas.name_of(code).rsplit(", ", 1)[0]


def written(series: str, value: float) -> str:
    if series in PERCENT:
        return f"{value:.1f}%"
    if series == "personal_income":
        return f"${value / 1e6:,.1f} billion" if value >= 1e6 else f"${value / 1e3:,.1f} million"
    return f"{value:,.0f}"


def when(series: str, period: pd.Timestamp) -> str:
    return f"{period.year}" if local.FREQUENCIES[series] == "year" else f"{period:%B %Y}"


def history(series: str, code: str, data: pd.DataFrame, heading: str, since, color: str) -> None:
    """Draw what a county's figures have been."""
    values = data.set_index("period")["value"]
    latest = values.index[-1]
    st.subheader(
        f"{areas.name_of(code)}: **{written(series, values.iloc[-1])}** in {when(series, latest)}",
        anchor=False,
    )
    shown = values if since is None else values[values.index >= since]
    rate = series in PERCENT
    sparse = local.FREQUENCIES[series] == "year" or series == "snap_households"
    figure = go.Figure(
        go.Scatter(
            x=shown.index,
            y=shown * (1000 if series == "personal_income" else 1),
            mode="lines+markers" if sparse else "lines",
            line={"color": color, "width": 2},
            hovertemplate=("%{y:.1f}%" if rate else "%{y:,.0f}") + "<extra></extra>",
        )
    )
    forecasts_view.layout(
        figure, rangemode="tozero", **({"ticksuffix": "%"} if rate else {"tickformat": "~s"})
    )
    with st.container(border=True, key="county_card"):
        st.markdown(f"**{heading}**")
        st.plotly_chart(figure, config={"displayModeBar": False})
        notes = {
            "snap_households": "Published for January and July only.",
            "personal_income": "Dollars, not adjusted for inflation. Published once a year.",
            "population": "Published once a year.",
        }
        st.caption(
            f"{notes.get(series, '')} Disasters and major events are shown for whole states "
            "only.".strip()
        )


@st.cache_data(ttl=6 * 3600, max_entries=50, show_spinner="Testing and forecasting this county")
def run(series: str, code: str, data: pd.DataFrame, today: str, _target: Target) -> method.Result:
    outcomes = data.rename(columns={"period": "month"})[["region", "month", "value"]]
    return base.forecast(outcomes, datetime.fromisoformat(today), _target)


def forecast(target: Target, code: str, data: pd.DataFrame) -> None:
    """Forecast one county and say how far off this has been before."""
    series = target.series
    if series not in FORECAST:
        st.info(
            f"This figure has no county forecast: it is published too rarely. "
            f"Choose **{WHOLE}** for the forecast, or see the county's past on **Trends**."
        )
        return
    try:
        result = run(series, code, data, datetime.now(UTC).date().isoformat(), target)
    except ValueError as error:
        st.info(f"This county cannot be forecast: {error}.")
        return
    values = result.values.set_index("period")
    happened = data.set_index("period")["value"].iloc[-6 * 12 :]
    mid = values["mid"]
    limits = values[["low", "high"]]
    ranged = not limits.isna().any(axis=None)
    st.subheader(f"{areas.name_of(code)}: {target.noun}", anchor=False)
    with st.container(border=True, key="county_card"):
        chart = forecasts_view.chart(
            target,
            happened,
            mid,
            {},
            bands={"County forecast": limits} if ranged else None,
            name="County forecast",
        )
        st.plotly_chart(chart, config={"displayModeBar": False})
        shaded = "The shaded area is the likely range. " if ranged else ""
        st.caption(
            f"{shaded}Figures to {happened.index[-1]:%B %Y}. It assumes no new recession or "
            "pandemic. This forecast is made when you ask and is not saved."
        )
    accuracy(target, result, happened)
    st.caption(
        f"{target.source_note} Versions, what-ifs, known changes and the track record are for "
        "whole states."
    )


def accuracy(target: Target, result: method.Result, happened: pd.Series) -> None:
    if result.tests < method.FEWEST_TESTS:
        st.warning("There are too few figures to test this forecast. Treat it as a rough guide.")
        return
    usual = happened.iloc[-12:].mean()

    def off(share: float) -> str:
        if target.is_rate:
            return f"{share:.1%} ({share * usual:.1f} points today)"
        return f"{share:.1%} (about {share * usual:,.0f} today)"

    st.markdown("**How far off has this been?**")
    if len(result.tested):
        st.markdown(
            f"On past dates, the forecast was off by {off(result.tested['miss'].mean())} on "
            f"average, looking up to two years ahead. Assuming no change was off by "
            f"{off(result.tested['no_change'].mean())}."
        )
    rows = [
        {
            "Method": one.title + (" (used)" if one == result.method else ""),
            "Average miss": off(result.misses[one.id]),
        }
        for one in method.METHODS
        if one.id in result.misses
    ]
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    st.caption(
        f"Tested on {result.tests} past dates since {result.since:%Y}, using figures as they "
        "read today. Small counties swing more, so their misses are often larger."
    )
