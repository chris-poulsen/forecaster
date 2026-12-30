"""The Forecasts page, which lists every forecast, and the page of one forecast.

A forecast's page holds its base case, scenarios, track record and versions. The address names the
series, so a link to it can be shared. Every entry in ``TARGETS`` gets a card and a page.
"""

import logging
from collections.abc import Callable

import backtest_view
import forecasts_view
import pandas as pd
import scenarios_view
import series_look
import streamlit as st
import versions_view

from forecaster import scenarios
from forecaster.forecasts.record import Forecast
from forecaster.method import METHODS
from forecaster.series import CATALOGUE, library
from forecaster.targets import TARGETS, Target, actual, place

OPEN = "open_forecast"
"""The series whose page was opened last."""
PARAMETER = "series"
FORECAST, SCENARIOS, RECORD, VERSIONS = "Forecast", "Scenarios", "Track record", "Versions"
COLUMNS = 2
SPARK_YEARS = 3
METHOD_TITLES = {method.id: method.title for method in METHODS}


def search(query: str, saved: list[Forecast], hidden: frozenset[str] = frozenset()) -> list[Target]:
    """Find forecasts by name, topic or the ID of any of their versions, but not ``hidden``."""
    words = query.lower().split()
    ids: dict[str, str] = {}
    for forecast in saved:
        ids[forecast.series] = f"{ids.get(forecast.series, '')} {forecast.id}"
    return [
        target
        for target in TARGETS.values()
        if target.series not in hidden
        and all(
            word
            in f"{target.name} {target.noun} {CATALOGUE[target.series].category}"
            f"{ids.get(target.series, '')}".lower()
            for word in words
        )
    ]


def waiting(target: Target, answers) -> int:
    """Count the suggested scenarios that nobody has answered."""
    return sum(
        scenario.series == target.series and scenarios.is_waiting(scenario, answers)
        for scenario in scenarios.load_all()
    )


def tile(target: Target, state: str, outcomes, versions: list[Forecast], answers, page) -> None:
    with series_look.card(target, "tile", height="stretch"):
        st.subheader(series_look.label(target.series))
        series = pd.Series(dtype=float) if outcomes is None else actual(outcomes, target, state)
        if series.empty:
            st.caption("No figures for this state.")
        else:
            latest = series.index[-1]
            earlier = series.get(latest - target.year)
            change = None
            if earlier:
                moved = series.iloc[-1] - earlier
                change = f"{moved:+.1f} points" if target.is_rate else f"{moved / earlier:+.1%}"
                change += " in a year"
            when = target.period(latest)
            st.metric(
                when[0].upper() + when[1:],
                target.format(series.iloc[-1]),
                change,
                # Neither direction is good or bad in itself.
                delta_color="off",
                chart_data=series.iloc[-SPARK_YEARS * target.per_year :].tolist(),
            )
            covers = library.covers(CATALOGUE[target.series], state)
            if covers:
                st.caption(f"{covers}.")
        if versions:
            forecast = versions[-1]
            lines = [f"**{forecast.id}** · {METHOD_TITLES.get(forecast.method, forecast.method)}"]
            count = waiting(target, answers) if answers is not None else 0
            if count:
                lines.append(f"{count} scenario{'s' * (count > 1)} waiting for your answer")
            st.markdown("  \n".join(lines))
        else:
            st.markdown("Not saved yet")
        st.page_link(
            page,
            label=f"Open {target.name}",
            icon=":material/arrow_forward:",
            query_params={PARAMETER: target.series},
        )


def show_list(
    state: str,
    histories: dict[str, pd.DataFrame],
    store,
    page,
    hidden: frozenset[str] = frozenset(),
) -> None:
    """Draw a card per forecast. ``page`` is the page that shows one of them.

    ``hidden`` holds the suggested series that nobody has approved.
    """
    st.title("Forecasts")
    st.caption(f"{place(state)}. Open one to see its scenarios, track record and versions.")
    try:
        saved = forecasts_view.read_forecasts(store)
        answers = store.answers() if saved else []
    except Exception:
        logging.exception("Could not load forecasts")
        saved, answers = [], None
        st.error(
            "The saved forecasts could not be loaded. The weekly data load creates their tables, "
            "so they may not exist yet."
        )
    query = st.text_input("Search forecasts", placeholder="Name, topic, or an ID such as F-0001")
    found = search(query, saved, hidden)
    if not found:
        st.info("No forecast matches. Try fewer words.")
        return
    for start in range(0, len(found), COLUMNS):
        for column, target in zip(
            st.columns(COLUMNS), found[start : start + COLUMNS], strict=False
        ):
            versions = [forecast for forecast in saved if forecast.series == target.series]
            with column:
                tile(target, state, histories.get(target.series), versions, answers, page)
    st.caption("Small charts show the last three years, each on its own scale.")


def opened() -> Target | None:
    """Return the series named in the address, or else the one opened last."""
    named = st.query_params.get(PARAMETER)
    if named in TARGETS:
        st.session_state[OPEN] = named
    series = st.session_state.get(OPEN)
    if series is not None and named != series:
        st.query_params[PARAMETER] = series
    return TARGETS.get(series)


def show_one(
    state: str,
    histories: dict[str, pd.DataFrame],
    store,
    list_page,
    covered: Callable[[str], set[str]] = lambda series: set(),
) -> None:
    """``covered`` names the scenarios of a series that approved assumptions already hold."""
    target = opened()
    st.page_link(list_page, label="All forecasts", icon=":material/arrow_back:")
    if target is None:
        st.info("Choose a forecast from the list first.")
        return
    st.title(series_look.label(target.series))
    covers = library.covers(CATALOGUE[target.series], state)
    st.caption(f"{place(state)}. {covers}." if covers else place(state))
    part = (
        st.segmented_control(
            "Show",
            [FORECAST, SCENARIOS, RECORD, VERSIONS],
            default=FORECAST,
            label_visibility="collapsed",
            key=f"part_of_{target.series}",
        )
        or FORECAST
    )
    # The track record is read from files, so it works without saved forecasts.
    if part == RECORD:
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
    elif part == SCENARIOS:
        scenarios_view.show(state, target, outcomes, store, versions[-1], covered(target.series))
    elif part == VERSIONS:
        versions_view.show(store, versions)
    else:
        forecasts_view.show(state, target, outcomes, store, versions)
