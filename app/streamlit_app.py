"""Explore SNAP households, unemployment and FEMA disasters.

Run locally with ``streamlit run app/streamlit_app.py``. With Databricks secrets the app
reads the stored tables. Without them it reads the files saved by
``python -m forecaster.pull``.
"""

import functools
import logging
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import fresh  # noqa: E402

# This has to run before the imports below.
if fresh.forget_changed_code([ROOT / "app", ROOT / "src"]):
    # What the old code kept may lack something that the new code reads.
    st.cache_data.clear()

import assess_view  # noqa: E402
import assumptions_view  # noqa: E402
import checks_view  # noqa: E402
import compare_view  # noqa: E402
import county_view  # noqa: E402
import forecasts_view  # noqa: E402
import home_view  # noqa: E402
import how_it_works  # noqa: E402
import library_view  # noqa: E402
import links_view  # noqa: E402
import map_view  # noqa: E402
import shell  # noqa: E402
import stories_view  # noqa: E402
import suggestions_view  # noqa: E402
import tour  # noqa: E402
import upload_view  # noqa: E402
import workflow_view  # noqa: E402
import workspace_view  # noqa: E402

from forecaster import assumptions, dashboard, suggestions, warehouse  # noqa: E402
from forecaster.events import policy, rules  # noqa: E402
from forecaster.forecasts import store as forecast_store  # noqa: E402
from forecaster.outcomes import claims, snap  # noqa: E402
from forecaster.series import bea, bls, medicaid, saipe, sources, waivers  # noqa: E402
from forecaster.states import STATES  # noqa: E402
from forecaster.stories import load_all as load_stories  # noqa: E402
from forecaster.stories import store  # noqa: E402
from forecaster.targets import (  # noqa: E402
    CLAIMS,
    FEATURED,
    SNAP,
    TARGETS,
    UNEMPLOYMENT,
    Target,
    actual,
    history,
    place,
)

SECRETS = ("DATABRICKS_HOST", "DATABRICKS_HTTP_PATH", "DATABRICKS_TOKEN")
# The length of each date range in months.
RANGES = {"6M": 6, "1Y": 12, "3Y": 36, "10Y": 120, "All": None}
DEFAULT_RANGE = "3Y"


@dataclass(frozen=True)
class Measure:
    table: str
    period: str
    heading: str
    unit: str
    step: pd.DateOffset
    window: int
    note: str
    color: str = "#257de0"
    target: Target | None = None
    """Set for a forecast series, which knows how to add up its states."""


MEASURES = {
    "SNAP households": Measure(
        "snap_households",
        "month",
        "Households receiving SNAP each month",
        "households",
        pd.DateOffset(months=1),
        3,
        "Source: U.S. Department of Agriculture. Recent months are preliminary. February 2019 "
        "is left out because a government shutdown distorted it.",
        SNAP.color,
        SNAP,
    ),
    "Unemployment rate": Measure(
        UNEMPLOYMENT.series,
        "month",
        "Unemployment rate each month",
        "percent",
        pd.DateOffset(months=1),
        3,
        UNEMPLOYMENT.source_note
        + " All states combines the 50 states and DC by their labor force.",
        UNEMPLOYMENT.color,
        UNEMPLOYMENT,
    ),
    "Unemployment claims": Measure(
        "unemployment_claims",
        "week",
        "Initial claims per week",
        "claims",
        pd.DateOffset(weeks=1),
        4,
        "Source: U.S. Department of Labor.",
        "#0f8f8f",
    ),
}
ORANGE = "#d9581a"


def databricks_settings() -> dict | None:
    try:
        return {name: st.secrets[name] for name in SECRETS}
    except (FileNotFoundError, KeyError):
        return None


def connect(settings: dict):
    from databricks import sql

    return sql.connect(
        server_hostname=warehouse.hostname(settings["DATABRICKS_HOST"]),
        http_path=settings["DATABRICKS_HTTP_PATH"],
        access_token=settings["DATABRICKS_TOKEN"],
        _socket_timeout=warehouse.CONNECTION_SECONDS,
        _retry_stop_after_attempts_duration=warehouse.CONNECTION_SECONDS,
    )


def approval_store() -> store.FileStore | store.TableStore:
    settings = databricks_settings()
    if settings:
        return store.TableStore(functools.partial(connect, settings), warehouse.APPROVALS)
    return store.FileStore(ROOT / "data" / "story_approvals.csv")


def source_store() -> suggestions.FileStore | suggestions.TableStore:
    settings = databricks_settings()
    if settings:
        return suggestions.TableStore(
            functools.partial(connect, settings), warehouse.SOURCE_APPROVALS
        )
    return suggestions.FileStore(ROOT / "data" / "source_approvals.csv")


@st.cache_data(ttl=600, show_spinner=False)
def hidden_series() -> frozenset[str]:
    """Return the suggested series to leave out of lists: all, if approvals cannot be read."""
    try:
        found = suggestions.approved(suggestions.load_all(), source_store().read())
    except Exception:
        logging.exception("Could not read the source approvals")
        found = []
    return suggestions.hidden(s.id for s in found)


def forecasts() -> forecast_store.FileStore | forecast_store.TableStore:
    settings = databricks_settings()
    if settings:
        return forecast_store.TableStore(functools.partial(connect, settings), warehouse.SCHEMA)
    return forecast_store.FileStore(ROOT / "data" / "forecasts")


def read_databricks(settings: dict) -> dict[str, pd.DataFrame]:
    columns = {
        "unemployment_claims": "region, week, value",
        "snap_households": "region, month, value",
        "fema_declarations": ", ".join(dashboard.DECLARATION_COLUMNS),
    }
    tables = {}
    with connect(settings) as connection:
        with connection.cursor() as cursor:
            for table, selected in columns.items():
                cursor.execute(f"SELECT {selected} FROM {warehouse.SCHEMA}.{table}")
                names = [column[0] for column in cursor.description]
                rows = [list(row) for row in cursor.fetchall()]
                tables[table] = pd.DataFrame(rows, columns=names)
    return tables


def forecast_histories(observations: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Return the history of each forecast series in the shared table. SNAP has its own."""
    found = {}
    for target in TARGETS.values():
        if target is not SNAP:
            table = history(observations, target)
            if not table.empty:
                found[target.series] = table
    return found


def claims_history(weekly: pd.DataFrame) -> pd.DataFrame:
    """Return the claims table in the shape of a forecast series."""
    return weekly.rename(columns={"week": "month"})


def query_observations(
    settings: dict, series: tuple[str, ...], since: pd.Timestamp | None = None
) -> pd.DataFrame:
    """Read some series from the shared table. ``series`` are ids from the catalogue."""
    listed = ", ".join(f"'{name}'" for name in series)
    recent = f" AND period >= DATE '{since:%Y-%m-%d}'" if since is not None else ""
    with connect(settings) as connection, connection.cursor() as cursor:
        cursor.execute(
            "SELECT series, region, period, value, loaded_at "
            f"FROM {warehouse.SCHEMA}.observations WHERE series IN ({listed}){recent}"
        )
        rows = [list(row) for row in cursor.fetchall()]
    table = pd.DataFrame(rows, columns=["series", "region", "period", "value", "loaded_at"])
    return table.assign(period=pd.to_datetime(table["period"]))


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def local_observations() -> pd.DataFrame:
    """Read every series whose file has been downloaded. The rest are left out."""
    data = ROOT / "data"
    readers = {
        "eta539.csv": lambda path: sources.read_claims(path.parent),
        "snap.zip": lambda path: sources.read_snap(path.parent),
        "bls.json": bls.load,
        "SQINC.zip": lambda path: bea.load(path.parent),
        "medicaid.csv": medicaid.load,
        "waivers": waivers.load,
        "saipe": saipe.load,
    }
    for suggestion in suggestions.load_all():
        readers[f"suggested/{suggestion.id}.csv"] = functools.partial(suggestions.parse, suggestion)
    frames = [
        read(data / name).assign(loaded_at=pd.Timestamp((data / name).stat().st_mtime, unit="s"))
        for name, read in readers.items()
        if (data / name).exists()
    ]
    columns = ["series", "region", "period", "value", "loaded_at"]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=columns)


@st.cache_data(ttl=6 * 3600, max_entries=20, show_spinner="Loading figures")
def read_observations(series: tuple[str, ...], since: pd.Timestamp | None = None) -> pd.DataFrame:
    """Return some series in the shared format, from Databricks or from local files."""
    settings = databricks_settings()
    if settings:
        return query_observations(settings, series, since)
    table = local_observations()
    table = table[table["series"].isin(series)]
    return table if since is None else table[table["period"] >= since]


@st.cache_data(ttl=6 * 3600, max_entries=60, show_spinner="Loading county figures")
def read_counties(series: str, state_number: str) -> pd.DataFrame:
    """Return one series for the counties of one state. Raises if none are loaded at all."""
    settings = databricks_settings()
    if settings:
        with connect(settings) as connection, connection.cursor() as cursor:
            # Both values come from fixed lists, never from what a visitor typed.
            cursor.execute(
                f"SELECT region, period, value FROM {warehouse.SCHEMA}.local_observations "
                f"WHERE series = '{series}' AND region LIKE '{state_number}%'"
            )
            rows = [list(row) for row in cursor.fetchall()]
        table = pd.DataFrame(rows, columns=["region", "period", "value"])
    else:
        path = ROOT / "data" / "local_observations.csv"
        table = pd.read_csv(path, dtype={"region": str})
        mine = (table["series"] == series) & table["region"].str.startswith(state_number)
        table = table.loc[mine, ["region", "period", "value"]]
    return table.assign(period=pd.to_datetime(table["period"]))


def read_shared(settings: dict) -> dict[str, pd.DataFrame]:
    """Read the main forecast series in the shared table. The app still works without it."""
    shared = [t for t in FEATURED.values() if t not in (SNAP, CLAIMS)]
    wanted = tuple(s for t in shared for s in (t.series, t.weight) if s)
    try:
        return forecast_histories(query_observations(settings, wanted))
    except Exception:
        logging.exception("Could not load the shared series")
        return {}


@st.cache_data(ttl=6 * 3600, show_spinner="Loading data. The first visit can take a minute.")
def load() -> tuple[dict[str, pd.DataFrame], pd.DataFrame]:
    """Return the outcome tables by name, and the events ledger."""
    settings = databricks_settings()
    if settings:
        tables = read_databricks(settings)
        declarations = tables.pop("fema_declarations")
        for measure in MEASURES.values():
            if measure.table in tables:
                frame = tables[measure.table]
                frame[measure.period] = pd.to_datetime(frame[measure.period])
        tables |= read_shared(settings)
    else:
        data = ROOT / "data"
        tables = {
            "unemployment_claims": claims.load(data / "eta539.csv"),
            "snap_households": snap.load(data / "snap.zip"),
        }
        if (data / "bls.json").exists():
            tables |= forecast_histories(bls.load(data / "bls.json"))
        if (data / "SQINC.zip").exists():
            tables |= forecast_histories(bea.load(data))
        declarations = pd.read_csv(
            data / "fema_declarations.csv", dtype=str, usecols=dashboard.DECLARATION_COLUMNS
        )
    tables[CLAIMS.series] = claims_history(tables["unemployment_claims"])
    return tables, dashboard.event_ledger(declarations)


def chart(series: pd.Series, events: pd.DataFrame, measure: Measure, name: str) -> go.Figure:
    rate = measure.target is not None and measure.target.is_rate
    figure = go.Figure(
        go.Scatter(
            x=series.index,
            y=series,
            name=name,
            mode="lines",
            line={"color": measure.color, "width": 2},
            fill="tozeroy",
            fillcolor=forecasts_view.shade(measure.color, 0.08),
            hovertemplate=("%{y:.1f}%" if rate else "%{y:,.0f}") + "<extra>" + name + "</extra>",
        )
    )
    marks = dashboard.events_by_period(events, series.index, measure.period)
    figure.add_scatter(
        x=marks["start"],
        y=[0] * len(marks),
        name="Events began",
        mode="markers",
        marker={"color": ORANGE, "size": 8, "line": {"color": "white", "width": 1}},
        customdata=marks["label"],
        hovertemplate="%{customdata}<extra></extra>",
        cliponaxis=False,
    )
    hover = "Week of %-d %b %Y" if measure.period == "week" else "%b %Y"
    figure.update_layout(
        height=360,
        margin={"l": 0, "r": 0, "t": 8, "b": 0},
        hovermode="x unified",
        # See-through, so the card behind shows in both light and dark mode.
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        legend={"orientation": "h", "y": -0.12, "yanchor": "top", "x": 0, "xanchor": "left"},
        yaxis={
            "rangemode": "tozero",
            "gridcolor": "rgba(128,128,128,0.18)",
            **({"ticksuffix": "%"} if rate else {"tickformat": "~s"}),
        },
        xaxis={"showgrid": False, "hoverformat": hover},
    )
    return figure


def events_since(ledger: pd.DataFrame, state: str, start: pd.Timestamp | None) -> pd.DataFrame:
    events = ledger if state == dashboard.ALL_STATES else ledger[ledger["state"] == state]
    return events if start is None else events[events["began"] >= start]


def sentence(measure: Measure, series: pd.Series, state: str) -> str:
    """Say where a measure stands and how it moved in a year, in one line."""
    latest, weekly = series.index[-1], measure.period == "week"
    target = measure.target or TARGETS[CLAIMS.series]
    when = f"the week of {latest:%-d %B %Y}" if weekly else f"{latest:%B %Y}"
    figure = shell.in_words(target, series.iloc[-1])
    unit = "" if target.is_rate else f" {measure.unit}"
    text = f"{place(state)}: **{figure}{unit}** in {when}"
    before = series.get(latest - (pd.DateOffset(weeks=52) if weekly else pd.DateOffset(years=1)))
    if before:
        text += f", {shell.moved(target, series.iloc[-1], before)} a year earlier"
    return text + "."


def story_on_chart(figure: go.Figure, title: str, start: pd.Timestamp, end: pd.Timestamp) -> None:
    """Shade a story's phases behind the line, stronger when they are more serious."""
    _, found = stories_view.in_order()
    starts = [pd.Timestamp(phase.starts) for phase in found[title]]
    for phase, begins, ends in zip(found[title], starts, [*starts[1:], end], strict=True):
        if ends > start and begins < end:
            figure.add_vrect(
                x0=max(begins, start),
                x1=min(ends, end),
                fillcolor=forecasts_view.shade(ORANGE, stories_view.SHADES[phase.name] * 0.45),
                line_width=0,
                layer="below",
            )


def overview(state: str) -> None:
    loaded = load_or_explain()
    if loaded is None:
        return
    tables, ledger = loaded
    offered = [name for name, measure in MEASURES.items() if measure.table in tables]
    name = (
        st.segmented_control("Measure", offered, default=offered[0], label_visibility="collapsed")
        or offered[0]
    )
    measure = MEASURES[name]
    picked = county_view.pick(measure.table, state, read_counties)
    if picked:
        months = months_shown()
        latest = picked[1]["period"].max()
        since = None if months is None else latest - pd.DateOffset(months=months)
        county_view.history(measure.table, *picked, measure.heading, since, measure.color)
        source_note()
        return
    if measure.target:
        series = actual(tables[measure.table], measure.target, state)
    else:
        series = dashboard.total_series(tables[measure.table], state, measure.period)
    if series.empty:
        st.info(f"No {measure.unit} data for this state.")
        return
    latest = series.index[-1]
    months = months_shown()
    start = series.index[0] if months is None else latest - pd.DateOffset(months=months)
    start = max(start, series.index[0])
    events = events_since(ledger, state, start)

    st.subheader(sentence(measure, series, state), anchor=False)
    stories, found = stories_view.in_order()
    title = st.pills(
        "Shade a major event behind the line",
        list(stories),
        key="story_on_chart",
        help="Shades when the event was under way, darker when it was more serious.",
    )
    wide, side = st.columns([3, 1], gap="medium") if title else (st.container(), None)
    with wide, st.container(border=True, key="claims_card"):
        heading, options = st.columns([1, 1], vertical_alignment="center")
        heading.markdown(f"**{measure.heading}**")
        average = f"{measure.window}-{measure.period} average"
        with options.container(horizontal=True, horizontal_alignment="right"):
            smooth = st.toggle(average)
            # With every state together the dots run into a solid band.
            dots = st.toggle(
                "Disasters",
                value=state != dashboard.ALL_STATES,
                key=f"dots_{'all' if state == dashboard.ALL_STATES else 'one'}",
                help=f"{len(events):,} FEMA declarations began in these dates.",
            )
        shown = series.rolling(measure.window, min_periods=1).mean() if smooth else series
        line = average.capitalize() if smooth else measure.unit.capitalize()
        figure = chart(
            shown[shown.index >= start], events if dots else events.iloc[:0], measure, line
        )
        if title:
            story_on_chart(figure, title, start, latest)
        st.plotly_chart(figure, config={"displayModeBar": False})
        st.caption(measure.note)
    if side:
        with side, st.container(border=True, key="story_side_card"):
            st.markdown(f"**{title}**")
            now = found[title][-1]
            shell.badge(now.name.capitalize(), "off", help=stories_view.MEANINGS[now.name])
            st.markdown(stories[title].summary)
            st.caption("Moving together does not prove that one caused the other.")
            st.page_link(
                LINKS["stories"],
                label="Read its timeline",
                icon=":material/arrow_forward:",
                query_params={stories_view.PARAMETER: stories[title].id},
            )
    source_note()


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def federal_rules() -> list[rules.Rule]:
    """Return the federal nutrition rules. Raises if they are not stored yet."""
    settings = databricks_settings()
    if not settings:
        return rules.load(ROOT / "data" / "federal_rules.json")
    with connect(settings) as connection, connection.cursor() as cursor:
        cursor.execute(
            f"SELECT id, published, starts, kind, title FROM {warehouse.SCHEMA}.federal_rules"
        )
        return [rules.Rule(*row) for row in cursor.fetchall()]


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def every_event(declarations: pd.DataFrame, federal: list[rules.Rule]) -> pd.DataFrame:
    return dashboard.all_events(declarations, load_stories(), policy.load(), federal)


def known_events(ledger: pd.DataFrame) -> tuple[pd.DataFrame, bool]:
    """Return every event, and whether the federal rules are among them."""
    try:
        return every_event(ledger, federal_rules()), True
    except Exception:
        # The table does not exist until the first weekly load after it was added.
        logging.exception("Could not load the federal rules")
        return every_event(ledger, []), False


def events_page(state: str) -> None:
    loaded = load_or_explain()
    if loaded is None:
        return
    st.markdown("Disasters, rule changes and other dated events, newest first.")
    months = months_shown()
    start = None if months is None else pd.Timestamp.now() - pd.DateOffset(months=months)
    events, complete = known_events(loaded[1])
    if not complete:
        st.info("Federal rules are not loaded yet. The weekly data load adds them.")
    if state != dashboard.ALL_STATES:
        # A national event affects every state.
        events = events[events["state"].isin([state, dashboard.ALL_STATES])]
    if start is not None:
        events = events[events["began"] >= start]

    with st.container(border=True, key="events_card"):
        types = events["type"].value_counts()
        picked = st.pills(
            "Type",
            list(types.index),
            selection_mode="multi",
            format_func=lambda kind: f"{kind} {types[kind]:,}",
        )
        left, right = st.columns(2)
        query = left.text_input(
            "Search events",
            placeholder="Such as flood or work time limit",
            icon=":material/search:",
        )
        query = query.strip().lower()
        member_of = sorted({name for names in events["story"] if names for name in names})
        story = right.selectbox(
            "Part of a major event", member_of, index=None, placeholder="Any", key="event_story"
        )
        if picked:
            events = events[events["type"].isin(picked)]
        if story:
            events = events[[story in names for names in events["story"]]]
        if query:
            text = events["title"] + " " + events["type"] + " " + events["state"]
            events = events[text.str.lower().str.contains(query, regex=False)]
        ahead = len(dashboard.to_come(events, pd.Timestamp.now()))
        st.caption(
            f"{len(events):,} events"
            + (f", {ahead} of them still to come" if ahead else "")
            + ". US means the whole country. A blank event timeline means the event stands alone. "
            "Rules show the date first published, which a court or a later rule can change."
        )
        st.dataframe(
            events,
            hide_index=True,
            column_order=[
                "began",
                "state",
                "title",
                "status",
                "type",
                "story",
                "known",
                "source",
                "link",
            ],
            column_config={
                "began": st.column_config.DateColumn(
                    "Date", format="D MMM YYYY", help="When it happened or takes effect"
                ),
                "state": "State",
                "title": st.column_config.TextColumn("Event", width=360),
                "status": st.column_config.TextColumn(
                    "Status",
                    width=185,
                    help="Whether a later rule replaced this date before it came",
                ),
                "type": "Type",
                "story": st.column_config.ListColumn("Event timeline"),
                "known": st.column_config.DateColumn(
                    "Public from", format="D MMM YYYY", help="When people could first know of it"
                ),
                "source": "Source",
                "link": st.column_config.LinkColumn("Link", display_text="Open"),
            },
        )

    source_note()


def stories_page(state: str) -> None:
    loaded = load_or_explain()
    if loaded is None:
        return
    tables, ledger = loaded
    stories_view.show(state, tables["snap_households"], ledger)
    source_note()


def reviews_page() -> None:
    stories_view.reviews(approval_store(), LINKS["stories"])


# Enough for the small charts, and for a change over a year.
RECENT_YEARS = 5


def other_histories(series: list[str], since: pd.Timestamp | None = None) -> dict:
    """Return the histories of forecast series that are not read when the app starts."""
    if not series:
        return {}
    try:
        return forecast_histories(read_observations(tuple(series), since))
    except Exception:
        logging.exception("Could not load the other forecast series")
        st.warning("Some figures could not be read. Try again in a few minutes.")
        return {}


def forecasts_page(state: str) -> None:
    loaded = load_or_explain()
    if loaded is None:
        return
    hidden = hidden_series()
    others = [series for series in TARGETS if series not in FEATURED and series not in hidden]
    # A date without a time, so that the reading can be kept for the day.
    since = pd.Timestamp.now().normalize() - pd.DateOffset(years=RECENT_YEARS)
    histories = other_histories(others, since) | loaded[0]
    workspace_view.show_list(state, histories, forecasts(), LINKS["forecast"], hidden)
    source_note()


def assumption_store() -> assumptions.FileStore | assumptions.TableStore:
    settings = databricks_settings()
    if settings:
        return assumptions.TableStore(functools.partial(connect, settings), warehouse.SCHEMA)
    return assumptions.FileStore(ROOT / "data" / "assumptions")


def assumptions_page() -> None:
    assumptions_view.show(assumption_store(), LINKS["assumptions"], LINKS["forecast"])


def decision_stores() -> dict:
    return {
        "scenarios": forecasts(),
        "assumptions": assumption_store(),
        "sources": source_store(),
        "stories": approval_store(),
    }


def home_page(state: str) -> None:
    loaded = load_or_explain()
    if loaded is None:
        return
    events, _ = known_events(loaded[1])
    home_view.show(state, loaded[0], events, decision_stores(), LINKS, hidden_series())
    source_note()


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def stored_scorecards() -> pd.DataFrame:
    """Return the scorecards from the last weekly load. Raises if there are none yet."""
    with connect(databricks_settings()) as connection, connection.cursor() as cursor:
        cursor.execute(f"SELECT link, run_on, card FROM {warehouse.SCHEMA}.event_scorecards")
        return pd.DataFrame(
            [list(row) for row in cursor.fetchall()], columns=["link", "run_on", "card"]
        )


def checks_page() -> None:
    cards = None
    if databricks_settings():
        try:
            cards = stored_scorecards()
        except Exception:
            # The table does not exist until the first weekly load after it was added.
            logging.exception("Could not load the event scorecards")
            st.info(
                "The latest results are not loaded yet, so these are older ones that cover fewer "
                "series. The weekly data load adds the rest."
            )
    checks_view.show(cards, assumption_store(), LINKS["assumptions"])


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def stored_links() -> pd.DataFrame:
    """Return the link results from the last weekly load. Raises if there are none yet."""
    with connect(databricks_settings()) as connection, connection.cursor() as cursor:
        cursor.execute(f"SELECT link, run_on, score FROM {warehouse.SCHEMA}.series_links")
        return pd.DataFrame(
            [list(row) for row in cursor.fetchall()], columns=["link", "run_on", "score"]
        )


def links_page() -> None:
    found = None
    if databricks_settings():
        try:
            found = stored_links()
        except Exception:
            # The table does not exist until the first weekly load after it was added.
            logging.exception("Could not load the links between series")
            st.info(
                "The latest results are not loaded yet, so these are older ones that cover fewer "
                "series. The weekly data load adds the rest."
            )
    links_view.show(found)


def forecast_page(state: str) -> None:
    loaded = load_or_explain()
    if loaded is None:
        return
    target = workspace_view.opened()
    extra = target is not None and target.series not in FEATURED
    if target is not None:
        picked = county_view.pick(target.series, state, read_counties)
        if picked:
            county_view.forecast(target, *picked)
            source_note()
            return
    histories = loaded[0] | (other_histories([target.series]) if extra else {})
    workflow_view.show(
        state, histories, forecasts(), assumption_store(), LINKS["forecasts"], LINKS["assumptions"]
    )
    source_note()


def library_page() -> None:
    library_view.show(read_observations, LINKS["compare"], hidden_series())


def suggestions_page() -> None:
    suggestions_view.show(source_store(), hidden_series.clear)


@st.cache_resource
def claude() -> assess_view.Claude | None:
    """Return a way to ask Claude, or None without a key. It is shared, to limit use by day."""
    try:
        key = st.secrets["ANTHROPIC_API_KEY"]
    except (FileNotFoundError, KeyError):
        return None
    from anthropic import Anthropic

    client = Anthropic(api_key=key, timeout=240, max_retries=1)
    return assess_view.Claude(client.beta.messages.create)


def own_numbers_page() -> None:
    upload_view.show(read_observations, hidden_series(), claude())


def compare_page(state: str) -> None:
    compare_view.show(state, read_observations, forecasts(), months_shown())
    source_note()


def map_page(state: str) -> None:
    map_view.show(state, read_observations, read_counties, hidden_series())
    source_note()


def how_it_works_page() -> None:
    try:
        saved = len(forecasts_view.read_forecasts(forecasts()))
    except Exception:
        logging.exception("Could not count the saved forecasts")
        saved = 0
    how_it_works.show(hidden_series(), saved)


def load_or_explain() -> tuple[dict[str, pd.DataFrame], pd.DataFrame] | None:
    try:
        return load()
    except Exception:
        logging.exception("Could not load data")
        st.error("The data could not be loaded. Please try again in a few minutes.")
        return None


def source_note() -> None:
    source = "Databricks" if databricks_settings() else "local files"
    st.caption(
        f"Data from {source}. This product uses the Federal Emergency Management Agency's "
        "OpenFEMA API, but is not endorsed by FEMA."
    )


def months_shown() -> int | None:
    """Return the length of the date range chosen in the header, or None for everything."""
    return RANGES[st.session_state.get("range") or DEFAULT_RANGE]


@dataclass(frozen=True)
class Page:
    title: str
    """The short name on its tab."""
    path: str
    show: Callable
    by_state: bool = True
    ranged: bool = False
    """Whether the header offers a date range."""
    tab: str = ""
    """The tab it is under, when that differs from its title. Pages can share one."""
    in_tabs: bool = True
    """False for a page reached only from another one."""
    heading: str = ""
    """The title at the top of the page. It has to make sense to someone who starts here."""


@dataclass(frozen=True)
class Area:
    title: str
    icon: str
    pages: tuple[Page, ...]


# The menu. Add a page here only once it works, so that no entry leads to an empty page.
MENU = (
    Area(
        "Home",
        ":material/home:",
        (Page("Home", "home", home_page, heading="Where things stand today"),),
    ),
    Area(
        "Learn",
        ":material/monitoring:",
        (
            Page(
                "Trends",
                "overview",
                overview,
                ranged=True,
                heading="SNAP and unemployment: how they have changed",
            ),
            Page(
                "Compare",
                "compare",
                compare_page,
                ranged=True,
                heading="Compare public figures side by side",
            ),
            Page(
                "Map",
                "map",
                map_page,
                heading="Public figures on a map",
            ),
            Page(
                "Event timelines",
                "stories",
                stories_page,
                heading="Major events that may affect SNAP",
            ),
            Page(
                "All events",
                "events",
                events_page,
                ranged=True,
                heading="Disasters, rule changes and other dated events",
            ),
            Page(
                "Events",
                "event-checks",
                checks_page,
                by_state=False,
                tab="What affects what",
                heading="Which kinds of events really change the figures?",
            ),
            Page(
                "Other figures",
                "series-links",
                links_page,
                by_state=False,
                tab="What affects what",
                heading="Does one figure help forecast another?",
            ),
            Page(
                "Data library",
                "library",
                library_page,
                by_state=False,
                heading="All the public figures we collect",
            ),
        ),
    ),
    Area(
        "Research",
        ":material/travel_explore:",
        (
            Page(
                "Open questions",
                "assumptions",
                assumptions_page,
                by_state=False,
                heading="Open questions behind the forecasts",
            ),
            Page(
                "Timeline reviews",
                "story-reviews",
                reviews_page,
                by_state=False,
                heading="Check the event timelines that AI wrote",
            ),
            Page(
                "New data sources",
                "suggestions",
                suggestions_page,
                by_state=False,
                heading="New public data that AI suggests adding",
            ),
        ),
    ),
    Area(
        "Forecast",
        ":material/trending_up:",
        (
            Page(
                "All forecasts",
                "forecasts",
                forecasts_page,
                heading="Forecasts of public figures",
            ),
            Page(
                "Your own numbers",
                "own-numbers",
                own_numbers_page,
                by_state=False,
                heading="Forecast your own numbers",
            ),
            Page("One forecast", "forecast", forecast_page, in_tabs=False),
        ),
    ),
)
HELP = Page(
    "How it works",
    "how-it-works",
    how_it_works_page,
    by_state=False,
    heading="How the forecasts are made",
)

# Every page by its address, for a page that opens another. Filled on each visit.
LINKS = {}


def state_picker() -> None:
    st.selectbox(
        "State",
        [dashboard.ALL_STATES, *sorted(STATES, key=STATES.get)],
        format_func=lambda code: STATES.get(code, "All states"),
        key="state",
        label_visibility="collapsed",
        width=190,
    )


def area_links(kind: str, current: Area | None) -> None:
    for area in MENU:
        with st.container(key=shell.keyed(kind, area.title, area is current)):
            st.page_link(
                LINKS[area.pages[0].path], label=area.title, icon=area.icon, width="stretch"
            )


def header(page: Page) -> None:
    """Draw the bar that stays in view: what this is, and the choices that apply to it."""
    target = workspace_view.opened() if page.path == "forecast" else None
    st.set_page_config(page_title=f"{target.name if target else page.title} · Forecaster")
    with st.container(key="bar", horizontal=True, vertical_alignment="center"):
        with st.container(key=f"heading_{target.series if target else 'page'}", width="stretch"):
            st.title(
                f"{target.icon} {target.name} forecast" if target else page.heading or page.title,
                anchor=False,
            )
        if page.ranged:
            st.segmented_control(
                "Date range",
                list(RANGES),
                label_visibility="collapsed",
                key="range",
                width="content",
            )
        if page.by_state:
            state_picker()
        if not tour.running():
            with st.container(key="start_tour", width="content"):
                tour.button()
        if page is not HELP:
            with st.container(key="help", width="content"):
                st.page_link(LINKS[HELP.path], label="How it works", icon=":material/help:")


def tabs(area: Area, page: Page) -> None:
    """Draw the pages of an area, and under them those that share the open tab."""
    shown = [one for one in area.pages if one.in_tabs]
    if page not in shown or len(shown) == 1:
        return
    first = {one.tab or one.title: one for one in reversed(shown)}
    with st.container(key="tabs", horizontal=True):
        for name in dict.fromkeys(one.tab or one.title for one in shown):
            with st.container(
                key=shell.keyed("tab", name, name == (page.tab or page.title)), width="content"
            ):
                st.page_link(LINKS[first[name].path], label=name)
    if page.tab:
        with st.container(key="more", horizontal=True):
            for one in (one for one in shown if one.tab == page.tab):
                with st.container(
                    key=shell.keyed("tab", f"sub {one.title}", one is page), width="content"
                ):
                    st.page_link(LINKS[one.path], label=one.title)


def main() -> None:
    st.set_page_config(page_title="Forecaster", page_icon=str(shell.ICON), layout="wide")
    st.markdown(shell.STYLE + shell.series_styles(), unsafe_allow_html=True)
    # Streamlit forgets a widget that is not drawn, so keep these choices on every page.
    for choice, first in (
        ("state", dashboard.ALL_STATES),
        ("range", DEFAULT_RANGE),
        (shell.NAME, ""),
    ):
        st.session_state[choice] = st.session_state.get(choice) or first

    def body(page: Page) -> Callable:
        # The state is read when the page runs, after the header has been drawn.
        return lambda: page.show(st.session_state["state"]) if page.by_state else page.show()

    pages = {page.path: page for area in MENU for page in area.pages} | {HELP.path: HELP}
    LINKS.update(
        {
            path: st.Page(body(page), title=page.title, url_path=path, default=path == "home")
            for path, page in pages.items()
        }
    )
    opened = st.navigation(list(LINKS.values()), position="hidden")
    tour.follow(LINKS)
    page = next(pages[path] for path, link in LINKS.items() if link == opened)
    area = next((area for area in MENU if page in area.pages), None)
    if page.by_state:
        shell.sync_state()
    with st.sidebar:
        shell.brand()
        area_links("area", area)
    header(page)
    if area:
        tabs(area, page)
    opened.run()
    tour.show(page.path)
    # The same links along the bottom of a phone, where the side menu does not fit.
    with st.container(key="places", horizontal=True):
        area_links("place", area)


main()
