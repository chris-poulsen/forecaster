"""The Series links page: whether what moves one series helps to forecast another."""

import json
from pathlib import Path

import pandas as pd
import streamlit as st

from forecaster.links import EXPLAINS, HELPS, NO, SHORT, Link, load_all, overlaps
from forecaster.targets import TARGETS

FOLDER = Path(__file__).with_name("links")
VERDICTS = {
    HELPS: "Improves the forecast",
    EXPLAINS: "Related, but no help in time",
    NO: "No clear help",
    SHORT: "Too little history",
}
MEANINGS = {
    HELPS: "Using the first figure would have made past forecasts of the second clearly better.",
    EXPLAINS: "The two are tied, but only if you already knew what the first one would do "
    "next. It could help if we had a good forecast of the first one, or a law that sets its path.",
    NO: "Even knowing what the first figure would do next, the forecast did not get clearly "
    "better.",
    SHORT: "There are too few past dates to test this fairly.",
}
LAW_DRIVER = "snap_households"


def saved() -> pd.DataFrame:
    """Return the results kept with the app, for when the database has none."""
    return pd.read_csv(FOLDER / "results.csv")


@st.cache_data
def error_rates() -> pd.DataFrame:
    return pd.read_csv(FOLDER / "error_rates.csv")


def percent(value: float | None) -> str:
    return "" if value is None else f"{value:.1%}"


def verdict(link: Link, score: dict | None) -> str:
    if score is None:
        return "Waiting"
    if score["verdict"] == HELPS and not link.makes_sense:
        return "Unexplained match, not used"
    return VERDICTS[score["verdict"]]


def results(links: list[Link], found: dict[str, dict]) -> pd.DataFrame:
    rows = []
    for link in links:
        score = found.get(link.id) or {}
        rows.append(
            {
                "Result": verdict(link, found.get(link.id)),
                "This figure": TARGETS[link.driver].name,
                "Might move this one": TARGETS[link.follower].name,
                "Without": percent(score.get("without")),
                "With": percent(score.get("with_it")),
                "If known": percent(score.get("knowing")),
            }
        )
    return pd.DataFrame(rows)


def law(links: list[Link], found: dict[str, dict]) -> str:
    """Say in words whether the 2025 SNAP law carried through to another series."""
    lines, waiting = [], []
    for link in (link for link in links if link.driver == LAW_DRIVER):
        name, score = TARGETS[link.follower].name, found.get(link.id)
        if score is None:
            waiting.append(name)
        elif score["verdict"] == SHORT:
            lines.append(f"- **{name}:** too little history to tell.")
        elif not score["law_dates"]:
            lines.append(f"- **{name}:** no figures since the law to test yet.")
        else:
            before, after = score["law_without"], score["law_knowing"]
            lines.append(
                f"- **{name}:** since the law, the average miss was {before:.1%} without SNAP and "
                f"{after:.1%} knowing how far SNAP would fall, over {score['law_dates']} dates. "
                f"Over all dates: {VERDICTS[score['verdict']].lower()}."
            )
    if waiting:
        lines.append(f"- **Waiting for figures:** {', '.join(waiting)}.")
    return "\n".join(lines)


def pick() -> None:
    """Open the link whose row was chosen."""
    rows = st.session_state["links_table"].selection.rows
    if rows:
        st.session_state["link"] = load_all()[rows[0]].id


def show(table: pd.DataFrame | None) -> None:
    """``table`` holds the latest results, or is None to show those kept with the app."""
    st.markdown(
        "For example, if more people lose their jobs, does that tell us how many households will "
        "need SNAP later? We replay the past to find out. Each such pairing is called a link."
    )
    table = saved() if table is None else table
    links = load_all()
    known = {link.id for link in links}
    found = {row.link: json.loads(row.score) for row in table.itertuples() if row.link in known}
    helped = sum(
        link.makes_sense and found[link.id]["verdict"] == HELPS
        for link in links
        if link.id in found
    )
    with st.container(border=True, key="links_card"):
        st.markdown(
            f"**{len(found)} of {len(links)}** links have been tested, and **{helped}** "
            "improved a forecast. Choose a row to see why."
        )
        st.dataframe(
            results(links, found),
            hide_index=True,
            height="content",
            on_select=pick,
            selection_mode="single-row",
            key="links_table",
        )
        st.caption(
            "The last three columns show how far past forecasts were off, on average, over the "
            "year ahead: without the link, with it, and if the first figure's future had been "
            "known. Lower is better. Waiting means that the figures have not been "
            "tested yet. Last run on "
            f"{pd.Timestamp(table['run_on'].max()):%-d %B %Y}. No forecast uses a link yet."
        )

    st.header("One pairing in detail")
    names = {link.id: link for link in sorted(links, key=lambda link: link.id not in found)}
    chosen = names[
        st.selectbox("Link", list(names), format_func=lambda key: names[key].title, key="link")
    ]
    score = found.get(chosen.id)
    st.markdown(f"**{verdict(chosen, score)}**")
    if score:
        st.markdown(MEANINGS[score["verdict"]])
    together = "the same way" if chosen.sign > 0 else "in opposite ways"
    late = f"about {chosen.delay} {TARGETS[chosen.follower].frequency}s later" * bool(chosen.delay)
    st.markdown(f"**What we expected.** They move {together}{', ' + late if late else ''}.")
    st.markdown(f"**Why it could be real.** {chosen.reason}")
    st.markdown(f"**Why it might not be.** {chosen.against}")
    if chosen.seen:
        st.info(chosen.seen)
    st.caption("Claude wrote the reasons on 30 Dec 2026, before any link was tested.")

    st.header("Did the 2025 SNAP law change other figures too?")
    st.markdown(
        "The law cut the number of SNAP households. If SNAP moves another series, the law should "
        "show there too.\n\n" + law(links, found)
    )

    st.header("Figures we never pair, because one includes the other")
    st.markdown(
        "One of these is part of the other, so a link would only show a "
        "figure explaining itself.\n\n"
        + "\n".join(
            f"- **{TARGETS[driver].name} and {TARGETS[follower].name}.** {why}"
            for (driver, follower), why in overlaps().items()
        )
    )
