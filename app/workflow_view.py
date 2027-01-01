"""The page of one forecast: five steps from choosing it to using it, and what lies behind it.

The number and its chart stay on the left while the step on the right changes. The address names
the series and the step, so that either can be shared.
"""

import logging

import assumptions_view
import backtest_view
import bend_notes
import copy_view
import forecasts_view
import pandas as pd
import scenarios_view
import shell
import streamlit as st
import versions_view
import what_if_colors
from forecasts_view import WITHOUT, Opened, against_base
from workspace_view import opened

from forecaster import assumptions, bends
from forecaster.method import FAULTY_LAST_YEAR, METHODS
from forecaster.series import CATALOGUE, library
from forecaster.targets import Target, actual, place

STEP = "step"
CHOOSE, BASE, WEIGH, WHAT_IF, USE = "choose", "base", "weigh", "what-ifs", "use"
COPY, RECORD, VERSIONS = "your-copy", "track-record", "versions"
STEPS = {
    CHOOSE: ("1. Choose", "Go back to every forecast"),
    BASE: ("2. Main forecast", "What happens if nothing new comes along"),
    WEIGH: ("3. Known changes", "Decide which known changes belong in the main forecast"),
    WHAT_IF: ("4. Try what-ifs", "See what a big event could do. Trying one saves nothing"),
    USE: ("5. Use it", "Compare, download or share it"),
}
BEHIND = {
    COPY: ("Your copy", ":material/edit_note:", "Change it for yourself. The shared one stays"),
    RECORD: ("Track record", ":material/fact_check:", "How far off past forecasts were"),
    VERSIONS: ("Versions", ":material/history:", "Every saved version, who ran it and why"),
}
METHODS_BY_ID = {method.id: method for method in METHODS}
SIMPLE = (
    "Do not use this forecast for planning yet. It comes from a simple method that is not accurate "
    "enough."
)


def go(step: str) -> None:
    st.query_params[STEP] = step


def step_now() -> str:
    named = st.query_params.get(STEP)
    return named if named in STEPS | BEHIND and named != CHOOSE else BASE


def stepper(now: str, list_page) -> None:
    with st.container(key="steps", horizontal=True):
        for step, (title, helps) in STEPS.items():
            with st.container(key=shell.keyed("step", step, step == now), width="content"):
                if step == CHOOSE:
                    if st.button(title, help=helps, key="go_choose"):
                        st.switch_page(list_page)
                else:
                    st.button(title, help=helps, key=f"go_{step}", on_click=go, args=(step,))
        for step, (title, icon, helps) in BEHIND.items():
            with st.container(key=shell.keyed("step", step, step == now), width="content"):
                st.button(
                    title,
                    help=helps,
                    icon=icon,
                    key=f"go_{step}",
                    on_click=go,
                    args=(step,),
                )


def onward(step: str) -> None:
    """Offer the next step at the end of this one."""
    order = list(STEPS)
    after = order[order.index(step) + 1]
    st.button(
        f"Next: {STEPS[after][0].split('. ')[1].lower()}",
        icon=":material/arrow_forward:",
        icon_position="right",
        key="onward",
        on_click=go,
        args=(after,),
    )


def number(
    target: Target,
    happened: pd.Series,
    values: pd.Series,
    limits: pd.DataFrame,
    over: str = "",
    at: pd.Timestamp | None = None,
    against: tuple[str, float] | None = None,
    range_is: str = "designed to cover 8 in 10 outcomes",
) -> None:
    """Draw the figure this step gives, with what it is compared with and its range."""
    at = values.index[-1] if at is None else at
    if against is None and len(happened):
        against = (f"in {target.period(happened.index[-1])}", happened.iloc[-1])
    versus = ""
    if against:
        name, before = against
        versus = f"{shell.moved(target, values[at], before)} {name}"
    under = ""
    if at in limits.index:
        low, high = (shell.in_words(target, limits.loc[at, side]) for side in ("low", "high"))
        under = f"Range: {low} to {high}, {range_is}"
    over = over or f"Main forecast: {target.name}"
    shell.headline(
        f"{over} in {target.period(at)}", shell.in_words(target, values[at]), versus, under
    )


def draw(target: Target, happened, main, *lines, notes=(), **options) -> None:
    notes = bend_notes.ordered(notes)
    figure = forecasts_view.chart(target, happened, main, *lines, notes=notes, **options)
    st.plotly_chart(figure, config={"displayModeBar": False}, key=f"chart_{target.series}")
    bend_notes.key(notes, main)


def approved_notes(shown: Opened, target: Target, assumption_store) -> tuple:
    """Note where each assumption saved in this version begins."""
    if WITHOUT not in shown.lines:
        return ()
    saved = shown.cases[0].description
    try:
        agreed = assumptions_view.approved_now(assumption_store, target.series)
    except Exception:
        logging.exception("Could not read the approved assumptions")
        agreed = []
    # The version names what it holds, which may differ from what is approved today.
    held = [one.assumption for one in agreed if one.assumption.title in saved]
    plain = shown.lines[WITHOUT]
    if len(held) == 1:
        return bend_notes.added(shown.base, plain, held[0].starts, held[0].title)
    if held:
        # Their effects are saved added together, so none is given a size of its own.
        return tuple(
            note
            for one in held
            for note in bend_notes.added(shown.base, shown.base, one.starts, one.title)
        )
    first = (shown.base - plain).abs().gt(0).idxmax()
    return bend_notes.added(shown.base, plain, first, "Approved assumptions")


def compared_notes(shown: Opened, labels: list[str], colors: dict[str, str]) -> tuple:
    """Note where each what-if chosen for comparison leaves the base case."""
    notes = []
    for case in shown.what_ifs:
        if case.label in labels:
            apart = (shown.lines[case.label] / shown.base - 1).abs() > 0.005
            if apart.any():
                notes.append(
                    bends.Note(
                        apart.idxmax(),
                        None,
                        bends.WHAT_IF,
                        f"{case.title} ({case.label}"
                        f"{scenarios_view.chance(shown.forecast.series, case.title)})",
                        f"Its effect on the forecast begins in {apart.idxmax():%b %Y}.",
                        colors[case.label],
                    )
                )
    return tuple(notes)


def pick_version(saved: list, target: Target):
    by_number = {forecast.number: forecast for forecast in reversed(saved)}
    chosen = st.selectbox(
        "Version",
        list(by_number),
        format_func=lambda n: forecasts_view.described(by_number[n]),
        key=f"version_of_{target.series}",
        help="New figures or a decision make a new version. Earlier ones never change.",
    )
    return by_number[chosen]


def base_step(shown: Opened, target: Target) -> None:
    forecast = shown.forecast
    st.subheader(f"{target.name}: the forecast if nothing new happens")
    method = METHODS_BY_ID.get(forecast.method)
    if forecast.method == FAULTY_LAST_YEAR and target.frequency == "month":
        st.warning(
            "This version has a fault: its second year starts from the wrong level. Do not use "
            "figures more than a year ahead. The next weekly data load saves a corrected version."
        )
    st.markdown(method.explained if method else shown.cases[0].description)
    st.markdown(target.assumes)
    st.markdown(f"It uses figures up to {target.period(forecast.data_to)}.")
    if WITHOUT in shown.lines:
        change = against_base(shown.lines[WITHOUT], shown.base, target)
        st.info(
            "This forecast includes the changes that people approved. The dashed line shows the "
            f"forecast without them. On average, that line is {change}."
        )
    with st.expander("How accurate is it?"):
        st.markdown(shown.cases[0].description)
    st.caption(f"Saved as {forecast.id}. {target.source_note}")
    onward(BASE)


def use_step(shown: Opened, target: Target, state: str) -> list[str]:
    """Draw what is in the forecast and the ways to take it away. Return the cases to compare."""
    st.subheader(f"Download or share the {target.name} forecast")
    names = {
        case.label: f"{case.label}: {case.title}" + scenarios_view.chance(target.series, case.title)
        for case in shown.what_ifs
    }
    chosen = []
    if names:
        chosen = st.multiselect(
            "Compare with what-ifs you planned for",
            list(names),
            format_func=names.get,
            max_selections=what_if_colors.MOST,
            key=f"scenarios_{shown.forecast.number}",
        )
    else:
        st.caption(
            "This forecast has no saved what-ifs. To save one, go to **Try what-ifs** and choose "
            "**Plan for it**."
        )
    st.download_button(
        "Download these figures",
        forecasts_view.figures(shown, target, state).to_csv(index=False),
        file_name=f"{shown.forecast.id}-{state}.csv",
        mime="text/csv",
        type="primary",
        icon=":material/download:",
        key=f"download_{target.series}",
    )
    link = shell.address()
    if link:
        st.markdown("**Link to this page**")
        st.code(link, language=None, wrap_lines=True)
        st.caption("This link opens the latest version of the forecast for the same state.")
    st.markdown("**What the download includes**")
    forecasts_view.list_cases(shown, target)
    st.caption(
        "An upside is higher than the main forecast and a downside is lower. The words do not mean "
        "good or bad."
    )
    st.caption(f"{shown.forecast.id}: {shown.forecast.description} Run by {shown.forecast.run_by}.")
    return chosen


def show(
    state: str,
    histories: dict[str, pd.DataFrame],
    store,
    assumption_store,
    list_page,
    research_page=None,
) -> None:
    target = opened()
    if target is None:
        st.info("Choose a forecast from the list first.")
        st.page_link(list_page, label="All forecasts", icon=":material/arrow_back:")
        return
    now = step_now()
    stepper(now, list_page)
    covers = library.covers(CATALOGUE[target.series], state)
    if covers:
        st.caption(f"{place(state)}. {covers}.")
    # The track record is read from files, so it works without saved forecasts.
    if now == RECORD:
        backtest_view.show(state, target)
        return
    try:
        saved = forecasts_view.read_forecasts(store)
    except Exception:
        logging.exception("Could not load forecasts")
        st.error(
            "The forecasts could not be loaded. The weekly data load creates their tables, "
            "so they may not exist yet."
        )
        return
    versions = [forecast for forecast in saved if forecast.series == target.series]
    outcomes = histories.get(target.series)
    if not versions or outcomes is None:
        st.info(
            f"No forecast of the {target.noun} can be shown yet. The weekly data load saves "
            "one. On local files, run `python -m forecaster.forecasts`."
        )
        return
    if now == VERSIONS:
        versions_view.show(store, versions)
        return
    draw_step(now, state, target, outcomes, store, assumption_store, versions, research_page)


def covered(store, series: str) -> set[str]:
    """Return the scenarios that approved assumptions already hold, or none if unreadable."""
    try:
        return assumptions.overlapped(assumptions_view.approved_now(store, series))
    except Exception:
        logging.exception("Could not read the approved assumptions")
        return set()


def draw_step(
    now: str,
    state: str,
    target: Target,
    outcomes: pd.DataFrame,
    store,
    assumption_store,
    versions: list,
    research_page,
) -> None:
    left, right = st.columns([3, 2], gap="medium")
    happened = forecasts_view.history_of(target, state, outcomes)
    # The step comes first, because what is chosen there decides what the chart shows.
    with right, st.container(border=True, key="panel_card"):
        forecast = pick_version(versions, target) if now in (BASE, USE) else versions[-1]
        shown = forecasts_view.opened(state, target, outcomes, store, forecast)
        if shown.base.empty:
            st.info("This forecast has no figures for this state.")
            return
        note, picture = "", None
        if now == BASE:
            base_step(shown, target)
        elif now == WEIGH:
            picture = assumptions_view.weigh(
                state, target, outcomes, store, assumption_store, forecast, research_page
            )
            onward(WEIGH)
        elif now == WHAT_IF:
            picture = scenarios_view.show(
                state, target, outcomes, store, forecast, covered(assumption_store, target.series)
            )
            onward(WHAT_IF)
        elif now == COPY:
            picture = copy_view.show(state, target, outcomes, store, assumption_store, forecast)
        else:
            compared = use_step(shown, target, state)
    version = shown.forecast
    known = actual(outcomes, target, state)
    # The swings are read from the forecast with nothing added, so that they are not confused.
    swings = tuple(
        bends.moves(
            shown.lines.get(WITHOUT, shown.base),
            known[known.index <= pd.Timestamp(version.data_to)],
            target.frequency,
            version.method,
            target.is_rate,
        )
    )
    with left, st.container(border=True, key="stay_card"):
        if now == WEIGH and picture:
            number(
                target,
                happened,
                picture.changed,
                picture.limits,
                f"With this change: {target.name}",
                against=("without this change", picture.before.iloc[-1]),
            )
            draw(
                target,
                happened,
                picture.changed,
                {"Without this change": picture.before},
                {"With it": picture.limits},
                name="With this change",
                notes=swings + picture.notes,
            )
            note = (
                "This is a preview, and nothing is saved yet. It shows this change alone, without "
                "any other approved changes."
            )
        elif now == COPY and picture:
            number(
                target,
                happened,
                picture.changed,
                picture.limits,
                f"Your copy: {target.name}",
                against=("the shared forecast", picture.before.iloc[-1]),
                range_is="the same as the shared forecast"
                if picture.changed.equals(picture.before)
                else "adjusted for your changes",
            )
            draw(
                target,
                happened,
                picture.changed,
                {"Shared forecast": picture.before},
                {"Your copy": picture.limits},
                name="Your copy",
                notes=swings + picture.notes,
            )
            note = "The solid line is your copy. The dashed line is the shared forecast."
        elif now == WHAT_IF and picture:
            picture, every = picture
            named = picture.label
            number(
                target,
                happened,
                picture.values,
                picture.limits,
                f"If this what-if happens: {target.name}",
                at=picture.at,
                against=("the main forecast", picture.expected[picture.at]),
                range_is="depending on how large the effect is",
            )
            draw(
                target,
                happened,
                picture.expected,
                {one.label: one.values for one in every},
                {named: picture.limits},
                colors={one.label: one.color for one in every},
                ends={one.label: one.likely for one in every if one.known},
                picked=named,
                notes=swings
                + approved_notes(shown, target, assumption_store)
                + bend_notes.added(
                    picture.values,
                    picture.expected,
                    picture.begins,
                    f"{picture.title} (what-if, {picture.likely})",
                    bends.WHAT_IF,
                    picture.color,
                ),
            )
            note = (
                "Each dashed line shows the forecast if that one event happens. Their effects are "
                "not added together. The thicker dashed line is the what-if you chose, and its "
                "shaded area shows a smaller or larger effect. The vertical axis does not start at "
                "zero."
            )
        else:
            labels = compared if now == USE else []
            chances = {
                case.label: scenarios_view.chance(target.series, case.title)
                for case in shown.what_ifs
            }
            titles = {label: f"What-if {label}{chances[label]}" for label in labels}
            lines = {titles[label]: shown.lines[label] for label in labels}
            colors = what_if_colors.for_cases(target, shown.what_ifs)
            if WITHOUT in shown.lines:
                lines = {WITHOUT: shown.lines[WITHOUT]} | lines
            bands = {"Base": shown.limits["Base"]}
            number(target, happened, shown.base, shown.limits["Base"])
            notes = swings + approved_notes(shown, target, assumption_store)
            notes += compared_notes(shown, labels, colors)
            draw(
                target,
                happened,
                shown.base,
                lines,
                bands,
                notes=notes,
                colors={titles[label]: colors[label] for label in labels},
                ends={titles[label]: label for label in labels},
            )
            note = "The solid colored line is the main forecast. It assumes nothing new happens."
            note += forecasts_view.shading(bands, labels)
        st.caption(note)
        st.warning(SIMPLE, icon=":material/info:")
