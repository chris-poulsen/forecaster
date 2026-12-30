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
fresh.forget_changed_code([ROOT / "app", ROOT / "src"])

import assess_view  # noqa: E402
import assumptions_view  # noqa: E402
import checks_view  # noqa: E402
import compare_view  # noqa: E402
import forecasts_view  # noqa: E402
import how_it_works  # noqa: E402
import library_view  # noqa: E402
import links_view  # noqa: E402
import series_look  # noqa: E402
import stories_view  # noqa: E402
import suggestions_view  # noqa: E402
import upload_view  # noqa: E402
import workspace_view  # noqa: E402

from forecaster import assumptions, dashboard, suggestions, warehouse  # noqa: E402
from forecaster.events import policy, rules  # noqa: E402
from forecaster.forecasts import store as forecast_store  # noqa: E402
from forecaster.outcomes import claims, snap  # noqa: E402
from forecaster.series import bea, bls, medicaid, sources, waivers  # noqa: E402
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
# Streamlit has no setting for filled cards or taller menu links, so these are styled here.
# The media query follows the same OS setting as the themes in .streamlit/config.toml.
STYLE = """
<style>
:root {--card:#ffffff}
@media (prefers-color-scheme: dark) {:root {--card:#191e27}}
[data-testid="stPageLink"] a {min-height:2.75rem; padding:0.25rem 0.75rem}
.st-key-claims_card, .st-key-events_card, .st-key-data_card, .st-key-story_card,
.st-key-phases_card,
.st-key-channels_card, .st-key-uncertain_card, .st-key-story_events_card, .st-key-review_card,
[class*="st-key-compare_card_"], .st-key-versions_card, .st-key-version_card,
.st-key-suggestions_card, [class*="st-key-card_own_"], [class*="st-key-source_card_"],
[data-testid="stMetric"] {background:var(--card)}
.stMainBlockContainer {padding-top:3rem}
</style>
"""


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
        legend={"orientation": "h", "y": 1.12, "x": 1, "xanchor": "right"},
        yaxis={
            "rangemode": "tozero",
            "gridcolor": "rgba(128,128,128,0.18)",
            **({"ticksuffix": "%"} if rate else {"tickformat": "~s"}),
        },
        xaxis={"showgrid": False, "hoverformat": hover},
    )
    return figure


def percent(value: float | None) -> str:
    return "No comparison" if value is None else f"{value:+.1%}"


def moved(series: pd.Series, back: pd.DateOffset, target: Target | None) -> str:
    """Say how the latest value changed: in points for a rate, in percent for a count."""
    if target is None or not target.is_rate:
        return percent(dashboard.change(series, back))
    earlier = series.index[-1] - back
    if earlier not in series.index:
        return "No comparison"
    return f"{series.iloc[-1] - series[earlier]:+.1f} points"


def page_heading(state: str, caption: str) -> str:
    """Draw the state's name beside the date ranges, and return the chosen range."""
    title, picker = st.columns([3, 2], vertical_alignment="bottom")
    title.title(STATES.get(state, "All states"))
    title.caption(caption)
    return (
        picker.segmented_control(
            "Date range", list(RANGES), label_visibility="collapsed", key="range"
        )
        or DEFAULT_RANGE
    )


def events_since(ledger: pd.DataFrame, state: str, start: pd.Timestamp | None) -> pd.DataFrame:
    events = ledger if state == dashboard.ALL_STATES else ledger[ledger["state"] == state]
    return events if start is None else events[events["began"] >= start]


def overview(state: str) -> None:
    loaded = load_or_explain()
    if loaded is None:
        return
    tables, ledger = loaded
    chosen = page_heading(
        state, "Food need and unemployment alongside federal disaster declarations"
    )

    offered = [name for name, measure in MEASURES.items() if measure.table in tables]
    name = (
        st.segmented_control("Measure", offered, default=offered[0], label_visibility="collapsed")
        or offered[0]
    )
    measure = MEASURES[name]
    target = measure.target
    if target:
        series = actual(tables[measure.table], target, state)
    else:
        series = dashboard.total_series(tables[measure.table], state, measure.period)
    if series.empty:
        st.info(f"No {measure.unit} data for this state.")
        return
    latest = series.index[-1]
    months = RANGES[chosen]
    start = series.index[0] if months is None else latest - pd.DateOffset(months=months)
    events = events_since(ledger, state, start)

    weekly = measure.period == "week"
    label = f"Week of {latest:%-d %b %Y}" if weekly else f"{latest:%B %Y}"
    year = pd.DateOffset(weeks=52) if weekly else pd.DateOffset(years=1)
    tiles = st.columns(4)
    latest_text = target.format(series.iloc[-1]) if target else f"{series.iloc[-1]:,.0f}"
    tiles[0].metric(label, latest_text, border=True)
    tiles[1].metric(
        f"Against the {measure.period} before",
        moved(series, measure.step, target),
        border=True,
    )
    tiles[2].metric("Against a year earlier", moved(series, year, target), border=True)
    tiles[3].metric("Events in this range", f"{len(events):,}", border=True)

    with st.container(border=True, key="claims_card"):
        heading, toggle = st.columns([3, 1], vertical_alignment="center")
        heading.subheader(measure.heading)
        average = f"{measure.window}-{measure.period} average"
        smooth = toggle.toggle(average)
        shown = series.rolling(measure.window, min_periods=1).mean() if smooth else series
        line = average.capitalize() if smooth else measure.unit.capitalize()
        st.plotly_chart(
            chart(shown[shown.index >= start], events, measure, line),
            config={"displayModeBar": False},
        )
        st.caption(measure.note)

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


def events_page(state: str) -> None:
    loaded = load_or_explain()
    if loaded is None:
        return
    chosen = page_heading(state, "Disasters, rule changes and other dated events, newest first")
    months = RANGES[chosen]
    start = None if months is None else pd.Timestamp.now() - pd.DateOffset(months=months)
    try:
        federal = federal_rules()
    except Exception:
        # The table does not exist until the first weekly load after it was added.
        logging.exception("Could not load the federal rules")
        federal = []
        st.info("Federal rules are not loaded yet. The weekly data load adds them.")
    events = every_event(loaded[1], federal)
    if state != dashboard.ALL_STATES:
        # A national event affects every state.
        events = events[events["state"].isin([state, dashboard.ALL_STATES])]
    if start is not None:
        events = events[events["began"] >= start]

    with st.container(border=True, key="events_card"):
        st.subheader("Events ledger")
        types = events["type"].value_counts()
        picked = st.pills(
            "Type",
            list(types.index),
            selection_mode="multi",
            format_func=lambda kind: f"{kind} {types[kind]:,}",
        )
        left, right = st.columns(2)
        query = left.text_input("Search events", placeholder="Such as flood or work time limit")
        query = query.strip().lower()
        member_of = sorted({name for names in events["story"] if names for name in names})
        story = right.selectbox(
            "Story", member_of, index=None, placeholder="Any, or none", key="event_story"
        )
        if picked:
            events = events[events["type"].isin(picked)]
        if story:
            events = events[[story in names for names in events["story"]]]
        if query:
            text = events["title"] + " " + events["type"] + " " + events["state"]
            events = events[text.str.lower().str.contains(query, regex=False)]
        ahead = int((events["began"] > pd.Timestamp.now()).sum())
        st.caption(
            f"{len(events):,} events"
            + (f", {ahead} of them still to come" if ahead else "")
            + ". US means the whole country. A blank story means the event stands alone. "
            "Rules show the date first published, which a court or a later rule can change."
        )
        st.dataframe(
            events,
            hide_index=True,
            column_order=["began", "state", "title", "type", "story", "known", "source", "link"],
            column_config={
                "began": st.column_config.DateColumn(
                    "Date", format="D MMM YYYY", help="When it happened or takes effect"
                ),
                "state": "State",
                "title": st.column_config.TextColumn("Event", width="large"),
                "type": "Type",
                "story": st.column_config.ListColumn("Story"),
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
    stories_view.show(state, tables["snap_households"], ledger, approval_store())
    source_note()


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


def covered(series: str) -> set[str]:
    """Return the scenarios that approved assumptions already hold, or none if unreadable."""
    try:
        approved = assumptions_view.approved_now(assumption_store(), series)
    except Exception:
        logging.exception("Could not read the approved assumptions")
        return set()
    return assumptions.overlapped(approved)


def assumptions_page(state: str) -> None:
    loaded = load_or_explain()
    if loaded is None:
        return

    def histories(series: str) -> pd.DataFrame | None:
        return (loaded[0] | (other_histories([series]) if series not in FEATURED else {})).get(
            series
        )

    assumptions_view.show(state, histories, forecasts(), assumption_store(), LINKS["forecast"])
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
    histories = loaded[0] | (other_histories([target.series]) if extra else {})
    workspace_view.show_one(state, histories, forecasts(), LINKS["forecasts"], covered)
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
    compare_view.show(state, read_observations, forecasts(), RANGES, DEFAULT_RANGE)
    source_note()


def how_it_works_page() -> None:
    how_it_works.show(hidden_series())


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


@dataclass(frozen=True)
class Page:
    title: str
    path: str
    show: Callable
    by_state: bool = True
    in_menu: bool = True
    """False for a page reached only from another one."""


# The menu. Add a page here only once it works, so that no entry leads to an empty page.
MENU = {
    ("Analyze", "What happened, and why?"): [
        Page("Overview", "overview", overview),
        Page("Stories", "stories", stories_page),
        Page("Events", "events", events_page),
        Page("Series library", "library", library_page, by_state=False),
        Page("Compare", "compare", compare_page),
        Page("Data suggestions", "suggestions", suggestions_page, by_state=False),
    ],
    ("Forecast", "What could happen next?"): [
        Page("Forecasts", "forecasts", forecasts_page),
        Page("Forecast", "forecast", forecast_page, in_menu=False),
        Page("Assumptions", "assumptions", assumptions_page),
        Page("Event checks", "event-checks", checks_page, by_state=False),
        Page("Series links", "series-links", links_page, by_state=False),
        Page("Your own numbers", "own-numbers", own_numbers_page, by_state=False),
        Page("How it works", "how-it-works", how_it_works_page, by_state=False),
    ],
}

# The menu's pages by their address, for a page that opens another. Filled on each visit.
LINKS = {}


def state_picker() -> str:
    return st.selectbox(
        "State",
        [dashboard.ALL_STATES, *sorted(STATES, key=STATES.get)],
        format_func=lambda code: STATES.get(code, "All states"),
        key="state",
    )


def main() -> None:
    st.set_page_config(page_title="Forecaster", layout="wide")
    st.markdown(STYLE + series_look.STYLE, unsafe_allow_html=True)
    # Streamlit forgets a widget that is not drawn, so keep these choices on every page.
    for choice, first in (
        ("state", dashboard.ALL_STATES),
        ("range", DEFAULT_RANGE),
    ):
        st.session_state[choice] = st.session_state.get(choice, first)

    def body(page: Page) -> Callable:
        # The state is read when the page runs, after the menu has been drawn.
        return lambda: page.show(st.session_state["state"]) if page.by_state else page.show()

    pages = [page for group in MENU.values() for page in group]
    links = {
        page: st.Page(body(page), title=page.title, url_path=page.path, default=page is pages[0])
        for page in pages
    }
    LINKS.update({page.path: link for page, link in links.items()})
    current = st.navigation(list(links.values()), position="hidden")
    with st.sidebar:
        st.markdown("### Forecaster")
        for (heading, question), group in MENU.items():
            st.markdown(f"**{heading}**  \n:small[{question}]")
            for page in group:
                if page.in_menu:
                    st.page_link(links[page])
        if any(page.by_state and links[page] == current for page in pages):
            state_picker()
    current.run()


main()
