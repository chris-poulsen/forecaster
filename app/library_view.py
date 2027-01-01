"""The Series library page: find any series the project loads, and tick some to compare."""

import logging
from collections.abc import Callable

import pandas as pd
import streamlit as st
from how_it_works import AREAS, UPDATED

from forecaster.series import CATALOGUE, Series, library
from forecaster.targets import ALL_STATES, TARGETS

CHOSEN = "compared"
"""The series being compared, kept from page to page. The Compare page shows the same list.

It is not set until someone chooses, so that Compare can start with a suggestion."""
TURN = "library_turn"
REFUSED = "library_refused"
SPARK_YEARS = 3
SPARK_POINTS = 40

Reader = Callable[[tuple[str, ...], pd.Timestamp | None], pd.DataFrame]


def chosen() -> list[str]:
    return st.session_state.get(CHOSEN, [])


@st.cache_data(ttl=6 * 3600, show_spinner="Loading the latest figures")
def recent(_read: Reader, day: str) -> dict[str, tuple[pd.Timestamp, list[float]]]:
    """Return the latest period and a few years of national figures for every series."""
    # Yearly figures come late, so read further back than is drawn.
    start = pd.Timestamp(day) - pd.DateOffset(years=SPARK_YEARS + 2)
    observations = _read(tuple(CATALOGUE), start)
    found = {}
    for series in CATALOGUE:
        line = library.values(observations, series, ALL_STATES)
        if line.empty:
            continue
        line = line[line.index > line.index[-1] - pd.DateOffset(years=SPARK_YEARS)]
        # A small line needs few points, and weekly figures would send many.
        step = -(-len(line) // SPARK_POINTS)
        found[series] = (line.index[-1], line.iloc[::-1].iloc[::step].iloc[::-1].tolist())
    return found


def table(found: list[Series], latest: dict, picked: list[str]) -> pd.DataFrame:
    """Return a row per series, indexed by its id."""
    rows = {
        series.id: {
            "Compare": series.id in picked,
            "Figure": series.name,
            "Topic": series.category.capitalize(),
            "Last 3 years": latest[series.id][1] if series.id in latest else None,
            "Latest": latest[series.id][0] if series.id in latest else pd.NaT,
            "Updated": UPDATED[series.frequency],
            "Covers": AREAS[series.area],
            "Forecast": "Yes" if series.id in TARGETS else "Not yet",
            "Source": series.source.split(", ")[0],
            "Published after": f"{series.lag_days} days" if series.lag_days else "No delay",
            "Terms": series.terms_url,
        }
        for series in found
    }
    return pd.DataFrame.from_dict(rows, orient="index")


def tick(key: str, ids: list[str]) -> None:
    """Move the boxes just ticked into the list, then draw the table afresh from the list."""
    edits = st.session_state[key]["edited_rows"]
    ticks = {ids[int(row)]: edit["Compare"] for row, edit in edits.items() if "Compare" in edit}
    st.session_state[CHOSEN], st.session_state[REFUSED] = library.choose(chosen(), ticks)
    st.session_state[TURN] = st.session_state.get(TURN, 0) + 1


def clear() -> None:
    st.session_state[CHOSEN] = []
    st.session_state[TURN] = st.session_state.get(TURN, 0) + 1


def show(read: Reader, compare_page, hidden: frozenset[str] = frozenset()) -> None:
    st.markdown(
        "Each row is a public figure tracked over time, such as rent prices. Tick up to "
        f"{library.MOST_COMPARED} to compare them side by side."
    )
    query = st.text_input("Search", placeholder="Name, topic or source", icon=":material/search:")
    counts = library.topics(hidden)
    picked_topics = st.pills(
        "Topic",
        list(counts),
        selection_mode="multi",
        format_func=lambda topic: f"{topic.capitalize()} {counts[topic]}",
    )

    picked = chosen()
    with st.container(horizontal=True, vertical_alignment="center"):
        if st.button(
            f"Compare the {len(picked)} ticked" if picked else "Compare",
            type="primary",
            disabled=not picked,
        ):
            st.switch_page(compare_page)
        if picked:
            st.button("Clear", on_click=clear)
            st.markdown(", ".join(CATALOGUE[series].title for series in picked))
    if st.session_state.pop(REFUSED, False):
        st.warning(f"You can compare up to {library.MOST_COMPARED}. Untick one to add another.")

    try:
        latest = recent(read, f"{pd.Timestamp.now():%Y-%m-%d}")
    except Exception:
        logging.exception("Could not load recent figures")
        latest = {}
        st.warning("The latest figures could not be loaded, so only descriptions are shown.")

    found = library.search(query, picked_topics, hidden)
    if not found:
        st.info("Nothing matches. Try fewer words or another topic.")
        return
    ids = [series.id for series in found]
    # A new key whenever the rows or ticks change, so that ticks never land on the wrong row.
    key = f"library_{st.session_state.get(TURN, 0)}_{'-'.join(ids)}"
    rows = table(found, latest, picked)
    with st.container(border=True, key="data_card"):
        st.data_editor(
            rows,
            key=key,
            on_change=tick,
            args=(key, ids),
            hide_index=True,
            height="content" if len(ids) <= 20 else 740,
            disabled=[column for column in rows.columns if column != "Compare"],
            column_config={
                "Compare": st.column_config.CheckboxColumn(width=115),
                "Figure": st.column_config.TextColumn(width=340),
                "Last 3 years": st.column_config.LineChartColumn(width="small"),
                "Latest": st.column_config.DateColumn(format="MMM YYYY"),
                "Terms": st.column_config.LinkColumn(display_text="Read"),
            },
        )
        st.caption(
            f"Showing {len(ids)} of {len(library.shown(hidden))}. Small charts show all areas "
            "together, each on its own scale. Published after is a cautious allowance, counted "
            "from the end of the week, month, quarter or year."
        )
