"""The Versions page: every saved forecast, who ran it and why."""

import logging

import pandas as pd
import streamlit as st
from forecasts_view import read_forecasts

from forecaster.forecasts import base as base_case
from forecaster.forecasts.record import Case, Forecast, forecast_id

METHODS = {base_case.METHOD: base_case.TITLE}


@st.cache_data(ttl=600, show_spinner=False)
def read_all_cases(_store) -> list[Case]:
    return _store.cases()


def case_labels(cases: list[Case]) -> str:
    """Return the labels in the order Base, U1, U2, D1."""
    order = {"base": 0, "upside": 1, "downside": 2}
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
            "Forecast type": f.forecast_type,
            "Description": f.description,
            "Made": f.as_of,
            "Run by": f.run_by,
            "Cases": case_labels([c for c in cases if c.forecast_ref == f.ref]),
            "Data to": f"{f.data_to:%B %Y}",
            "Method": METHODS.get(f.method, f.method),
        }
        for f in reversed(forecasts)
    )


def show(store) -> None:
    st.title("Versions")
    st.caption("Every saved forecast. A version never changes, and new figures make a new one.")
    try:
        forecasts = read_forecasts(store)
        cases = read_all_cases(store) if forecasts else []
    except Exception:
        logging.exception("Could not load forecast versions")
        st.error(
            "The versions could not be loaded. The weekly data load creates their table, so it "
            "may not exist yet."
        )
        return
    if not forecasts:
        st.info("No forecast has been saved yet. The weekly data load saves one.")
        return

    table = versions(forecasts, cases)
    with st.container(border=True, key="versions_card"):
        types = sorted(table["Forecast type"].unique())
        kind = st.selectbox("Forecast type", ["All types", *types])
        if kind != "All types":
            table = table[table["Forecast type"] == kind]
        query = st.text_input("Search versions", placeholder="ID, description or name")
        if query.strip():
            text = table["ID"] + " " + table["Description"] + " " + table["Run by"]
            table = table[text.str.lower().str.contains(query.strip().lower(), regex=False)]
        st.dataframe(
            table,
            hide_index=True,
            # Who, when and why come first, so they show without scrolling sideways.
            column_order=[
                "ID",
                "Made",
                "Run by",
                "Description",
                "Cases",
                "Status",
                "Forecast type",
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
        forecast = by_id[st.selectbox("Details of a version", list(by_id))]
        replaces = forecast_id(forecast.replaces) if forecast.replaces else "nothing"
        st.markdown(
            f"**{forecast.id}** · {forecast.description}  \n"
            f"Run by {forecast.run_by} on {forecast.created:%-d %b %Y at %H:%M} UTC. "
            f"Data read {forecast.data_read_at:%-d %b %Y at %H:%M} UTC. Replaces {replaces}. "
            f"Code version {forecast.code_version[:7]}."
        )
        for case in cases:
            if case.forecast_ref == forecast.ref:
                st.markdown(f"**{case.label}: {case.title}.** {case.description}")
