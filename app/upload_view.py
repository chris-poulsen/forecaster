"""The Your own numbers page: forecast figures from a spreadsheet, without storing them.

Everything stays in the visitor's session. Never cache, log or save it: a cache is shared by every
visitor, and an error's text can quote the file.
"""

import logging
import re
from datetime import UTC, date, datetime

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from forecasts_view import ACTUAL_COLOR, layout, shade

from forecaster import own_data
from forecaster.method import METHODS
from forecaster.own_data import AVERAGE, TOTAL, Plan, Problem, Version

PLAN, TABLE, TURN, EXAMPLE = "own_plan", "own_table", "own_turn", "own_example"
"""``TABLE`` holds the made-up example only. An uploaded one stays in the file box."""
COLOR = "#0f8f8f"
KINDS = {
    TOTAL: "A count to add up, such as meals served",
    AVERAGE: "A level, such as an average, a price or a percentage",
}
TITLES = {method.id: method.title for method in METHODS}


def today() -> date:
    return datetime.now(UTC).date()


def number(value: float) -> str:
    return f"{value:,.0f}" if abs(value) >= 100 else f"{value:,.1f}"


def next_turn() -> None:
    """Empty the file box, which Streamlit does only for a new key."""
    st.session_state[TURN] = st.session_state.get(TURN, 0) + 1
    st.session_state.pop(TABLE, None)


def start_over() -> None:
    for key in (PLAN, EXAMPLE):
        st.session_state.pop(key, None)
    next_turn()


def use_example() -> None:
    next_turn()
    st.session_state[TABLE] = own_data.example(today())
    st.session_state[EXAMPLE] = True


def chart(version: Version, latest: pd.Series) -> go.Figure:
    """Draw what happened, with this version's forecast. ``latest`` may go past its start."""
    figure = go.Figure(
        go.Scatter(
            x=latest.index,
            y=latest,
            name="Your numbers",
            mode="lines",
            line={"color": ACTUAL_COLOR, "width": 2},
            hovertemplate="%{y:,.4~g}",
        )
    )
    values = version.values
    if values["low"].notna().all():
        figure.add_scatter(
            x=[*values.index, *values.index[::-1]],
            y=[*values["high"], *values["low"][::-1]],
            fill="toself",
            fillcolor=shade(COLOR, 0.18),
            line={"width": 0},
            hoverinfo="skip",
            showlegend=False,
        )
    figure.add_scatter(
        x=values.index,
        y=values["mid"],
        name="Forecast",
        mode="lines",
        line={"color": COLOR, "width": 3},
        hovertemplate="%{y:,.4~g}",
    )
    figure = layout(figure, rangemode="tozero", tickformat="~s")
    if version.frequency == "week":
        figure.update_xaxes(hoverformat="Week of %-d %b %Y")
    return figure


def read_upload(uploaded) -> pd.DataFrame:
    """Return a new file's table. A saved forecast opens at once instead."""
    content = uploaded.getvalue()
    if uploaded.name.lower().endswith(".json"):
        plan = own_data.from_file(content)
        next_turn()
        st.session_state[PLAN] = plan
        st.session_state.pop(EXAMPLE, None)
        st.rerun()
    return own_data.read_table(content, uploaded.name)


def choose(table: pd.DataFrame, plan: Plan | None) -> None:
    """Ask what the columns mean, show what was found, and make the forecast."""
    dates, numbers = own_data.columns(table)
    turn = st.session_state.get(TURN, 0)
    with st.container(border=True, key="card_own_columns"):
        st.subheader("Check what we found")
        left, right = st.columns(2)
        date_column = left.selectbox("Dates are in", dates, key=f"own_dates_{turn}")
        number_column = right.selectbox("Numbers are in", numbers, key=f"own_numbers_{turn}")
        days_first = own_data.day_first(table[date_column])
        if days_first is None:
            sample = table[date_column].dropna().iloc[0]
            days_first = (
                st.radio(
                    f"Dates such as {own_data.clean_name(str(sample).replace('/', '-'))} are",
                    ["Month first", "Day first"],
                    horizontal=True,
                    key=f"own_order_{turn}",
                )
                == "Day first"
            )
        earlier = plan.versions[-1] if plan else None
        kinds = list(KINDS)
        kind = st.radio(
            "What is each number?",
            kinds,
            index=kinds.index(earlier.kind) if earlier else 0,
            format_func=KINDS.get,
            key=f"own_kind_{turn}",
        )
        figures = own_data.check(
            table, date_column, number_column, kind, today(), days_first=days_first
        )
        if earlier and figures.frequency != earlier.frequency:
            raise Problem(
                f"These figures are by {figures.frequency}, and the open forecast is by "
                f"{earlier.frequency}. Start over to use them."
            )
        history = figures.history
        st.markdown(
            f"**{len(history):,} {figures.frequency}s**, from {history.index[0]:%-d %B %Y} to "
            f"{history.index[-1]:%-d %B %Y}. The latest is {number(history.iloc[-1])}."
        )
        for notice in figures.notices:
            st.markdown(f"- {notice}")
        st.line_chart(history, height=180, color=COLOR, x_label="", y_label="")

        left, right = st.columns(2)
        name = plan.name if plan else ""
        if not plan:
            name = left.text_input(
                "Name", own_data.clean_name(number_column), max_chars=80, key=f"own_name_{turn}"
            )
        choices = own_data.AHEAD[figures.frequency]
        ahead = right.selectbox(
            "Forecast",
            list(choices),
            index=1,
            format_func=lambda a: f"The next {a}",
            key="own_ahead",
        )
        if st.button("Make the forecast", type="primary"):
            with st.spinner("Testing methods on your past figures"):
                version = own_data.forecast(figures, choices[ahead], today())
            versions = (*plan.versions, version) if plan else (version,)
            st.session_state[PLAN] = Plan(
                own_data.clean_name(name), versions[-own_data.MOST_VERSIONS :]
            )
            next_turn()
            st.rerun()


def show_plan(plan: Plan) -> None:
    st.header(plan.name)
    if st.session_state.get(EXAMPLE):
        st.info("This is an example. All of its figures are made up.")
    versions = list(range(len(plan.versions)))[::-1]
    chosen = versions[0]
    if len(versions) > 1:
        chosen = st.selectbox(
            "Version",
            versions,
            format_func=lambda n: (
                f"Version {n + 1}, made {plan.versions[n].made:%-d %b %Y}, figures to "
                f"{plan.versions[n].figures.index[-1]:%-d %b %Y}"
            ),
            key=f"own_version_{len(versions)}",
        )
    version, latest = plan.versions[chosen], plan.versions[-1].figures
    values = version.values
    ranged = values["low"].notna().all()
    with st.container(border=True, key="card_own_forecast"):
        st.markdown(f"**{TITLES.get(version.method, 'Forecast')}**")
        st.plotly_chart(chart(version, latest), config={"displayModeBar": False})
        st.caption(
            "The solid colored line is the forecast."
            + (" The shaded area is meant to hold 8 in 10 outcomes." if ranged else "")
        )
        if version.kind == TOTAL:
            together = float(f"{values['mid'].sum():.3g}")
            st.markdown(
                f"Over the {len(values)} {version.frequency}s, that adds up to about "
                f"**{together:,.0f}**."
            )
        st.markdown(version.description)
        since = latest[latest.index.isin(values.index)].dropna()
        if len(since):
            expected = values["mid"].reindex(since.index)
            miss = (since - expected).abs().sum() / max(since.abs().sum(), 1e-9)
            st.markdown(
                f"**How it did:** {len(since)} of these {version.frequency}s have happened. The "
                f"forecast was off by {miss:.0%} on average."
            )
        st.caption(
            "It uses only your past figures. It does not know about your plans, public data or "
            "coming events yet."
        )
    slug = re.sub(r"\W+", "-", plan.name).strip("-").lower() or "forecast"
    with st.container(horizontal=True):
        st.download_button(
            "Save this forecast",
            own_data.to_file(plan),
            file_name=f"{slug}.json",
            mime="application/json",
            type="primary",
            on_click="ignore",
        )
        st.download_button(
            "Download the figures",
            values.round(2).to_csv(index_label=version.frequency, date_format="%Y-%m-%d"),
            file_name=f"{slug}.csv",
            mime="text/csv",
            on_click="ignore",
        )
        st.button("Start over", on_click=start_over)
    st.caption(
        "Save it before you leave, because nothing is kept here. The saved file holds your numbers "
        "and every version. Open it on this page next time, then add newer figures."
    )


def show() -> None:
    st.title("Your own numbers")
    st.caption("Forecast something you count, such as meals served each week")
    st.info(
        "Upload totals only, never records about people. Your file is read on the app's server "
        "and held in memory while this page is open. We do not store it or send it to anyone."
    )
    plan = st.session_state.get(PLAN)
    if plan:
        show_plan(plan)
        if st.session_state.get(EXAMPLE):
            return
        st.subheader("Add newer figures")
    uploaded = st.file_uploader(
        "A spreadsheet with your full history, or a forecast saved from this page"
        if not plan
        else "A spreadsheet with your full history, including the new figures",
        type=["csv", "xlsx", "json"],
        key=f"own_file_{st.session_state.get(TURN, 0)}",
    )
    if not plan:
        st.caption(
            "One column of dates and one of numbers, by day, week, month or quarter. Two years or "
            "more give a better forecast."
        )
        st.button("Try a made-up example", on_click=use_example)
    try:
        table = st.session_state.get(TABLE)
        if uploaded is not None:
            table = read_upload(uploaded)
            st.session_state.pop(TABLE, None)
            st.session_state.pop(EXAMPLE, None)
        if table is not None:
            choose(table, plan)
    except Problem as reason:
        st.warning(str(reason))
    except Exception as error:
        # Only the kind of error, because its text can quote the file.
        logging.error("Could not use an uploaded file: %s", type(error).__name__)
        st.error("This file could not be used. Check that it has one row per date.")
