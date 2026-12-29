"""The Data page: every series the project loads, read from the catalogue."""

import pandas as pd
import streamlit as st
from how_it_works import AREAS, UPDATED

from forecaster.series import CATALOGUE


def catalogue_table() -> pd.DataFrame:
    """Return a row per series, grouped by what it is about."""
    rows = [
        {
            "Series": series.name,
            "About": series.category.capitalize(),
            "Updated": UPDATED[series.frequency],
            "Published after": f"{series.lag_days} days" if series.lag_days else "No delay",
            "Detail": AREAS[series.area],
            "Source": series.source.split(", ")[0],
            "Terms": series.terms_url,
        }
        for series in CATALOGUE.values()
    ]
    return pd.DataFrame(rows).sort_values(["About", "Series"], ignore_index=True)


def show() -> None:
    st.title("Data")
    st.caption("Every series this project loads. All of it is public.")
    with st.container(border=True, key="data_card"):
        st.dataframe(
            catalogue_table(),
            hide_index=True,
            height="content",
            column_config={
                "Series": st.column_config.TextColumn(width="large"),
                "Terms": st.column_config.LinkColumn(display_text="Read"),
            },
        )
        st.caption(
            "Published after is a cautious allowance, counted from the end of the week, month, "
            "quarter or year. Overview charts SNAP households, the unemployment rate and "
            "unemployment claims. The other series are stored but not charted yet."
        )
