"""Explore unemployment claims and FEMA disasters.

Run locally with ``streamlit run app/streamlit_app.py``. With Databricks secrets the app
reads the stored tables. Without them it reads the files saved by
``python -m forecaster.pull``.
"""

import logging
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from forecaster import dashboard, warehouse  # noqa: E402
from forecaster.outcomes import claims  # noqa: E402

SECRETS = ("DATABRICKS_HOST", "DATABRICKS_HTTP_PATH", "DATABRICKS_TOKEN")
RANGES = {"6M": 26, "1Y": 52, "3Y": 156, "10Y": 520, "All": None}
BLUE, ORANGE = "#257de0", "#d9581a"
# Streamlit has no setting for a pill switch or white cards, so these are styled here.
STYLE = """
<style>
.st-key-mode [role="radiogroup"] {background:#eceef2; border-radius:999px; padding:4px; gap:4px}
.st-key-mode button {flex:1; border:0 !important; border-radius:999px !important;
  background:transparent}
.st-key-mode button[aria-checked="true"] {background:#14181f !important}
.st-key-mode button[aria-checked="true"] p {color:#ffffff}
.st-key-claims_card, .st-key-events_card, [data-testid="stMetric"] {background:#ffffff}
.stMainBlockContainer {padding-top:3rem}
</style>
"""
STATES = dict(
    pair.split(":")
    for pair in (
        "AL:Alabama,AK:Alaska,AZ:Arizona,AR:Arkansas,CA:California,CO:Colorado,CT:Connecticut,"
        "DE:Delaware,DC:District of Columbia,FL:Florida,GA:Georgia,HI:Hawaii,ID:Idaho,"
        "IL:Illinois,IN:Indiana,IA:Iowa,KS:Kansas,KY:Kentucky,LA:Louisiana,ME:Maine,"
        "MD:Maryland,MA:Massachusetts,MI:Michigan,MN:Minnesota,MS:Mississippi,MO:Missouri,"
        "MT:Montana,NE:Nebraska,NV:Nevada,NH:New Hampshire,NJ:New Jersey,NM:New Mexico,"
        "NY:New York,NC:North Carolina,ND:North Dakota,OH:Ohio,OK:Oklahoma,OR:Oregon,"
        "PA:Pennsylvania,PR:Puerto Rico,RI:Rhode Island,SC:South Carolina,SD:South Dakota,"
        "TN:Tennessee,TX:Texas,UT:Utah,VT:Vermont,VI:Virgin Islands,VA:Virginia,"
        "WA:Washington,WV:West Virginia,WI:Wisconsin,WY:Wyoming"
    ).split(",")
)


def databricks_settings() -> dict | None:
    try:
        return {name: st.secrets[name] for name in SECRETS}
    except (FileNotFoundError, KeyError):
        return None


def read_databricks(settings: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    from databricks import sql

    columns = ", ".join(dashboard.DECLARATION_COLUMNS)
    queries = (
        f"SELECT region, week, value FROM {warehouse.SCHEMA}.unemployment_claims",
        f"SELECT {columns} FROM {warehouse.SCHEMA}.fema_declarations",
    )
    tables = []
    with sql.connect(
        server_hostname=warehouse.hostname(settings["DATABRICKS_HOST"]),
        http_path=settings["DATABRICKS_HTTP_PATH"],
        access_token=settings["DATABRICKS_TOKEN"],
        _socket_timeout=warehouse.CONNECTION_SECONDS,
        _retry_stop_after_attempts_duration=warehouse.CONNECTION_SECONDS,
    ) as connection:
        with connection.cursor() as cursor:
            for query in queries:
                cursor.execute(query)
                names = [column[0] for column in cursor.description]
                tables.append(pd.DataFrame([list(r) for r in cursor.fetchall()], columns=names))
    return tables[0], tables[1]


@st.cache_data(ttl=6 * 3600, show_spinner="Loading data. The first visit can take a minute.")
def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return the claims table and the events ledger."""
    settings = databricks_settings()
    if settings:
        outcomes, declarations = read_databricks(settings)
        outcomes["week"] = pd.to_datetime(outcomes["week"])
    else:
        outcomes = claims.load(ROOT / "data" / "eta539.csv")
        declarations = pd.read_csv(
            ROOT / "data" / "fema_declarations.csv",
            dtype=str,
            usecols=dashboard.DECLARATION_COLUMNS,
        )
    return outcomes, dashboard.event_ledger(declarations)


def chart(series: pd.Series, events: pd.DataFrame, smooth: bool) -> go.Figure:
    name = "4-week average" if smooth else "Initial claims"
    figure = go.Figure(
        go.Scatter(
            x=series.index,
            y=series,
            name=name,
            mode="lines",
            line={"color": BLUE, "width": 2},
            fill="tozeroy",
            fillcolor="rgba(37,125,224,0.08)",
            hovertemplate="%{y:,.0f}<extra>" + name + "</extra>",
        )
    )
    marks = dashboard.events_by_week(events, series.index)
    figure.add_scatter(
        x=marks["week"],
        y=[0] * len(marks),
        name="Events began",
        mode="markers",
        marker={"color": ORANGE, "size": 8, "line": {"color": "white", "width": 1}},
        customdata=marks["label"],
        hovertemplate="%{customdata}<extra></extra>",
        cliponaxis=False,
    )
    figure.update_layout(
        height=360,
        margin={"l": 0, "r": 0, "t": 8, "b": 0},
        hovermode="x unified",
        plot_bgcolor="white",
        paper_bgcolor="white",
        legend={"orientation": "h", "y": 1.12, "x": 1, "xanchor": "right"},
        yaxis={"rangemode": "tozero", "gridcolor": "#eef0f3", "tickformat": "~s"},
        xaxis={"showgrid": False, "hoverformat": "Week of %-d %b %Y"},
    )
    return figure


def percent(value: float | None) -> str:
    return "No comparison" if value is None else f"{value:+.1%}"


def analyze(outcomes: pd.DataFrame, ledger: pd.DataFrame, state: str) -> None:
    title, picker = st.columns([3, 2], vertical_alignment="bottom")
    title.title(STATES.get(state, "All states"))
    title.caption("Unemployment claims and federal disaster declarations")
    chosen = (
        picker.segmented_control(
            "Date range", list(RANGES), default="3Y", label_visibility="collapsed"
        )
        or "3Y"
    )

    series = dashboard.claims_series(outcomes, state)
    if series.empty:
        st.info("No claims data for this state.")
        return
    weeks = RANGES[chosen]
    start = series.index[0 if weeks is None else max(len(series) - weeks, 0)]
    events = ledger if state == dashboard.ALL_STATES else ledger[ledger["state"] == state]
    events = events[events["began"] >= start]

    tiles = st.columns(4)
    tiles[0].metric(f"Week of {series.index[-1]:%-d %b %Y}", f"{series.iloc[-1]:,.0f}", border=True)
    tiles[1].metric("Against the week before", percent(dashboard.change(series, 1)), border=True)
    tiles[2].metric("Against a year earlier", percent(dashboard.change(series, 52)), border=True)
    tiles[3].metric("Events in this range", f"{len(events):,}", border=True)

    with st.container(border=True, key="claims_card"):
        heading, toggle = st.columns([3, 1], vertical_alignment="center")
        heading.subheader("Initial claims per week")
        smooth = toggle.toggle("4-week average")
        shown = series.rolling(4, min_periods=1).mean() if smooth else series
        st.plotly_chart(chart(shown[start:], events, smooth), config={"displayModeBar": False})

    with st.container(border=True, key="events_card"):
        st.subheader("Events ledger")
        types = events["type"].value_counts()
        picked = st.pills(
            "Type",
            list(types.index),
            selection_mode="multi",
            format_func=lambda kind: f"{kind} {types[kind]:,}",
        )
        query = st.text_input("Search events", placeholder="Name, type or state").strip().lower()
        if picked:
            events = events[events["type"].isin(picked)]
        if query:
            text = events["title"] + " " + events["type"] + " " + events["state"]
            events = events[text.str.lower().str.contains(query, regex=False)]
        st.caption(f"{len(events):,} events. A blank county count means statewide.")
        st.dataframe(
            events,
            hide_index=True,
            column_order=["began", "state", "title", "type", "counties", "declared"],
            column_config={
                "began": st.column_config.DateColumn("Began", format="D MMM YYYY"),
                "state": "State",
                "title": st.column_config.TextColumn("Event", width="large"),
                "type": "Type",
                "counties": "Counties",
                "declared": st.column_config.DateColumn("Declared", format="D MMM YYYY"),
            },
        )


def main() -> None:
    st.set_page_config(page_title="Forecaster", layout="wide")
    st.markdown(STYLE, unsafe_allow_html=True)
    with st.sidebar:
        st.markdown("### Forecaster")
        mode = (
            st.segmented_control(
                "Mode",
                ["Analyze", "Forecast"],
                default="Analyze",
                label_visibility="collapsed",
                width="stretch",
                key="mode",
            )
            or "Analyze"
        )

    if mode == "Forecast":
        st.title("Forecast")
        st.info("Coming in a later version.")
        return

    try:
        outcomes, ledger = load()
    except Exception:
        logging.exception("Could not load data")
        st.error("The data could not be loaded. Please try again in a few minutes.")
        return

    with st.sidebar:
        state = st.selectbox(
            "State",
            [dashboard.ALL_STATES, *sorted(STATES, key=STATES.get)],
            format_func=lambda code: STATES.get(code, "All states"),
        )
        source = "Databricks" if databricks_settings() else "local files"
        st.caption(
            f"Data from {source}. This product uses the Federal Emergency Management Agency's "
            "OpenFEMA API, but is not endorsed by FEMA. Claims: U.S. Department of Labor."
        )
    analyze(outcomes, ledger, state)


main()
