"""The All forecasts page, which has a card for every entry in ``TARGETS``."""

import logging

import answers as decided
import forecasts_view
import pandas as pd
import series_look
import shell
import streamlit as st

from forecaster import scenarios
from forecaster.forecasts.record import Forecast
from forecaster.method import METHODS
from forecaster.series import CATALOGUE, library
from forecaster.targets import TARGETS, Target, actual, place

OPEN = "open_forecast"
"""The series whose page was opened last."""
PARAMETER = "series"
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
    with st.container(border=True, height="stretch", key=f"tile_{target.series}_card"):
        st.subheader(series_look.label(target.series))
        series = pd.Series(dtype=float) if outcomes is None else actual(outcomes, target, state)
        if series.empty:
            st.caption("No figures for this state.")
        else:
            when = target.period(series.index[-1])
            st.metric(
                when[0].upper() + when[1:],
                target.format(series.iloc[-1]),
                shell.year_on_year(series, target),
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
                lines.append(f"{count} what-if scenario{'s' * (count > 1)} to answer")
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
    st.markdown(
        "Choose a figure to see where it may be heading. Figures are for "
        f"{place(state).replace('All', 'all')}."
    )
    try:
        saved = forecasts_view.read_forecasts(store)
        answers = decided.scenarios(store) if saved else []
    except Exception:
        logging.exception("Could not load forecasts")
        saved, answers = [], None
        st.error(
            "The saved forecasts could not be loaded. The weekly data load creates their tables, "
            "so they may not exist yet."
        )
    query = st.text_input(
        "Search forecasts",
        icon=":material/search:",
        placeholder="Name, topic, or an ID such as F-0001",
    )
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
