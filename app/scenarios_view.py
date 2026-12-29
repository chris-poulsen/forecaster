"""The Scenarios page: what-ifs suggested by AI, and a person's answer to each."""

import logging
from datetime import UTC, date, datetime

import pandas as pd
import series_picker
import streamlit as st
from forecasts_view import (
    KIND_NAMES,
    against_base,
    band,
    chart,
    line,
    read_cases,
    read_forecasts,
    read_values,
)
from versions_view import read_all_cases

from forecaster import forecasts, scenarios
from forecaster.forecasts.record import Answer, Forecast
from forecaster.scenarios import Scenario
from forecaster.targets import ALL_STATES, TARGETS, actual, place

HISTORY_MONTHS = 24
STRENGTHS = {0.5: "Half as large", 1.0: "As large as before", 1.5: "Half as large again"}
SAID = {
    "plan": "Planning for it",
    "not expected": "Not expected",
    "possible, not planned": "Possible, not planned for",
}


def status(scenario: Scenario, answers: list[Answer], number: int, labels: dict[str, str]) -> str:
    """Say where a scenario stands, in a few words."""
    answer = scenarios.latest_answers(answers).get(scenario.id)
    if answer is None:
        return "Waiting for your answer"
    if scenarios.is_waiting(scenario, answers):
        return "Changed since the last answer"
    if answer.answer == "plan" and scenario.title not in labels:
        return f"Planned for earlier, not in {forecasts.forecast_id(number)}"
    return f"{SAID[answer.answer]}, {answer.reviewer}, {answer.answered:%-d %b %Y}"


def starts(data_to: date) -> list[date]:
    """Return the months a scenario could start in, from this month to a year and a half on."""
    this_month = pd.Timestamp(datetime.now(UTC).date()).replace(day=1)
    first = max(this_month, pd.Timestamp(data_to) + pd.DateOffset(months=1))
    last = pd.Timestamp(data_to) + pd.DateOffset(months=18)
    return [month.date() for month in pd.date_range(first, max(first, last), freq="MS")]


def record(store, forecast: Forecast, scenario: Scenario, households, answer: str) -> None:
    """Save the answer given in the form. Runs before the page is drawn."""
    form = st.session_state
    reviewer = form["scenario_reviewer"].strip()
    comment = form["scenario_comment"].strip()
    if not reviewer:
        form["scenario_result"] = ("warning", "Type your name first.")
        return
    try:
        if answer == "plan":
            with st.spinner("Saving. This can take a minute."):
                case = scenarios.plan(
                    store,
                    forecast,
                    scenario,
                    households,
                    starts=form.get(f"start_{scenario.id}")
                    or scenarios.first_month(scenario, forecast.data_to),
                    strength=form[f"strength_{scenario.id}"],
                    reviewer=reviewer,
                    comment=comment,
                )
            done = f"Saved as {forecast.id} {case.label}. Compare it on the Forecasts page."
        else:
            scenarios.put_away(store, scenario, answer, reviewer, comment)
            done = f"Recorded: {SAID[answer].lower()}."
    except ValueError as reason:
        form["scenario_result"] = ("warning", f"Not saved: {reason}.")
        return
    except Exception:
        logging.exception("Could not save the answer")
        form["scenario_result"] = (
            "error",
            "This could not be saved completely. The app's log gives the reason. Check the "
            "Forecasts page before trying again.",
        )
        return
    finally:
        # The lists have grown, or may have.
        read_cases.clear()
        read_all_cases.clear()
    form["scenario_comment"] = ""
    form["scenario_result"] = ("success", done)


def why(scenario: Scenario) -> None:
    st.markdown(f"**Why consider it?** {scenario.signs}")
    names = ", ".join(f"{case.name} ({case.began:%B %Y})" for case in scenario.cases)
    figures = TARGETS[scenario.series].figures
    st.markdown(f"**What sets the size?** {figures[0].upper()}{figures[1:]} after: {names}.")
    st.markdown("**What it leaves out**\n" + "\n".join(f"- {text}" for text in scenario.leaves_out))
    links = ", ".join(f"[{report.publisher}]({report.url})" for report in scenario.reports)
    st.caption(f"Sources: {links}. Drafted by AI on {scenario.drafted:%-d %B %Y}.")


def answer_form(store, forecast: Forecast, scenario: Scenario, households: pd.DataFrame) -> None:
    st.markdown("**Your answer**")
    left, right = st.columns(2)
    left.text_input("Your name", key="scenario_reviewer")
    right.text_input("Comment (optional)", key="scenario_comment")
    buttons = st.columns(3)
    texts = {
        "plan": "Plan for it",
        "not expected": "I don't expect this",
        "possible, not planned": "Possible, but I won't plan for it",
    }
    for column, (answer, text) in zip(buttons, texts.items(), strict=True):
        column.button(
            text,
            type="primary" if answer == "plan" else "secondary",
            width="stretch",
            on_click=record,
            args=(store, forecast, scenario, households, answer),
        )
    result = st.session_state.pop("scenario_result", None)
    if result:
        kind, text = result
        getattr(st, kind)(text)
    st.caption(
        "Planning for it saves it beside the base case and carries it to each new one. The other "
        "two put it away with your comment. It comes back only if the suggestion changes. You "
        "can answer again at any time. Names are not checked."
    )


def scenario_card(
    target, state: str, scenario: Scenario, forecast: Forecast, base, outcomes, store
) -> None:
    with series_picker.card(target, "scenario"):
        st.caption(series_picker.label(target.series))
        st.subheader(f"What if: {scenario.title[0].lower()}{scenario.title[1:]}")
        st.markdown(scenario.summary)
        left, right = st.columns(2)
        begins = scenarios.first_month(scenario, forecast.data_to)
        if scenario.continues_from:
            left.markdown(f"**Start**  \nAlready under way since {scenario.continues_from:%B %Y}")
        else:
            months = starts(forecast.data_to)
            begins = left.selectbox(
                "Start",
                months,
                index=months.index(begins) if begins in months else 0,
                format_func=lambda month: f"{month:%B %Y}",
                key=f"start_{scenario.id}",
            )
        strength = right.selectbox(
            "Strength",
            list(STRENGTHS),
            index=1,
            format_func=STRENGTHS.get,
            key=f"strength_{scenario.id}",
        )
        values = scenarios.apply(scenario, base, outcomes, forecast.data_to, begins, strength)
        happened = actual(outcomes, target, state).iloc[-HISTORY_MONTHS:]
        what_if = line(values, target, state, outcomes, forecast.data_to)
        expected = line(base, target, state, outcomes, forecast.data_to)
        limits = band(values, target, state, outcomes, forecast.data_to)
        st.plotly_chart(
            chart(target, happened, expected, {"What if": what_if}, {"What if": limits}),
            config={"displayModeBar": False},
        )
        # A rate can rise and fall back, so it is read where it is furthest from the base case.
        at = (what_if - expected).abs().idxmax() if target.is_rate else what_if.index[-1]
        low, high = limits.loc[at]
        unit = "" if target.is_rate else f" {target.noun}"
        st.markdown(
            f"{'At most, in' if target.is_rate else 'By'} {at:%B %Y}: about "
            f"**{target.approximately(what_if[at])}**{unit}, against "
            f"{target.approximately(expected[at])} in the base case "
            f"(**{against_base(what_if[[at]], expected[[at]], target)}**). "
            f"The range is {target.approximately(low)} to {target.approximately(high)}."
        )
        if state != ALL_STATES:
            st.caption("The same percentage is used in every state. Real effects would differ.")
        why(scenario)
        st.divider()
        answer_form(store, forecast, scenario, outcomes)


def show(state: str, histories: dict[str, pd.DataFrame], store) -> None:
    st.title("Scenarios")
    st.caption(f"What-ifs beside the base case, for {place(state).replace('All', 'all')}")
    picked = series_picker.pick()
    if not picked:
        return
    try:
        saved = read_forecasts(store)
        answers = store.answers() if saved else []
    except Exception:
        logging.exception("Could not load scenarios")
        st.error(
            "The scenarios could not be loaded. The weekly data load creates their table, so it "
            "may not exist yet."
        )
        return
    st.warning(
        "None of these is a prediction. AI suggested them, and past figures set their size. "
        "The base case, on the Forecasts page, is the one we forecast. It assumes nothing changes "
        "beyond the usual time of year."
    )

    rows, library = [], {}
    for target in picked:
        outcomes = histories.get(target.series)
        versions = [forecast for forecast in saved if forecast.series == target.series]
        if not versions or outcomes is None:
            st.info(
                f"Scenarios for the {target.noun} need a saved base case. The weekly data load "
                "saves the first one."
            )
            continue
        forecast = versions[-1]
        cases = read_cases(store, forecast.ref)
        base = read_values(store, cases[0].ref)
        if line(base, target, state, outcomes, forecast.data_to).empty:
            st.info(f"The latest forecast of the {target.noun} has no figures for this state.")
            continue
        labels: dict[str, str] = {}
        for case in cases[1:]:
            labels[case.title] = ", ".join(filter(None, [labels.get(case.title), case.label]))
        # What is already under way comes first, then what has the most past cases behind it.
        suggested = sorted(
            (scenario for scenario in scenarios.load_all() if scenario.series == target.series),
            key=lambda scenario: (scenario.continues_from is None, -len(scenario.cases)),
        )
        for scenario in suggested:
            try:
                values = scenarios.apply(scenario, base, outcomes, forecast.data_to)
                direction = forecasts.direction(values, base)
            except (KeyError, ValueError):
                logging.exception("Could not size %s", scenario.id)
                st.info(f"The figures are too short to size: {scenario.title}.")
                continue
            library[scenario.id] = (target, scenario, forecast, base, outcomes)
            rows.append(
                {
                    "Series": target.name,
                    "Scenario": scenario.title,
                    "Direction": KIND_NAMES[direction],
                    "Status": status(scenario, answers, forecast.number, labels),
                    "Saved as": labels.get(scenario.title, ""),
                }
            )
    if not library:
        return

    with st.container(border=True, key="suggestions_card"):
        st.subheader("Suggested scenarios")
        st.dataframe(pd.DataFrame(rows), hide_index=True)
        st.caption(
            "Upside means higher than the base case, and downside means lower. Neither word says "
            "whether that is good."
        )

    chosen = st.selectbox(
        "Scenario to look at",
        list(library),
        format_func=lambda key: f"{library[key][0].name}: {library[key][1].title}",
    )
    target, scenario, forecast, base, outcomes = library[chosen]
    scenario_card(target, state, scenario, forecast, base, outcomes, store)
