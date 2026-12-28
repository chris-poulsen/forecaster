"""The Forecasts page: saved SNAP forecasts by ID, the base case apart from any scenarios."""

import logging

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from forecaster import dashboard
from forecaster.forecasts.record import Case, Forecast
from forecaster.states import STATES

BASE_COLOR, ACTUAL_COLOR, SCENARIO_COLOR = "#2a78d6", "#8a8f98", "#9aa0a9"
KIND_NAMES = {"base": "Base case", "upside": "Upside (higher)", "downside": "Downside (lower)"}
HISTORY_MONTHS = 36
MOST_SCENARIOS = 2


# A saved forecast never changes, so its values can be kept. The list and cases can grow.
@st.cache_data(ttl=600, show_spinner="Loading forecasts")
def read_forecasts(_store) -> list[Forecast]:
    return _store.forecasts()


@st.cache_data(ttl=600, show_spinner=False)
def read_cases(_store, ref: str) -> list[Case]:
    order = {"base": 0, "upside": 1, "downside": 2}
    return sorted(_store.cases(ref), key=lambda case: (order[case.kind], case.rank))


@st.cache_data(show_spinner=False)
def read_values(_store, case_ref: str) -> pd.DataFrame:
    return _store.values(case_ref)


def line(values: pd.DataFrame, state: str) -> pd.Series:
    """Return a case's months for one state, or their total over all states."""
    if state != dashboard.ALL_STATES:
        values = values[values["region"] == state]
    return values.groupby("month")["mid"].sum()


def against_base(values: pd.Series, base: pd.Series) -> str:
    return f"{values.sum() / base.sum() - 1:+.1%} against base"


def band(values: pd.DataFrame, state: str) -> pd.DataFrame:
    """Return a scenario's low and high estimates, or nothing if it was saved without them."""
    if state != dashboard.ALL_STATES:
        values = values[values["region"] == state]
    if values[["low", "high"]].isna().any(axis=None):
        return pd.DataFrame(columns=["low", "high"])
    return values.groupby("month")[["low", "high"]].sum()


def chart(
    actual: pd.Series,
    base: pd.Series,
    scenarios: dict[str, pd.Series],
    bands: dict[str, pd.DataFrame] | None = None,
) -> go.Figure:
    """Draw what happened, the base case as the only solid colored forecast, and any what-ifs.

    ``bands`` holds the low and high estimates of the scenarios that have them.
    """
    figure = go.Figure(
        go.Scatter(
            x=actual.index,
            y=actual,
            name="What happened",
            mode="lines",
            line={"color": ACTUAL_COLOR, "width": 2},
            hovertemplate="%{y:,.0f}",
        )
    )
    for limits in (bands or {}).values():
        figure.add_scatter(
            x=[*limits.index, *limits.index[::-1]],
            y=[*limits["high"], *limits["low"][::-1]],
            fill="toself",
            fillcolor="rgba(138,143,152,0.16)",
            line={"width": 0},
            hoverinfo="skip",
            showlegend=False,
        )
    figure.add_scatter(
        x=base.index,
        y=base,
        name="Base case",
        mode="lines",
        line={"color": BASE_COLOR, "width": 3},
        hovertemplate="%{y:,.0f}",
    )
    for dash, (name, values) in zip(("dash", "dot"), scenarios.items(), strict=False):
        figure.add_scatter(
            x=values.index,
            y=values,
            name=name,
            mode="lines",
            line={"color": SCENARIO_COLOR, "width": 2, "dash": dash},
            hovertemplate="%{y:,.0f}",
        )
    figure.update_layout(
        height=360,
        margin={"l": 0, "r": 0, "t": 8, "b": 0},
        hovermode="x unified",
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        legend={"orientation": "h", "y": 1.14, "x": 1, "xanchor": "right"},
        yaxis={"rangemode": "tozero", "gridcolor": "rgba(128,128,128,0.18)", "tickformat": "~s"},
        xaxis={"showgrid": False, "hoverformat": "%b %Y"},
    )
    return figure


def described(forecast: Forecast) -> str:
    return f"{forecast.id}, made {forecast.as_of:%-d %b %Y}, data to {forecast.data_to:%B %Y}"


def show(state: str, households: pd.DataFrame, store) -> None:
    st.title(STATES.get(state, "All states"))
    st.caption("Saved forecasts of households receiving SNAP, up to two years ahead")
    try:
        forecasts = read_forecasts(store)
    except Exception:
        logging.exception("Could not load forecasts")
        st.error(
            "The forecasts could not be loaded. The weekly data load creates their tables, "
            "so they may not exist yet."
        )
        return
    if not forecasts:
        st.info(
            "No forecast has been saved yet. The weekly data load saves one. On local files, "
            "run `python -m forecaster.forecasts`."
        )
        return

    st.warning(
        "The base case assumes that nothing changes. It is a simple starting point, not yet "
        "accurate enough to plan with, and tested only six months ahead."
    )
    by_number = {forecast.number: forecast for forecast in reversed(forecasts)}
    number = st.selectbox(
        "Forecast", list(by_number), format_func=lambda n: described(by_number[n])
    )
    forecast = by_number[number]
    cases = read_cases(store, forecast.ref)
    lines = {case.label: line(read_values(store, case.ref), state) for case in cases}
    base = lines["Base"]
    if base.empty:
        st.info("This forecast has no figures for this state.")
        return
    scenarios = [case for case in cases if case.kind != "base"]

    with st.container(border=True, key="forecast_card"):
        st.subheader(f"{forecast.id} Base: {cases[0].title}")
        chosen = []
        if scenarios:
            names = {case.label: f"What if {case.label}: {case.title}" for case in scenarios}
            chosen = st.multiselect(
                "Compare with a scenario",
                list(names),
                format_func=names.get,
                max_selections=MOST_SCENARIOS,
                key=f"scenarios_{forecast.number}",
            )
        actual = dashboard.total_series(households, state, "month").iloc[-HISTORY_MONTHS:]
        shown = {f"What if {label}": lines[label] for label in chosen}
        refs = {case.label: case.ref for case in scenarios}
        bands = {label: band(read_values(store, refs[label]), state) for label in chosen}
        st.plotly_chart(chart(actual, base, shown, bands), config={"displayModeBar": False})
        st.caption(
            "The solid blue line is the base case, the likeliest path. Figures after "
            f"{forecast.data_to:%B %Y} were not known when this forecast was made."
            + (" The shaded areas show each scenario's range." if chosen else "")
        )

    with st.container(border=True, key="ids_card"):
        st.subheader("Cases")
        # A block per case rather than a table, so long descriptions read well on a phone.
        for case in cases:
            compared = ""
            if case.kind != "base":
                compared = f" · {against_base(lines[case.label], base)} on average"
            st.markdown(
                f"**{forecast.id} {case.label}** · {KIND_NAMES[case.kind]}{compared}  \n"
                f"**{case.title}.** {case.description}"
            )
        st.caption(
            "Upside means more households than the base case, and downside means fewer. Neither "
            "word says whether that is good."
            + ("" if scenarios else " None is saved yet. See the **Scenarios** page.")
        )
        limits = {case.label: band(read_values(store, case.ref), state) for case in cases}
        st.download_button(
            "Download these figures",
            pd.concat(
                pd.DataFrame(
                    {
                        "id": f"{forecast.id} {label}",
                        "kind": "base case" if label == "Base" else "what if",
                        "state": state,
                        "month": values.index.date,
                        "households": values.to_numpy(),
                        "low": limits[label]["low"].reindex(values.index).to_numpy(),
                        "high": limits[label]["high"].reindex(values.index).to_numpy(),
                    }
                )
                for label, values in lines.items()
            ).to_csv(index=False),
            file_name=f"{forecast.id}-{state}.csv",
            mime="text/csv",
        )

    st.caption(
        f"{forecast.id}: {forecast.description} Run by {forecast.run_by}. Every saved forecast "
        "is listed on the **Versions** page."
    )
