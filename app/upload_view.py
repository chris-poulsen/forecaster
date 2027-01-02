"""The Your own numbers page: forecast figures from a spreadsheet, without storing them.

Everything stays in the visitor's session. Never cache, log or save it: a cache is shared by every
visitor, and an error's text can quote the file.
"""

import logging
import re
from collections.abc import Callable
from datetime import UTC, date, datetime

import assess_view
import bend_notes
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from forecasts_view import ACTUAL_COLOR, layout, shade

from forecaster import areas, bends, causes, own_data
from forecaster.method import TITLES
from forecaster.own_data import AVERAGE, TOTAL, Plan, Problem, Version
from forecaster.own_events import GUESS
from forecaster.series.catalogue import CATALOGUE
from forecaster.states import STATES

PLAN, TABLE, TURN, EXAMPLE = "own_plan", "own_table", "own_turn", "own_example"
EDITS = "own_edits"
"""``TABLE`` holds the made-up example only. An uploaded one stays in the file box."""
COLOR = "#0f8f8f"
KINDS = {
    TOTAL: "A count to add up, such as meals served",
    AVERAGE: "A level, such as an average, a price or a percentage",
}


def today() -> date:
    return datetime.now(UTC).date()


def number(value: float) -> str:
    return f"{value:,.0f}" if abs(value) >= 100 else f"{value:,.1f}"


def next_turn() -> None:
    """Empty the file box, which Streamlit does only for a new key."""
    st.session_state[TURN] = st.session_state.get(TURN, 0) + 1
    st.session_state.pop(TABLE, None)


def refresh_plans() -> None:
    """Show the saved plans again, dropping edits that were not used."""
    st.session_state[EDITS] = st.session_state.get(EDITS, 0) + 1


def start_over() -> None:
    for key in (PLAN, EXAMPLE, assess_view.ANSWER):
        st.session_state.pop(key, None)
    next_turn()
    refresh_plans()


def use_example() -> None:
    next_turn()
    st.session_state[TABLE] = own_data.example(today())
    st.session_state[EXAMPLE] = True


def public_figures(read: Callable, state: str | None, series: list[str]) -> dict:
    """Return public figures for a state. Only the names of the series leave the session."""
    if not state or not series:
        return {}
    try:
        return causes.figures_for(read(tuple(sorted(series))), sorted(series), state)
    except Exception as error:
        logging.error("Could not read public series: %s", type(error).__name__)
        raise Problem("The public data could not be read. Try again in a few minutes.") from None


def notes_for(version: Version) -> list:
    """Label the rises and falls of a forecast of uploaded figures, and the coming plans."""
    values = version.values["mid"]
    plain = values if version.without is None else version.without
    notes = bends.moves(plain, version.figures, version.frequency, version.method)
    for event in version.events:
        at = bend_notes.starting(values, event.start)
        if at is not None and event.start >= values.index[0].date():
            detail = f"Begins {event.start:%-d %b %Y}."
            notes.append(bends.Note(at, None, bends.PLAN, event.kind, detail))
    return bend_notes.ordered(notes)


def chart(version: Version, latest: pd.Series, notes: list = ()) -> go.Figure:
    """Draw what happened, with this version's forecast. ``latest`` may go past its start."""
    figure = go.Figure(
        go.Scatter(
            x=latest.index,
            y=latest,
            name="Your numbers",
            mode="lines",
            line={"color": ACTUAL_COLOR, "width": 2},
            hovertemplate="%{y:,.4~g}",
        )
    )
    values = version.values
    if values["low"].notna().all():
        figure.add_scatter(
            x=[*values.index, *values.index[::-1]],
            y=[*values["high"], *values["low"][::-1]],
            fill="toself",
            fillcolor=shade(COLOR, 0.18),
            line={"width": 0},
            hoverinfo="skip",
            showlegend=False,
        )
    if version.without is not None:
        figure.add_scatter(
            x=version.without.index,
            y=version.without,
            name="Without your plans",
            mode="lines",
            line={"color": COLOR, "width": 2, "dash": "dot"},
            hovertemplate="%{y:,.4~g}",
        )
    figure.add_scatter(
        x=values.index,
        y=values["mid"],
        name="Forecast",
        mode="lines",
        line={"color": COLOR, "width": 3},
        hovertemplate="%{y:,.4~g}",
    )
    bend_notes.mark(figure, notes, values["mid"])
    figure = layout(figure, rangemode="tozero", tickformat="~s")
    if version.frequency == "week":
        figure.update_xaxes(hoverformat="Week of %-d %b %Y")
    return figure


def read_upload(uploaded) -> pd.DataFrame:
    """Return a new file's table. A saved forecast opens at once instead."""
    content = uploaded.getvalue()
    if uploaded.name.lower().endswith(".json"):
        plan = own_data.from_file(content)
        next_turn()
        refresh_plans()
        st.session_state[PLAN] = plan
        st.session_state.pop(EXAMPLE, None)
        st.rerun()
    return own_data.read_table(content, uploaded.name)


def choose_area() -> str | None:
    """Ask where the figures are from. Return the county, city or state chosen, or None."""
    turn = st.session_state.get(TURN, 0)
    left, right = st.columns(2)
    state = left.selectbox(
        "State these figures are from (optional)",
        sorted(STATES, key=STATES.get),
        index=None,
        format_func=STATES.get,
        placeholder="Choose",
        key=f"own_state_{turn}",
    )
    local = areas.within(state) if state else {}
    place = right.selectbox(
        "County or city (optional)",
        list(local),
        index=None,
        format_func=local.get,
        placeholder="Choose" if local else "Choose a state first",
        disabled=not local,
        key=f"own_place_{turn}_{state}",
    )
    return place or state


def choose(table: pd.DataFrame, plan: Plan | None, read: Callable) -> None:
    """Ask what the columns mean, show what was found, and make the forecast."""
    dates, numbers = own_data.columns(table)
    turn = st.session_state.get(TURN, 0)
    with st.container(border=True, key="card_own_columns"):
        st.subheader("Check how we read your spreadsheet")
        left, right = st.columns(2)
        date_column = left.selectbox("Dates are in", dates, key=f"own_dates_{turn}")
        number_column = right.selectbox("Numbers are in", numbers, key=f"own_numbers_{turn}")
        days_first = own_data.day_first(table[date_column])
        if days_first is None:
            sample = table[date_column].dropna().iloc[0]
            days_first = (
                st.radio(
                    f"Dates such as {own_data.clean_name(str(sample).replace('/', '-'))} are",
                    ["Month first", "Day first"],
                    horizontal=True,
                    key=f"own_order_{turn}",
                )
                == "Day first"
            )
        earlier = plan.versions[-1] if plan else None
        kinds = list(KINDS)
        kind = st.radio(
            "What is each number?",
            kinds,
            index=kinds.index(earlier.kind) if earlier else 0,
            format_func=KINDS.get,
            key=f"own_kind_{turn}",
        )
        figures = own_data.check(
            table, date_column, number_column, kind, today(), days_first=days_first
        )
        if earlier and figures.frequency != earlier.frequency:
            raise Problem(
                f"These figures are by {figures.frequency}, and the open forecast is by "
                f"{earlier.frequency}. Start over to use them."
            )
        history = figures.history
        st.markdown(
            f"**{len(history):,} {figures.frequency}s**, from {history.index[0]:%-d %B %Y} to "
            f"{history.index[-1]:%-d %B %Y}. The latest is {number(history.iloc[-1])}."
        )
        for notice in figures.notices:
            st.markdown(f"- {notice}")
        st.line_chart(history, height=180, color=COLOR, x_label="", y_label="")
        area = plan.area if plan else choose_area()

        left, right = st.columns(2)
        name = plan.name if plan else ""
        if not plan:
            name = left.text_input(
                "Name", own_data.clean_name(number_column), max_chars=80, key=f"own_name_{turn}"
            )
        choices = own_data.AHEAD[figures.frequency]
        ahead = right.selectbox(
            "Forecast",
            list(choices),
            index=1,
            format_func=lambda a: f"The next {a}",
            key="own_ahead",
        )
        if st.button("Make the forecast", type="primary"):
            with st.spinner("Testing methods on your past figures"):
                events = earlier.events if earlier else ()
                if st.session_state.get(EXAMPLE):
                    events = own_data.example_events(today())
                state = earlier.state if earlier else None
                again = [cause.series for cause in earlier.causes] if earlier else []
                public = public_figures(read, state, again)
                version = own_data.forecast(figures, choices[ahead], today(), events, state, public)
            versions = (*plan.versions, version) if plan else (version,)
            st.session_state[PLAN] = Plan(
                own_data.clean_name(name), versions[-own_data.MOST_VERSIONS :], area
            )
            next_turn()
            refresh_plans()
            st.rerun()


def show_effects(version: Version) -> None:
    """Say what each kind of plan is expected to do, and how that is known."""
    if not version.effects:
        return
    st.markdown("**How your plans change the numbers**")
    for effect in version.effects:
        what = f"{effect.kind}{' (coming)' if effect.basis == GUESS else ''}"
        st.markdown(f"- **{what}:** {effect.describe()}")
    if version.without is not None and version.kind == TOTAL:
        extra = float(f"{version.values['mid'].sum() - version.without.sum():.2g}")
        st.markdown(f"Together, the coming plans change the total by about **{extra:+,.0f}**.")


def use_plans(plan: Plan, table: pd.DataFrame, read: Callable) -> None:
    """Forecast again with these plans, or say what is wrong with them."""
    try:
        events = own_data.read_events(table)
        with st.spinner("Measuring your past plans"):
            last = plan.versions[-1]
            public = public_figures(read, last.state, [cause.series for cause in last.causes])
            st.session_state[PLAN] = own_data.replan(plan, events, today(), last.state, public)
    except Problem as reason:
        st.warning(str(reason))
        return
    refresh_plans()
    st.rerun()


def show_causes(version: Version) -> None:
    """Say which public series were tested, and what each test found."""
    if not version.causes:
        return
    st.markdown(f"**Public data for {STATES[version.state]}**")
    for cause in version.causes:
        st.markdown(f"- **{CATALOGUE[cause.series].title}:** {cause.describe()}")


def try_causes(plan: Plan, read: Callable, state: str | None, series: list[str]) -> None:
    """Test public series and forecast again."""
    last = plan.versions[-1]
    try:
        with st.spinner("Testing public data on your past figures"):
            public = public_figures(read, state, series)
            st.session_state[PLAN] = own_data.replan(plan, last.events, today(), state, public)
    except Problem as reason:
        st.warning(str(reason))
        return
    refresh_plans()
    st.rerun()


def choose_causes(plan: Plan, read: Callable, hidden: frozenset[str]) -> None:
    """Pick public series to test against these figures, and forecast again."""
    last, offered = plan.versions[-1], causes.offered(hidden)
    st.subheader("Could public data improve your forecast?")
    st.markdown(
        "Pick public figures that could drive yours. Each is tested on your past, using only what "
        "had been published by then. **Most will not help**, and one that does not is left out."
    )
    with st.form(f"own_causes_{st.session_state.get(EDITS, 0)}"):
        left, right = st.columns([1, 2])
        codes = sorted(STATES, key=STATES.get)
        known = last.state or (areas.state_of(plan.area) if plan.area else None)
        state = left.selectbox(
            "Your state",
            codes,
            index=codes.index(known) if known else None,
            format_func=STATES.get,
            placeholder="Choose",
        )
        series = right.multiselect(
            "Public figures",
            offered,
            default=[c.series for c in last.causes if c.series in offered],
            format_func=lambda name: CATALOGUE[name].title,
            max_selections=own_data.MOST_CAUSES,
            placeholder=f"Up to {own_data.MOST_CAUSES}",
        )
        pressed = st.form_submit_button("Test them")
    if not pressed:
        return
    if series and not state:
        st.warning("Choose your state first.")
        return
    try_causes(plan, read, state, series)


def assess_figures(
    plan: Plan, read: Callable, hidden: frozenset[str], claude: assess_view.Claude
) -> None:
    st.subheader("Ask Claude to check your figures")
    st.markdown(
        "Claude can look for odd figures, read your plans from a flyer, and suggest which public "
        "data is worth testing. It does not make the forecast."
    )
    turn = st.session_state.get(EDITS, 0)
    assess_view.ask(plan, claude, today(), turn, hidden)
    if assess_view.ANSWER in st.session_state:
        assess_view.show_answer(
            plan,
            turn,
            lambda state, series: try_causes(plan, read, state, series),
            lambda table: use_plans(plan, table, read),
        )


def edit_plans(plan: Plan, read: Callable) -> None:
    """Add, change or remove past and coming plans, and forecast again with them."""
    st.subheader("Plans that change your numbers")
    st.markdown(
        "Add things you did or will do that change your numbers, such as a campaign or a closure. "
        "**Past dates matter most**, because they show how much each kind changes your numbers. "
        "Give the same name to plans that work alike."
    )
    names = own_data.EVENT_COLUMNS
    listed = own_data.events_table(plan.versions[-1].events)
    turn = st.session_state.get(EDITS, 0)
    with st.form(f"own_add_{turn}"):
        kind = st.text_input(names[0], max_chars=60, placeholder="Flyer campaign")
        left, middle, right = st.columns(3)
        # The default limits are ten years either side, which a long history can pass.
        limits = {"min_value": date(1900, 1, 1), "max_value": date(2100, 12, 31)}
        first = left.date_input(names[1], value=None, **limits)
        last = middle.date_input(
            names[2], value=None, help="Leave it empty for a single day.", **limits
        )
        guess = right.number_input(
            names[3],
            min_value=-100,
            max_value=500,
            value=None,
            placeholder="Optional",
            help="For a coming plan. 20 means 20% more while it runs. Leave it empty to use what "
            "past dates show.",
        )
        added = st.form_submit_button("Add this plan")
    if added and not (kind.strip() and first):
        st.warning("Each plan needs a name and a first day.")
    elif added:
        row = pd.DataFrame([[kind or None, first, last, guess]], columns=list(names))
        use_plans(plan, row if listed.empty else pd.concat([listed.astype(object), row]), read)
    if listed.empty:
        return
    st.caption(
        "Your list. Double-click a cell to change it. To remove a row, tick it on the left and "
        "press Delete."
    )
    edited = st.data_editor(
        listed,
        num_rows="dynamic",
        hide_index=True,
        width="stretch",
        key=f"own_events_{turn}",
        column_config={
            names[0]: st.column_config.TextColumn(max_chars=60),
            names[1]: st.column_config.DateColumn(format="D MMM YYYY"),
            names[2]: st.column_config.DateColumn(format="D MMM YYYY"),
            names[3]: st.column_config.NumberColumn(min_value=-100, max_value=500),
        },
    )
    if st.button("Use my changes"):
        use_plans(plan, edited, read)


def show_plan(plan: Plan) -> None:
    st.header(plan.name)
    if plan.area:
        st.caption(f"Figures for {areas.name_of(plan.area)}.")
    if st.session_state.get(EXAMPLE):
        st.info("This is an example. All of its figures are made up.")
    versions = list(range(len(plan.versions)))[::-1]
    chosen = versions[0]
    if len(versions) > 1:
        chosen = st.selectbox(
            "Version",
            versions,
            format_func=lambda n: (
                f"Version {n + 1}, made {plan.versions[n].made:%-d %b %Y}, figures to "
                f"{plan.versions[n].figures.index[-1]:%-d %b %Y}"
            ),
            key=f"own_version_{len(versions)}_{st.session_state.get(EDITS, 0)}",
        )
    version, latest = plan.versions[chosen], plan.versions[-1].figures
    values = version.values
    ranged = values["low"].notna().all()
    with st.container(border=True, key="card_own_forecast"):
        st.markdown(f"**{TITLES.get(version.method, 'Forecast')}**")
        notes = notes_for(version)
        st.plotly_chart(chart(version, latest, notes), config={"displayModeBar": False})
        bend_notes.key(notes, values["mid"])
        st.caption(
            "The solid colored line is the forecast."
            + (" The dotted line leaves out your plans." if version.without is not None else "")
            + (" The shaded area is designed to cover 8 in 10 outcomes." if ranged else "")
        )
        if version.kind == TOTAL:
            together = float(f"{values['mid'].sum():.3g}")
            st.markdown(
                f"Over the {len(values)} {version.frequency}s, that adds up to about "
                f"**{together:,.0f}**."
            )
        show_effects(version)
        show_causes(version)
        st.markdown(version.description)
        since = latest[latest.index.isin(values.index)].dropna()
        if len(since):
            expected = values["mid"].reindex(since.index)
            miss = (since - expected).abs().sum() / max(since.abs().sum(), 1e-9)
            st.markdown(
                f"**How it did:** {len(since)} of these {version.frequency}s have happened. The "
                f"forecast was off by {miss:.0%} on average."
            )
        st.caption(
            "It uses your past figures, the plans you list and any public data that passed the "
            "test. It does not know about public events yet."
        )
    slug = re.sub(r"\W+", "-", plan.name).strip("-").lower() or "forecast"
    with st.container(horizontal=True):
        st.download_button(
            "Save this forecast",
            own_data.to_file(plan),
            file_name=f"{slug}.json",
            mime="application/json",
            type="primary",
            on_click="ignore",
        )
        st.download_button(
            "Download the figures",
            values.round(2).to_csv(index_label=version.frequency, date_format="%Y-%m-%d"),
            file_name=f"{slug}.csv",
            mime="text/csv",
            on_click="ignore",
        )
        st.button("Start over", on_click=start_over)
    st.caption(
        "Save it before you leave, because nothing is kept here. The saved file holds your "
        "numbers, plans and every version. Open it on this page next time, then add newer figures."
    )


def show(
    read: Callable,
    hidden: frozenset[str] = frozenset(),
    claude: assess_view.Claude | None = None,
) -> None:
    """Draw the page. ``read`` returns public series by name, in the shared format.

    ``hidden`` holds the series nobody has approved yet. Without ``claude`` everything but the
    assessment works.
    """
    with st.container(key="own_numbers"):
        page(read, hidden, claude)


def page(read: Callable, hidden: frozenset[str], claude: assess_view.Claude | None) -> None:
    st.markdown(
        "Upload a spreadsheet of something you count, such as meals served each week, and see "
        "where it may be heading."
    )
    st.info(
        "Upload totals only, never records about people. Your file is read on the app's server "
        "and held in memory while this page is open. We do not store it"
        + (", and send it to Claude only if you ask." if claude else " or send it to anyone.")
    )
    plan = st.session_state.get(PLAN)
    if plan:
        show_plan(plan)
        if claude:
            assess_figures(plan, read, hidden, claude)
        edit_plans(plan, read)
        choose_causes(plan, read, hidden)
        if st.session_state.get(EXAMPLE):
            return
        st.subheader("Add newer figures to this forecast")
    uploaded = st.file_uploader(
        "A spreadsheet with your full history, or a forecast saved from this page"
        if not plan
        else "A spreadsheet with your full history, including the new figures",
        type=["csv", "xlsx", "json"],
        key=f"own_file_{st.session_state.get(TURN, 0)}",
    )
    if not plan:
        st.caption(
            "One column of dates and one of numbers, by day, week, month or quarter. Two years or "
            "more give a better forecast."
        )
        st.button("Try a made-up example", key="own_try", on_click=use_example)
    try:
        table = st.session_state.get(TABLE)
        if uploaded is not None:
            table = read_upload(uploaded)
            st.session_state.pop(TABLE, None)
            st.session_state.pop(EXAMPLE, None)
        if table is not None:
            choose(table, plan, read)
    except Problem as reason:
        st.warning(str(reason))
    except Exception as error:
        # Only the kind of error, because its text can quote the file.
        logging.error("Could not use an uploaded file: %s", type(error).__name__)
        st.error("This file could not be used. Check that it has one row per date.")
