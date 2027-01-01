"""Home: where the main figures stand, what waits for a person, and what is coming up."""

from datetime import UTC, date, datetime

import answers as decided
import pandas as pd
import shell
import stories_view
import streamlit as st
import suggestions_view
import tour

from forecaster import assumptions, dashboard, scenarios, suggestions
from forecaster.stories import load_all as load_stories
from forecaster.targets import FEATURED, TARGETS, Target, actual

SPARK_YEARS = 3
MOST_EVENTS = 6
WAITING = ("Waiting", "Changed", "Needs", "Approved, but", "In the base, ")
"""How the status of an assumption starts when it needs a person."""


def tile(target: Target, state: str, outcomes: pd.DataFrame | None, page) -> None:
    with st.container(border=True, height="stretch", key=f"tile_home_{target.series}_card"):
        series = pd.Series(dtype=float) if outcomes is None else actual(outcomes, target, state)
        st.page_link(
            page, label=target.name, icon=target.icon, query_params={"series": target.series}
        )
        if series.empty:
            st.caption("No figures here yet.")
            return
        when = target.period(series.index[-1])
        st.metric(
            when[0].upper() + when[1:],
            shell.in_words(target, series.iloc[-1]),
            shell.year_on_year(series, target),
            # Neither direction is good or bad in itself.
            delta_color="off",
            chart_data=series.iloc[-SPARK_YEARS * target.per_year :].tolist(),
        )


def counted(number: int, one: str, many: str) -> str:
    return f"{number} {one if number == 1 else many}"


def waiting(found: dict, links: dict, today: date, hidden: frozenset[str]) -> list[dict]:
    """Return a row for each thing that needs a person. ``found`` holds the answers so far."""
    rows = []
    if "assumptions" in found:
        added, decisions = found["assumptions"]
        for one in found.get("proposals") or assumptions.load_all():
            status = assumptions.status(one, added, decisions, today)
            if one.series in hidden or not status.startswith(WAITING):
                continue
            size = status == "Needs a size"
            rows.append(
                {
                    "name": f"weigh_{one.id}",
                    "page": links["assumptions" if size else "forecast"],
                    "title": one.title,
                    "detail": f"Would change: {TARGETS[one.series].name}",
                    "icon": ":material/balance:",
                    "label": (status, None),
                    "params": {"assumption": one.id}
                    if size
                    else {"series": one.series, "step": "weigh"},
                }
            )
    if "scenarios" in found:
        covered = set()
        if "assumptions" in found:
            every = found.get("proposals") or assumptions.load_all()
            for series in {one.series for one in every}:
                covered |= assumptions.overlapped(
                    assumptions.active(every, added, decisions, series, today)
                )
        for target in TARGETS.values():
            if target.series in hidden:
                continue
            count = sum(
                one.series == target.series
                and one.id not in covered
                and scenarios.is_waiting(one, found["scenarios"])
                for one in scenarios.load_all()
            )
            if count:
                rows.append(
                    {
                        "name": f"what_ifs_{target.series}",
                        "page": links["forecast"],
                        "title": counted(count, "what-if scenario", "what-if scenarios")
                        + f" for {target.name}",
                        "detail": "Plan for each one, or put it away.",
                        "icon": ":material/alt_route:",
                        "label": ("Waiting", None),
                        "params": {"series": target.series, "step": "what-ifs"},
                    }
                )
    if "stories" in found:
        count = stories_view.waiting(load_stories(), found["stories"])
        if count:
            rows.append(
                {
                    "name": "stories",
                    "page": links["story-reviews"],
                    "title": f"{counted(count, 'event timeline', 'event timelines')} to review",
                    "detail": "Say whether each list of related events makes sense.",
                    "icon": ":material/auto_stories:",
                    "label": ("Waiting", None),
                }
            )
    if "sources" in found:
        last = suggestions.latest(found["sources"])
        count = sum(
            suggestions_view.is_waiting(one, last.get(one.id)) for one in suggestions.load_all()
        )
        if count:
            rows.append(
                {
                    "name": "sources",
                    "page": links["suggestions"],
                    "title": f"{counted(count, 'data source', 'data sources')} to approve",
                    "detail": "Nothing is downloaded until a person approves it.",
                    "icon": ":material/database:",
                    "label": ("Waiting", None),
                }
            )
    return rows


def coming(events: pd.DataFrame, state: str, now: pd.Timestamp) -> pd.DataFrame:
    """Return the next few events that affect a state."""
    ahead = dashboard.to_come(events, now)
    return ahead[ahead["state"].isin([state, dashboard.ALL_STATES])].head(MOST_EVENTS)


def show(
    state: str,
    histories: dict[str, pd.DataFrame],
    events: pd.DataFrame,
    stores: dict,
    links: dict,
    hidden: frozenset[str] = frozenset(),
) -> None:
    """``links`` holds every page by its address."""
    if not tour.running():
        with st.container(horizontal=True, vertical_alignment="center"):
            tour.button(key="tour_home", type="primary", width="content")
            st.caption(
                "New here? This app forecasts public figures, such as how many households "
                "get food assistance. The tour takes about three minutes."
            )
    with st.container(key="pairs"):
        for column, target in zip(st.columns(len(FEATURED)), FEATURED.values(), strict=True):
            with column:
                tile(target, state, histories.get(target.series), links["forecast"])

    left, right = st.columns([3, 2], gap="large")
    found = decided.everything(stores)
    with left:
        rows = waiting(found, links, datetime.now(UTC).date(), hidden)
        st.subheader("Decisions waiting for a person", anchor=False)
        complete = decided.complete(found, stores)
        if not complete:
            st.caption("Some decisions could not be read, so this list may be short.")
        if not rows and complete:
            st.markdown("Nothing needs a decision right now.")
        for one in rows:
            shell.row(**one)
    with right:
        st.subheader("Upcoming events that may matter", anchor=False)
        ahead = coming(events, state, pd.Timestamp.now())
        with st.container(border=True, key="coming_card"):
            if ahead.empty:
                st.markdown("No dated event is known yet.")
            for event in ahead.itertuples():
                st.markdown(f"**{event.began:%-d %b %Y}**  \n{event.title}")
            st.page_link(links["events"], label="See every event", icon=":material/arrow_forward:")
