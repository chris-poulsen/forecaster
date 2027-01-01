"""The Versions view of a forecast's page: every saved version, who ran it and why."""

import logging

import pandas as pd
import streamlit as st

from forecaster.forecasts.record import Case, Forecast, forecast_id
from forecaster.method import METHODS
from forecaster.scenarios import of_saved
from forecaster.targets import TARGETS

TITLES = {method.id: method.title for method in METHODS}


@st.cache_data(ttl=600, show_spinner=False)
def read_all_cases(_store) -> list[Case]:
    return _store.cases()


def case_labels(cases: list[Case]) -> str:
    """Return the labels in the order Base, Without assumptions, U1, U2, D1."""
    order = {"base": 0, "without": 1, "upside": 2, "downside": 3}
    return ", ".join(c.label for c in sorted(cases, key=lambda c: (order[c.kind], c.rank)))


def versions(forecasts: list[Forecast], cases: list[Case]) -> pd.DataFrame:
    """Return a row per version, newest first."""
    replaced = {f.replaces: f.number for f in forecasts if f.replaces}
    return pd.DataFrame(
        {
            "ID": f.id,
            "Status": f"Replaced by {forecast_id(replaced[f.number])}"
            if f.number in replaced
            else "Latest",
            "Description": f.description,
            "Made": f.as_of,
            "Run by": f.run_by,
            "Cases": case_labels([c for c in cases if c.forecast_ref == f.ref]),
            "Data to": TARGETS[f.series].period(f.data_to),
            "Method": TITLES.get(f.method, f.method),
        }
        for f in reversed(forecasts)
    )


def pick(listed: list[str]) -> None:
    """Open the version whose row was chosen."""
    rows = st.session_state["versions_table"].selection.rows
    if rows:
        st.session_state["version_shown"] = listed[rows[0]]


def show(store, forecasts: list[Forecast]) -> None:
    """List the versions of one series."""
    try:
        cases = read_all_cases(store)
    except Exception:
        logging.exception("Could not load forecast versions")
        st.error("The versions could not be loaded. Please try again in a few minutes.")
        return
    st.caption(
        "We save a new version whenever new figures arrive or a decision changes the forecast. "
        "Saved versions never change. Choose a row to see its details."
    )
    table = versions(forecasts, cases)
    with st.container(border=True, key="versions_card"):
        query = st.text_input("Search versions", placeholder="ID, description or name")
        if query.strip():
            text = table["ID"] + " " + table["Description"] + " " + table["Run by"]
            table = table[text.str.lower().str.contains(query.strip().lower(), regex=False)]
        listed = list(table["ID"])
        st.dataframe(
            table,
            hide_index=True,
            on_select=lambda: pick(listed),
            selection_mode="single-row",
            key="versions_table",
            # Who, when and why come first, so they show without scrolling sideways.
            column_order=[
                "ID",
                "Made",
                "Run by",
                "Description",
                "Cases",
                "Status",
                "Data to",
                "Method",
            ],
            column_config={
                "Description": st.column_config.TextColumn(width="medium"),
                "Made": st.column_config.DateColumn(format="D MMM YYYY"),
            },
        )

    by_id = {f.id: f for f in reversed(forecasts) if f.id in set(table["ID"])}
    if not by_id:
        return
    with st.container(border=True, key="version_card"):
        forecast = by_id[st.selectbox("Details of a version", list(by_id), key="version_shown")]
        replaces = forecast_id(forecast.replaces) if forecast.replaces else "nothing"
        st.markdown(
            f"**{forecast.id}** · {forecast.description}  \n"
            f"Run by {forecast.run_by} on {forecast.created:%-d %b %Y at %H:%M} UTC. "
            f"Data read {forecast.data_read_at:%-d %b %Y at %H:%M} UTC. Replaces {replaces}. "
            f"Code version {forecast.code_version[:7]}."
        )
        for case in cases:
            if case.forecast_ref == forecast.ref:
                likely = ""
                if case.kind not in ("base", "without"):
                    found = of_saved(forecast.series, case.title)
                    likely = f" ({found.short if found else 'chance not yet researched'})"
                st.markdown(f"**{case.label}: {case.title}{likely}.** {case.description}")
