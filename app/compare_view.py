"""The Compare page: a few chosen series, each on its own scale or all as change from one date."""

import logging

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from forecasts_view import layout, line, read_cases, read_forecasts, read_values
from how_it_works import UPDATED
from library_view import CHOSEN, Reader, chosen

from forecaster.series import CATALOGUE, library
from forecaster.targets import TARGETS, history, place

SEPARATE, TOGETHER = "Each on its own scale", "Together, as % change"
BOX = "compare_box"
SLOTS = "compare_slots"
SET = "compare_set"
# Series that are interesting together, and why. Compare starts with the first set. None of them
# may need approval first.
SETS = {
    "Need and its drivers": (
        ["snap_households", "medicaid_enrollment", "unemployment_rate", "food_prices"],
        "Two programs that many of the same households use, beside two pressures on a budget: "
        "losing work and the price of food.",
    ),
    "Losing work": (
        ["initial_claims", "unemployment_rate", "employment", "snap_households"],
        "New claims are published weekly, so they can show a change before the monthly job "
        "figures. SNAP is one place people may turn next.",
    ),
    "Cost of living": (
        ["food_prices", "rent_prices", "energy_prices", "personal_income"],
        "Three bills that are hard to avoid, beside the income that pays them. "
        "**Together, as % change** shows which rose faster.",
    ),
    "Public support": (
        ["snap_households", "medicaid_enrollment", "medicaid_benefits", "transfer_receipts"],
        "How many get help, beside the dollars paid. The last includes SNAP and Medicaid, so "
        "they partly move together by definition.",
    ),
}
# A color and a dash for each place, so that color is never all that tells two lines apart. The
# order was checked for color-blind readers on the light and the dark card.
LOOKS = [
    ("#2a78d6", "solid"),
    ("#d9581a", "dash"),
    ("#00a386", "dot"),
    ("#c2408f", "solid"),
    ("#008f1f", "dashdot"),
    ("#7a5af0", "longdash"),
]
# A forecast series takes the color it has on the other pages when that is free.
PREFERRED = {
    series: slot
    for series, target in TARGETS.items()
    for slot, (color, _) in enumerate(LOOKS)
    if color == target.color
}


def looks(picked: list[str]) -> dict[str, tuple[str, str]]:
    places = library.slots(picked, st.session_state.get(SLOTS, {}), PREFERRED)
    st.session_state[SLOTS] = places
    return {series: LOOKS[slot] for series, slot in places.items()}


def base_case(store, series: str, state: str, observations: pd.DataFrame) -> pd.Series:
    """Return the latest saved base case, or nothing if the series has none."""
    nothing = pd.Series(dtype=float)
    if series not in TARGETS:
        return nothing
    try:
        saved = [forecast for forecast in read_forecasts(store) if forecast.series == series]
        if not saved:
            return nothing
        base = read_values(store, read_cases(store, saved[-1].ref)[0].ref)
        target = TARGETS[series]
        return line(base, target, state, history(observations, target), saved[-1].data_to)
    except Exception:
        logging.exception("Could not load the forecast of %s", series)
        return nothing


THOUSANDS = "thousands of dollars"


def hover(unit: str) -> str:
    if unit == "percent":
        return "%{y:.1f}%"
    if unit.startswith(THOUSANDS):
        return "%{y:$.4s}"
    return "%{y:,.1f}" if unit.startswith(("index", "1 =")) else "%{y:,.0f}"


def one(series: str, happened: pd.Series, ahead: pd.Series, color: str, span) -> go.Figure:
    unit = CATALOGUE[series].unit
    figure = go.Figure()
    for values, name, width in ((happened, "What happened", 2), (ahead, "Forecast", 4)):
        if not values.empty:
            figure.add_scatter(
                x=values.index,
                y=values * 1000 if unit.startswith(THOUSANDS) else values,
                name=name,
                mode="lines",
                line={"color": color, "width": width},
                hovertemplate=hover(unit),
            )
    scale = {"tickformat": "~s"}
    if unit == "percent":
        scale = {"ticksuffix": "%"}
    elif unit.startswith(THOUSANDS):
        scale = {"tickformat": "$~s"}
    elif unit.startswith("1 ="):
        scale = {"tickformat": ".1f"}
    # An index means little against zero, and its changes would be too small to see.
    layout(figure, rangemode="normal" if unit.startswith("index") else "tozero", **scale)
    figure.update_layout(height=260, showlegend=not ahead.empty)
    figure.update_xaxes(range=span)
    if CATALOGUE[series].frequency == "week":
        figure.update_xaxes(hoverformat="Week of %-d %b %Y")
    return figure


def together(changes: dict[str, pd.Series], ahead: dict[str, pd.Series], styles) -> go.Figure:
    """Draw each series as its change from the shared first date. ``ahead`` holds base cases."""
    figure = go.Figure()
    for series, values in changes.items():
        color, dash = styles[series]
        title = CATALOGUE[series].title
        figure.add_scatter(
            x=values.index,
            y=values,
            name=title,
            legendgroup=series,
            mode="lines",
            line={"color": color, "width": 2, "dash": dash},
            hovertemplate="%{y:+.1%}",
        )
        if series in ahead:
            figure.add_scatter(
                x=ahead[series].index,
                y=ahead[series],
                name=f"{title}, forecast",
                legendgroup=series,
                mode="lines",
                line={"color": color, "width": 4, "dash": dash},
                hovertemplate="%{y:+.1%}",
            )
    layout(figure, tickformat="+.0%", zerolinecolor="rgba(128,128,128,0.6)")
    figure.update_layout(height=460, legend={"y": -0.12, "yanchor": "top", "x": 0})
    figure.update_layout(legend_xanchor="left")
    return figure


def about(series: str, state: str) -> str:
    entry = CATALOGUE[series]
    # Charts of thousands of dollars are drawn in dollars, so that $25T does not read as $25B.
    unit = entry.unit.replace(THOUSANDS, "dollars")
    parts = [unit.capitalize(), UPDATED[entry.frequency].lower()]
    area = library.covers(entry, state)
    return ", ".join(parts) + "." + (f" {area}." if area else "")


def sources(picked: list[str], observations: pd.DataFrame) -> str:
    """Name each source once, with when its figures were read and any words it asks for."""
    lines = []
    for source in dict.fromkeys(CATALOGUE[series].source for series in picked):
        ids = [series for series in picked if CATALOGUE[series].source == source]
        text = f"{', '.join(CATALOGUE[series].title for series in ids)}: {source}"
        if "loaded_at" in observations:
            read = observations.loc[observations["series"].isin(ids), "loaded_at"].max()
            if pd.notna(read):
                text += f", retrieved {pd.Timestamp(read):%-d %B %Y}"
        lines.append(text + ".")
    notices = dict.fromkeys(CATALOGUE[series].notice for series in picked)
    return "  \n".join(lines) + "  \n" + " ".join(notice for notice in notices if notice)


def remember() -> None:
    st.session_state[CHOSEN] = list(st.session_state[BOX])


def use_set() -> None:
    # Choosing the open set again would close it, which here means nothing.
    if name := st.session_state[SET]:
        st.session_state[CHOSEN] = list(SETS[name][0])


def suggest() -> None:
    """Offer the suggested sets, and say why the one on show is interesting."""
    if CHOSEN not in st.session_state:
        st.session_state[CHOSEN] = list(next(iter(SETS.values()))[0])
    shown = next((name for name, (ids, _) in SETS.items() if set(ids) == set(chosen())), None)
    st.session_state[SET] = shown
    st.pills("Suggested", list(SETS), key=SET, on_change=use_set)
    if shown:
        st.caption(SETS[shown][1])


def show(state: str, read: Reader, store, months: int | None) -> None:
    """``months`` is how far back to show, or None for everything."""
    suggest()
    # The box is filled from the list each time, because Streamlit forgets boxes on other pages.
    st.session_state[BOX] = list(chosen())
    picked = st.multiselect(
        "Figures to compare",
        [series.id for series in library.search()],
        format_func=lambda series: CATALOGUE[series].title,
        max_selections=library.MOST_COMPARED,
        key=BOX,
        on_change=remember,
        placeholder="Type to search, or use the Data library",
    )
    if not picked:
        st.info("Choose at least one set of figures, or one of the suggestions.")
        return
    # The choice of view and the charts share a box, so that the tour can outline them together.
    charts = st.container(key="compare_charts")
    view = (
        charts.segmented_control(
            "View",
            [SEPARATE, TOGETHER],
            default=SEPARATE,
            key="compare_view",
            label_visibility="collapsed",
        )
        or SEPARATE
    )
    try:
        observations = read(tuple(library.needed(picked)), None)
    except Exception:
        logging.exception("Could not load the chosen series")
        st.error("The data could not be loaded. Please try again in a few minutes.")
        return

    styles = looks(picked)
    happened = {}
    for series in picked:
        values = library.values(observations, series, state)
        if values.empty:
            st.info(f"{CATALOGUE[series].title}: no figures to show for {place(state)}.")
        else:
            happened[series] = values
    if not happened:
        return
    if months is not None:
        # The same dates for all, so that a series that ends early is seen to end early.
        start = max(v.index[-1] for v in happened.values()) - pd.DateOffset(months=months)
        happened = {series: values[values.index >= start] for series, values in happened.items()}
    ahead = {
        series: values
        for series in happened
        if not (values := base_case(store, series, state, observations)).empty
    }
    with charts:
        if view == TOGETHER:
            draw_together(happened, ahead, styles)
        else:
            draw_separately(state, happened, ahead, styles)
    if ahead:
        st.caption(
            "Thick lines are saved forecasts. They come from simple methods, and are not yet "
            "accurate enough to plan with. Open one from **Forecast** to see why it moves."
        )
    st.caption(sources(list(happened), observations))


def draw_separately(state: str, happened: dict, ahead: dict, styles: dict) -> None:
    ends = [v.index for v in [*happened.values(), *ahead.values()] if len(v)]
    span = [min(index[0] for index in ends), max(index[-1] for index in ends)] if ends else None
    across = min(len(happened), 2)
    for number, (series, values) in enumerate(happened.items()):
        if number % across == 0:
            # A row at a time, so that charts beside each other line up.
            row = st.columns(across)
        with row[number % across].container(border=True, key=f"compare_card_{series}"):
            st.markdown(f"**{CATALOGUE[series].title}**")
            st.caption(about(series, state))
            if values.empty:
                st.info("Nothing in these dates. Choose a longer range.")
                continue
            figure = one(series, values, ahead.get(series, values[:0]), styles[series][0], span)
            st.plotly_chart(figure, config={"displayModeBar": False}, key=f"compare_{series}")


def draw_together(happened: dict, ahead: dict, styles: dict) -> None:
    changes, start = library.since_start(happened)
    left_out = [CATALOGUE[series].title for series in happened if series not in changes]
    if changes:
        # A base case is measured against the same figure as its own history.
        scaled = {}
        for series, values in ahead.items():
            if series in changes:
                scale = happened[series].iloc[-1] / (1 + changes[series].iloc[-1])
                scaled[series] = values / scale - 1
        with st.container(border=True, key="together_card"):
            st.subheader(f"Change since {start:%B %Y}")
            st.plotly_chart(
                together(changes, scaled, styles),
                config={"displayModeBar": False},
                key="compare_together",
            )
            st.caption(
                "Each line starts at 0% on the first date they share, so +10% of an unemployment "
                "rate of 4% is 4.4%. If a series was unusually high or low on that date, its whole "
                "line shifts. Lines that move together do not show that one causes the other."
            )
    if left_out:
        st.info(
            f"Left out: {', '.join(left_out)}. A change needs two figures in these dates and a "
            "first one that is not zero."
        )
