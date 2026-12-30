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
from forecaster.checks.score import FAILED, PASSED, UNEXPLAINED, Check
from forecaster.targets import TARGETS

FOLDER = Path(__file__).with_name("checks")
PARAMETER = "event"
VERDICTS = {
    PASSED: ("Passed every check", ":material/check_circle:"),
    UNEXPLAINED: ("Unexplained match, not used", ":material/help:"),
    FAILED: ("Not used", ":material/block:"),
}
RESULTS = {True: "✅", False: "❌", None: "➖"}


@st.cache_data
def scorecards(changed: float) -> dict:
    """Read the saved scorecards. ``changed`` is the file's time, so a new file is read afresh."""
    return json.loads((FOLDER / "scorecards.json").read_text(encoding="utf-8"))


def saved() -> dict:
    return scorecards((FOLDER / "scorecards.json").stat().st_mtime)


@st.cache_data
def error_rates() -> pd.DataFrame:
    """Return how often made-up links were accepted, by cases and size of the real effect."""
    rates = pd.read_csv(FOLDER / "error_rates.csv")
    return rates.pivot(index="cases", columns="size", values="accepted")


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
    st.header("Rare and one-off events")
    st.markdown(
        "Events such as a new law have too few past cases to test. They are never marked as "
        "proven. A person can approve one as an assumption, and it should first have everything "
        "in its list."
    )
    try:
        added, decisions = store.answers(), store.decisions()
    except Exception:
        logging.exception("Could not read the assumptions")
        st.info("The assumptions could not be loaded, so their lists are not shown.")
        return
    for assumption in assumptions.load_all():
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
                label="Open this assumption",
                icon=":material/arrow_forward:",
                query_params={"assumption": assumption.id},
            )


def show(store, assumptions_page) -> None:
    st.title("Event checks")
    st.caption(
        "Does a kind of event really move a series? Each one has to pass eight checks. "
        "**How it works** explains them."
    )
    found = saved()
    cards = {card["link"]: card for card in found["cards"]}
    links = {link.id: link for link in load_all() if link.id in cards}
    order = [PASSED, UNEXPLAINED, FAILED]
    ids = sorted(links, key=lambda key: (order.index(cards[key]["verdict"]), links[key].title))
    st.header("Events that repeat")
    with st.container(border=True, key="event_checks_card"):
        st.dataframe(
            pd.DataFrame(
                {
                    "Event and series": links[key].title,
                    "Result": VERDICTS[cards[key]["verdict"]][0],
                    "Checks passed": f"{sum(bool(c['passed']) for c in cards[key]['checks'])} of 8",
                    "Cases": len(cards[key]["cases"]),
                    "Average move": cards[key]["size"],
                }
                for key in ids
            ).assign(**{"Average move": lambda rows: rows["Average move"] * 100}),
            hide_index=True,
            height="content",
            column_config={"Average move": st.column_config.NumberColumn(format="%+.1f%%")},
        )
        st.caption(
            f"Last run on {pd.Timestamp(found['run']):%-d %B %Y}. No forecast uses these results "
            "yet, including those that passed."
        )
    named = st.query_params.get(PARAMETER)
    chosen = st.selectbox(
        "Scorecard to look at",
        ids,
        index=ids.index(named) if named in ids else 0,
        format_func=lambda key: links[key].title,
    )
    st.query_params[PARAMETER] = chosen
    show_link(links[chosen], cards[chosen])
    show_one_offs(store, assumptions_page)
