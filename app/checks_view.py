"""The Event checks page: a scorecard for each kind of event, and who decided each check."""

import json
import logging
import math
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import series_look
import streamlit as st

from forecaster import assumptions
from forecaster.assumptions.decisions import approval
from forecaster.checks import CHECKS, Link, load_all, one_off
from forecaster.checks.cases import DISASTERS, NAMES
from forecaster.checks.score import FAILED, FEWEST, PASSED, UNEXPLAINED, Check
from forecaster.targets import TARGETS

FOLDER = Path(__file__).with_name("checks")
PARAMETER = "event"
KINDS = {
    "shutdown": "Shutdowns",
    "hurricane": "Hurricanes",
    "flood": "Floods",
    "severe_ice_storm": "Ice storms",
    "tornado": "Tornadoes",
    "time_limit_widened": "SNAP rules",
}
"""Each kind of event, in the order shown."""
VERDICTS = {
    PASSED: ("Passed every check", ":material/check_circle:"),
    UNEXPLAINED: ("Unexplained match, not used", ":material/help:"),
    FAILED: ("Not used", ":material/block:"),
}
RESULTS = {
    True: ":green[:material/check_circle:]",
    False: ":red[:material/cancel:]",
    None: ":gray[:material/remove:]",
}


def saved() -> pd.DataFrame:
    """Return the scorecards kept with the app, for when the database has none."""
    return pd.read_csv(FOLDER / "scorecards.csv")


def cards(table: pd.DataFrame) -> dict[str, dict]:
    return {row.link: json.loads(row.card) for row in table.itertuples()}


@st.cache_data
def error_rates() -> pd.DataFrame:
    """Return how often made-up links were accepted, by cases and size of the real effect."""
    rates = pd.read_csv(FOLDER / "error_rates.csv")
    return rates.pivot(index="cases", columns="size", values="accepted")


def lucky(found: dict[str, dict]) -> float:
    """Return how many pairs with no effect would pass by luck, at the measured error rates.

    This is a high estimate, because it takes every pair to have no effect.
    """
    rates = error_rates()[0.0]
    return sum(
        rates[rates.index <= len(card["cases"])].iloc[-1]
        for card in found.values()
        if len(card["cases"]) >= rates.index[0]
    )


def grid(links: dict[str, Link], found: dict[str, dict]) -> pd.DataFrame:
    """Return a row per series and a column per kind of event."""
    rows = {series: {} for series in TARGETS if any(o.series == series for o in links.values())}
    for link in links.values():
        rows[link.series][KINDS[link.events]] = mark(found.get(link.id))
    table = pd.DataFrame.from_dict(rows, orient="index")[list(KINDS.values())]
    table.insert(0, "Figure", [TARGETS[series].name for series in table.index])
    return table


def mark(card: dict | None) -> str:
    if card is None:
        return "Waiting"
    if card["verdict"] == PASSED:
        return "Passed"
    if card["verdict"] == UNEXPLAINED:
        return "Unexplained"
    if len(card["cases"]) < FEWEST:
        return "Too few cases"
    return f"{sum(bool(check['passed']) for check in card['checks'])} of 8"


def listed(checks: list[Check], names: dict, results: dict) -> str:
    """Write a scorecard as a list, which wraps on a phone where a table would be cut off."""
    return "\n".join(
        f"- {results[check.passed]} **{names[check.id][0]}.** {check.detail} "
        f":gray[Decided by {names[check.id][1]}.]"
        for check in checks
    )


def moves_chart(cases: pd.DataFrame, color: str) -> go.Figure:
    figure = go.Figure(
        go.Scatter(
            x=cases["start"],
            y=cases["move"],
            mode="markers",
            marker={"size": 9, "color": color, "opacity": 0.75},
            hovertemplate="%{x|%-d %b %Y}<br>%{y:+.1%}<extra></extra>",
        )
    )
    figure.add_hline(y=0, line_width=1, line_color="rgba(128,128,128,0.8)")
    figure.update_layout(
        height=260,
        margin={"l": 0, "r": 0, "t": 10, "b": 0},
        showlegend=False,
        yaxis={"tickformat": "+.0%", "zeroline": False, "gridcolor": "rgba(128,128,128,0.2)"},
        xaxis={"showgrid": False},
    )
    return figure


def show_link(link: Link, card: dict) -> None:
    target = TARGETS[link.series]
    verdict, icon = VERDICTS[card["verdict"]]
    with series_look.card(target, "event_check"):
        st.subheader(link.title)
        st.markdown(f"{icon} **{verdict}** · expected to push {target.noun} {link.direction}")
        checks = [Check(**check) for check in card["checks"]]
        st.markdown(listed(checks, CHECKS, RESULTS))
        if card["cases"]:
            cases = pd.DataFrame(card["cases"]).assign(
                start=lambda rows: pd.to_datetime(rows["start"]),
                move=lambda rows: rows["move"].map(math.expm1),
            )
            st.markdown("**How far the figures moved each time**")
            st.plotly_chart(
                moves_chart(cases, target.color),
                config={"displayModeBar": False},
                key=f"moves_{link.id}",
            )
            where = f" in {', '.join(link.states)}" if link.states else ""
            st.caption(
                f"Each dot is one {NAMES[link.events]}{where}. The usual change at that time "
                "of year is taken out"
                + (
                    ", and so is the change in states it did not hit."
                    if link.states or link.events in DISASTERS
                    else "."
                )
            )
        st.markdown(f"**Why it could be real.** {link.reason}")
        st.markdown(f"**Why it might not be.** {link.against}")
        st.markdown(f"**What else could explain it.** {link.others}")
        if link.seen:
            st.info(link.seen)
        left_out = [f"{count} {why}" for why, count in card["left_out"].items()]
        st.caption(
            f"Claude wrote the reasons on {link.drafted:%-d %b %Y}, before this test was run. "
            f"Figures up to {pd.Timestamp(card['data_to']):%B %Y}."
            + (f" Cases left out: {'; '.join(left_out)}." if left_out else "")
        )


def show_one_offs(store, page) -> None:
    st.header("Rare events, which cannot be tested this way")
    st.markdown(
        "Events such as a new law have too few past cases to test. They are never marked as "
        "proven. A person can approve one as an assumption, and it should first have everything "
        "in its list."
    )
    try:
        added, decisions = store.answers(), store.decisions()
        every = assumptions.listed(store)
    except Exception:
        logging.exception("Could not read the assumptions")
        st.info("The assumptions could not be loaded, so their lists are not shown.")
        return
    for assumption in every:
        standing = approval(assumption, added, decisions)
        target = TARGETS[assumption.series]
        with series_look.card(target, f"one_off_{assumption.id}"):
            st.subheader(assumption.title)
            st.caption(f"Changes: {target.name}")
            checks = one_off.needs(
                assumption,
                assumptions.current(assumption, added),
                standing.decision.reviewer if standing else None,
            )
            st.markdown(listed(checks, one_off.NAMES, RESULTS))
            st.page_link(
                page,
                label="See its evidence",
                icon=":material/arrow_forward:",
                query_params={"assumption": assumption.id},
            )


def show(table: pd.DataFrame | None, store, assumptions_page) -> None:
    """``table`` holds the latest scorecards, or is None to show those kept with the app."""
    st.markdown(
        "Do hurricanes raise unemployment claims? Does a shutdown change SNAP? Each pairing of "
        "an event and a figure has to pass eight checks before we believe it. "
        "**How it works** explains them."
    )
    table = saved() if table is None else table
    found = cards(table)
    links = {link.id: link for link in load_all()}
    found = {key: card for key, card in found.items() if key in links}
    passed = sum(card["verdict"] == PASSED for card in found.values())
    enough = sum(len(card["cases"]) >= FEWEST for card in found.values())
    chance = lucky(found)
    luck = "fewer than 1" if chance < 1 else f"about {chance:.0f}"
    st.header("Events that have happened many times")
    with st.container(border=True, key="event_checks_card"):
        st.markdown(
            f"**{len(found)} of {len(links)}** pairings have been tested, and **{passed}** passed. "
            f"{enough} had the {FEWEST} or more past cases that a full test needs. If no event "
            f"had any effect, we would still expect {luck} to pass by luck. "
            "Choose a cell to see why."
        )
        st.dataframe(
            grid(links, found),
            hide_index=True,
            height="content",
            on_select=pick,
            selection_mode="single-cell",
            key="checks_grid",
        )
        st.caption(
            f"A number is how many checks the pairing passed. It needs all 8. "
            f"Waiting means that its figures have not been tested yet. Last run on "
            f"{pd.Timestamp(table['run_on'].max()):%-d %B %Y}. No forecast uses these results "
            "yet, including those that passed."
        )
    named = links.get(st.query_params.get(PARAMETER))
    best = max(found, key=lambda key: rank(found[key]))
    start = named if named and named.id in found else links[best]
    left, right = st.columns(2)
    kinds = [kind for kind in KINDS if any(links[key].events == kind for key in found)]
    kind = left.selectbox(
        "Event", kinds, index=kinds.index(start.events), format_func=KINDS.get, key="check_event"
    )
    mine = {links[key].series: key for key in found if links[key].events == kind}
    # The best result comes first when the event changes.
    order = sorted(mine, key=lambda series: rank(found[mine[series]]), reverse=True)
    series = right.selectbox(
        "Figure",
        order,
        index=order.index(start.series) if kind == start.events else 0,
        format_func=lambda key: f"{TARGETS[key].name} ({mark(found[mine[key]])})",
        key=f"check_series_{kind}",
    )
    chosen = mine[series]
    st.query_params[PARAMETER] = chosen
    show_link(links[chosen], found[chosen])
    show_one_offs(store, assumptions_page)


def pick() -> None:
    """Open the pair whose cell was chosen."""
    cells = st.session_state["checks_grid"].selection.cells
    if not cells:
        return
    row, column = cells[0]
    kind = next((kind for kind, name in KINDS.items() if name == column), None)
    listed_series = {link.series for link in load_all()}
    series = [name for name in TARGETS if name in listed_series][row]
    if kind and any(link.series == series and link.events == kind for link in load_all()):
        st.session_state["check_event"] = kind
        st.session_state[f"check_series_{kind}"] = series


def rank(card: dict) -> tuple:
    checks = sum(bool(check["passed"]) for check in card["checks"])
    return card["verdict"] == PASSED, card["verdict"] == UNEXPLAINED, checks
