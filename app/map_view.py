"""The Map page: one public figure on a map, by state, or by county within a state."""

import functools
import json
import logging
from collections.abc import Callable
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from forecaster import areas
from forecaster.series import CATALOGUE, Series, local
from forecaster.states import STATE_NUMBERS, STATES

STATIC = Path(__file__).with_name("static")
CHANGE, LATEST = "Change in a year", "Latest figure"
BLUE_TO_RED = ["#1757ac", "#6aabf1", None, "#ee8a8a", "#b52b2d"]
MIDDLE = {"light": "#e2e2e2", "dark": "#4a4a4a"}
BLUES = ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]
OUTLINE = "rgba(128,128,128,0.65)"


def offered(hidden: frozenset[str]) -> list[str]:
    """Return the figures that can be mapped. Weekly ones jump too much to compare a year apart."""
    return [
        s.id
        for s in CATALOGUE.values()
        if s.area == "state" and s.frequency != "week" and s.id not in hidden
    ]


def latest_period(data: pd.DataFrame) -> pd.Timestamp:
    """Return the latest date for which at least half as many areas as usual have a figure."""
    counts = data.groupby("period")["region"].nunique().sort_index()
    return counts[counts >= counts.tail(24).max() / 2].index[-1]


def values(data: pd.DataFrame, series: Series, view: str) -> tuple[pd.Series, pd.Timestamp]:
    """Return one number for each area that has it, and the date it is for.

    A change is in points for a percent and in percent for everything else.
    """
    latest = latest_period(data)
    now = data[data["period"] == latest].set_index("region")["value"]
    if view == LATEST:
        return now, latest
    before = data[data["period"] == latest - pd.DateOffset(years=1)].set_index("region")["value"]
    if series.unit == "percent":
        return (now - before).dropna(), latest
    return (100 * (now / before[before > 0] - 1)).dropna(), latest


def within_sentence(title: str) -> str:
    """Start a title with a small letter, leaving a name such as SNAP or Medicaid alone."""
    first = title.split()[0]
    return title if first.isupper() or first == "Medicaid" else title[0].lower() + title[1:]


def written(value: float, series: Series, view: str) -> str:
    if view == CHANGE:
        return f"{value:+.1f} points" if series.unit == "percent" else f"{value:+.1f}%"
    if series.unit == "percent":
        return f"{value:.1f}%"
    return f"{value:,.0f}" if abs(value) >= 100 else f"{value:,.1f}"


def when(period: pd.Timestamp, frequency: str) -> str:
    if frequency == "year":
        return f"{period.year}"
    if frequency == "quarter":
        return f"quarter {period.quarter} of {period.year}"
    return f"{period:%B %Y}"


@functools.cache
def outlines(level: str) -> dict:
    return json.loads((STATIC / f"{level}_outlines.json").read_text(encoding="utf-8"))


def shapes(state: str) -> dict:
    """Return the outlines to draw: every state, or the counties of one."""
    if state not in STATE_NUMBERS:
        return outlines("state")
    number = STATE_NUMBERS[state]
    found = [f for f in outlines("county")["features"] if f["id"].startswith(number)]
    return {"type": "FeatureCollection", "features": found}


def names(codes: list[str], counties: bool) -> list[str]:
    if counties:
        return [areas.name_of(code).rsplit(", ", 1)[0] for code in codes]
    return [STATES.get(code, code) for code in codes]


def scale(found: pd.Series, view: str, theme: str) -> tuple[list, float, float]:
    """Return the colors and the ends of the scale.

    A change is centered on no change. The most extreme twentieth shares the end colors, so that
    one unusual area does not turn every other one gray.
    """
    if view == CHANGE:
        end = float(found.abs().quantile(0.95)) or float(found.abs().max()) or 1.0
        colors = [color or MIDDLE[theme] for color in BLUE_TO_RED]
        low, high = -end, end
    else:
        colors = BLUES if theme == "light" else BLUES[::-1]
        low, high = float(found.min()), float(found.quantile(0.95))
    steps = [[i / (len(colors) - 1), color] for i, color in enumerate(colors)]
    return steps, low, max(high, low + 1e-9)


def chart(found: pd.Series, series: Series, view: str, state: str, theme: str) -> go.Figure:
    geojson = shapes(state)
    counties = state in STATE_NUMBERS
    every = [feature["id"] for feature in geojson["features"]]
    empty = [code for code in every if code not in found.index]
    shown = [code for code in every if code in found.index]
    figure = go.Figure()
    if empty:
        figure.add_choropleth(
            geojson=geojson,
            # Without this, plotly fetches its own world outlines from another site first.
            locationmode="geojson-id",
            locations=empty,
            z=[0] * len(empty),
            colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]],
            showscale=False,
            marker={"line": {"color": OUTLINE, "width": 0.8}},
            customdata=names(empty, counties),
            hovertemplate="%{customdata}: no figure<extra></extra>",
        )
    if shown:
        colors, low, high = scale(found[shown], view, theme)
        figure.add_choropleth(
            geojson=geojson,
            # Without this, plotly fetches its own world outlines from another site first.
            locationmode="geojson-id",
            locations=shown,
            z=found[shown],
            zmin=low,
            zmax=high,
            colorscale=colors,
            marker={"line": {"color": OUTLINE, "width": 0.5}},
            colorbar={"orientation": "h", "y": 0, "yanchor": "top", "thickness": 10, "len": 0.7},
            customdata=[
                [name, written(found[code], series, view)]
                for name, code in zip(names(shown, counties), shown, strict=True)
            ],
            hovertemplate="%{customdata[0]}: %{customdata[1]}<extra></extra>",
        )
    figure.update_geos(visible=False, bgcolor="rgba(0,0,0,0)")
    if counties:
        figure.update_geos(fitbounds="geojson", projection_type="mercator")
    else:
        figure.update_geos(scope="usa")
    figure.update_layout(
        height=460,
        margin={"l": 0, "r": 0, "t": 0, "b": 40},
        paper_bgcolor="rgba(0,0,0,0)",
        dragmode=False,
    )
    return figure


def show(
    state: str,
    read: Callable,
    read_counties: Callable[[str, str], pd.DataFrame],
    hidden: frozenset[str],
) -> None:
    listed = offered(hidden)
    left, right = st.columns([2, 1], vertical_alignment="bottom")
    picked = left.selectbox(
        "Figure",
        listed,
        index=listed.index("unemployment_rate") if "unemployment_rate" in listed else 0,
        format_func=lambda i: CATALOGUE[i].title,
        key="map_series",
    )
    view = right.segmented_control("Show", [CHANGE, LATEST], default=CHANGE, key="map_view")
    view = view or CHANGE
    series = CATALOGUE[picked]
    counties = state != "US"
    frequency = local.FREQUENCIES.get(picked, series.frequency) if counties else series.frequency

    try:
        if not counties:
            data = read((picked,))
            data = data[data["region"].isin(STATES)]
        elif picked in local.FREQUENCIES and state in STATE_NUMBERS:
            data = read_counties(picked, STATE_NUMBERS[state])
        else:
            listed_names = ", ".join(within_sentence(CATALOGUE[i].title) for i in local.FREQUENCIES)
            st.info(f"This figure has no county figures. These do: {listed_names}.")
            return
    except Exception:
        logging.exception("Could not read the figures for the map")
        if counties:
            st.info("County figures are not loaded yet. The weekly data load adds them.")
        else:
            st.error("The figures could not be read. Try again in a few minutes.")
        return
    if data.empty:
        place = STATES[state] if counties else "the states"
        st.info(f"There are no figures for {place} yet.")
        return

    found, latest = values(data, series, view)
    if found.empty:
        st.info(f"There is no figure a year before the latest one. Choose **{LATEST}**.")
        return
    place = f"{STATES[state]} counties" if counties else "States"
    date = when(latest, frequency)
    with st.container(border=True, key="map_card"):
        figure_name = within_sentence(series.title)
        if view == CHANGE:
            st.markdown(f"**{place}: change in {figure_name} in the year to {date}**")
        else:
            st.markdown(f"**{place}: {figure_name} in {date}**")
        theme = st.context.theme.type or "light"
        st.plotly_chart(chart(found, series, view, state, theme), config={"displayModeBar": False})
        key = "Red is higher than a year earlier and blue is lower. " if view == CHANGE else ""
        unit = "" if view == CHANGE else f"Measured in {series.unit}. "
        hint = "" if counties else "Choose a state at the top to see its counties. "
        st.caption(f"{key}{unit}Empty areas have no figure. {hint}".strip())
        with st.expander("See the numbers"):
            table = pd.DataFrame(
                {
                    "Area": names(list(found.index), counties),
                    view: [written(v, series, view) for v in found],
                    "order": found.to_numpy(),
                }
            ).sort_values("order", ascending=False)
            st.dataframe(table, hide_index=True, column_order=["Area", view])
    st.caption(f"Source: {series.source}. {series.notice}".strip())
