"""The **Try what-ifs** step of a forecast: scenarios suggested by AI, and a person's answers."""

import logging
from collections.abc import Collection
from dataclasses import dataclass
from datetime import UTC, date, datetime

import answers as decided
import pandas as pd
import shell
import streamlit as st
import what_if_colors
from forecasts_view import (
    band,
    line,
    read_cases,
    read_values,
)
from versions_view import read_all_cases

from forecaster import forecasts, scenarios
from forecaster.forecasts.record import Answer, Forecast
from forecaster.scenarios import Likelihood, Scenario
from forecaster.targets import ALL_STATES, TARGETS

STRENGTHS = {0.5: "Half as large", 1.0: "Same as past events", 1.5: "1.5 times as large"}
ESTIMATED = STRENGTHS | {1.0: "Same as the estimate"}
SAID = {
    "plan": "Planning for it",
    "not expected": "Not expected",
    "possible, not planned": "Possible, not planned for",
}


def status(scenario: Scenario, answers: list[Answer], number: int, labels: dict[str, str]) -> str:
    """Say where a scenario stands, in a few words."""
    answer = scenarios.latest_answers(answers).get(scenario.id)
    if answer is None:
        return ""
    if scenarios.is_waiting(scenario, answers):
        return "Changed since the last answer"
    if answer.answer == "plan" and scenario.title not in labels:
        return f"Planned for earlier, not in {forecasts.forecast_id(number)}"
    return f"{SAID[answer.answer]}, {answer.reviewer}, {answer.answered:%-d %b %Y}"


def today() -> date:
    return datetime.now(UTC).date()


def chance(series: str, title: str) -> str:
    """Return ", 4% chance" for a saved what-if, or words that say nobody has looked."""
    found = scenarios.of_saved(series, title)
    return f", {found.short}" if found else ", chance not yet researched"


def likelihood(found: Likelihood | None) -> None:
    """Draw how likely the chosen what-if is, and where that number comes from."""
    if found is None:
        st.markdown("**How likely is it?** We have not researched the chance of this yet.")
        return
    st.markdown(
        f"**How likely is it?** We estimate {found.sentence}. Our confidence in this estimate is "
        f"{found.sure}. {found.rests_on}"
    )
    if found.is_old(today()):
        st.warning(
            f"This estimate dates from {found.researched:%-d %B %Y} and is due for an update."
        )
    with st.expander("How we estimated the chance"):
        st.markdown(found.how)
        st.markdown(
            f"**Range:** the evidence supports a chance as low as {found.low:g}% or as high as "
            f"{found.high:g}%."
        )
        st.markdown(f"**What would change our estimate:** {found.would_change}")
        st.markdown("**Sources**")
        for source in found.sources:
            st.markdown(f"- “{source.passage}” [{source.publisher}]({source.url})")
        st.caption(
            f"Claude researched this on {found.researched:%-d %B %Y}. The chance is for the event "
            "itself. If it happens, the figures could still differ from the dashed line."
        )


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
            done = f"Saved as {forecast.id} {case.label}. Choose **Use it** above to compare it."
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
            "Versions list before trying again.",
        )
        return
    finally:
        # The lists have grown, or may have.
        read_cases.clear()
        read_all_cases.clear()
        decided.clear()
    shell.remember(reviewer)
    form["scenario_comment"] = ""
    form["scenario_result"] = ("success", done)


def why(scenario: Scenario) -> None:
    st.markdown(f"**Why we included it:** {scenario.signs}")
    if size := scenario.estimate:
        st.markdown(
            f"**How we sized the effect:** {size.publisher} estimated it in "
            f"{size.published:%B %Y}: “{size.passage}”. Nothing like it has "
            "happened before, so no past figures can check that estimate. "
            "The shaded range runs from half the estimate to one and a half times "
            "it, which is our assumption."
        )
    else:
        names = ", ".join(f"{case.name} ({case.began:%B %Y})" for case in scenario.cases)
        figures = TARGETS[scenario.series].figures
        st.markdown(f"**How we sized the effect:** we measured {figures} after {names}.")
    st.markdown("**Limits**\n" + "\n".join(f"- {text}" for text in scenario.leaves_out))
    links = ", ".join(f"[{report.publisher}]({report.url})" for report in scenario.reports)
    st.caption(f"Sources: {links}. Drafted by AI on {scenario.drafted:%-d %B %Y}.")


def answer_form(store, forecast: Forecast, scenario: Scenario, households: pd.DataFrame) -> None:
    left, right = st.columns(2)
    shell.reviewer(left, "scenario_reviewer")
    right.text_input("Comment (optional)", key="scenario_comment")
    texts = {
        "plan": "Plan for it",
        "not expected": "I don't expect this",
        "possible, not planned": "Possible, but I won't plan for it",
    }
    for answer, text in texts.items():
        st.button(
            text,
            key=f"answer_{shell.slug(answer)}",
            type="primary" if answer == "plan" else "secondary",
            width="stretch",
            on_click=record,
            args=(store, forecast, scenario, households, answer),
        )
    st.caption(
        "**Plan for it** saves this what-if with the forecast, so you can compare and download it "
        "later. The other two buttons record your view. None of them changes the main forecast, "
        "and you can change your answer at any time."
    )


@dataclass(frozen=True)
class WhatIf:
    """The base forecast with one scenario on it, for a chart beside the choices."""

    values: pd.Series
    expected: pd.Series
    limits: pd.DataFrame
    at: pd.Timestamp
    title: str
    begins: date
    likely: str
    """How likely the event is, in a few words."""
    color: str

    @property
    def label(self) -> str:
        """Its name in the chart's legend. The chance is first, as a phone can cut off the end."""
        return f"{self.likely[0].upper()}{self.likely[1:]}: {self.title}"

    @property
    def known(self) -> bool:
        return "%" in self.likely


def effect(target, values: pd.Series, plain: pd.Series) -> str:
    """Say how far a what-if moves the forecast, where it is furthest from it or at the end."""
    at = (values - plain).abs().idxmax() if target.is_rate else values.index[-1]
    if abs(values[at] / plain[at] - 1) < 0.0005:
        return "No effect here"
    return f"{shell.moved(target, values[at], plain[at])} the main forecast in {target.period(at)}"


def choices(
    target, state: str, scenario: Scenario, forecast: Forecast, base, outcomes, usual: WhatIf
) -> WhatIf:
    """Ask when a scenario starts and how strong it is, and return what that gives."""
    begins = scenarios.first_month(scenario, forecast.data_to)
    left, right = st.columns(2)
    if scenario.continues_from:
        left.markdown(f"**Start**  \nUnder way since {scenario.continues_from:%B %Y}")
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
        format_func=(ESTIMATED if scenario.estimate else STRENGTHS).get,
        key=f"strength_{scenario.id}",
    )
    values = scenarios.apply(scenario, base, outcomes, forecast.data_to, begins, strength)
    given = (target, state, outcomes, forecast.data_to)
    what_if, expected = line(values, *given), line(base, *given)
    # A rate can rise and fall back, so it is read where it is furthest from the base case.
    at = (what_if - expected).abs().idxmax() if target.is_rate else what_if.index[-1]
    return WhatIf(
        what_if,
        expected,
        band(values, *given),
        at,
        scenario.title,
        begins,
        usual.likely,
        usual.color,
    )


def show(
    state: str,
    target,
    outcomes: pd.DataFrame,
    store,
    forecast: Forecast,
    covered: Collection[str] = (),
) -> tuple[WhatIf, list[WhatIf]] | None:
    """Draw the suggestions for one series, sized against its latest forecast.

    Return the chosen one, and all of them in order, to chart. Those in ``covered`` are already
    in the base case as an approved assumption.
    """
    st.subheader(f"{target.name}: what if something big happens?")
    if not any(scenario.series == target.series for scenario in scenarios.load_all()):
        st.markdown(f"No scenario has been suggested for {target.noun} yet.")
        return None
    try:
        answers = decided.scenarios(store)
        cases = read_cases(store, forecast.ref)
        base = read_values(store, cases[0].ref)
    except Exception:
        logging.exception("Could not load scenarios")
        st.error(
            "The scenarios could not be loaded. The weekly data load creates their table, so it "
            "may not exist yet."
        )
        return None
    if line(base, target, state, outcomes, forecast.data_to).empty:
        st.info(f"The latest forecast of the {target.noun} has no figures for this state.")
        return None
    st.caption(
        "Each what-if shows how one major event would change the forecast, and the chance that it "
        "happens. None of them is included in the main forecast."
    )

    labels: dict[str, str] = {}
    for case in cases[1:]:
        labels[case.title] = ", ".join(filter(None, [labels.get(case.title), case.label]))
    # What is already under way comes first, then what has the most past cases behind it.
    suggested = sorted(
        (scenario for scenario in scenarios.load_all() if scenario.series == target.series),
        key=lambda scenario: (scenario.continues_from is None, -len(scenario.cases)),
    )
    given = (target, state, outcomes, forecast.data_to)
    plain = line(base, *given)
    colors = what_if_colors.of(target)
    library, notes, drawn, known = {}, {}, {}, scenarios.load_likelihoods()
    for scenario in suggested:
        if scenario.id in covered:
            st.info(f"Already in the main forecast, as an assumption: {scenario.title}.")
            continue
        try:
            values = scenarios.apply(scenario, base, outcomes, forecast.data_to)
            usual = line(values, *given)
        except (KeyError, ValueError):
            logging.exception("Could not size %s", scenario.id)
            st.info(f"The figures are too short to size: {scenario.title}.")
            continue
        library[scenario.id] = scenario
        said = status(scenario, answers, forecast.number, labels)
        saved = f", saved as {labels[scenario.title]}" if scenario.title in labels else ""
        likely = (
            f"{known[scenario.id].short} by {known[scenario.id].by:%B %Y}"
            if scenario.id in known
            else "Chance not yet researched"
        )
        answered = f" · {said}{saved}" if said else ""
        notes[scenario.id] = f"{likely} · {effect(target, usual, plain)}{answered}"
        drawn[scenario.id] = WhatIf(
            usual,
            plain,
            band(values, *given),
            usual.index[-1],
            scenario.title,
            scenarios.first_month(scenario, forecast.data_to),
            known[scenario.id].short if scenario.id in known else "chance not yet researched",
            colors.get(scenario.id, target.color),
        )
    if not library:
        return None
    what_if_colors.style_choices(
        f"scenario_of_{target.series}", [drawn[name].color for name in library]
    )
    chosen = st.radio(
        "Scenario",
        list(library),
        format_func=lambda key: library[key].title,
        captions=list(notes.values()),
        label_visibility="collapsed",
        key=f"scenario_of_{target.series}",
    )
    scenario = library[chosen]
    st.markdown(scenario.summary)
    found = known.get(scenario.id)
    likelihood(found)
    shown = choices(
        target,
        state,
        scenario,
        forecast,
        base,
        outcomes,
        drawn[chosen],
    )
    drawn[chosen] = shown
    if scenario.estimate and state in scenario.estimate.untouched:
        st.info("This event would not affect this state, so its forecast stays the same.")
    elif state != ALL_STATES:
        st.caption(
            "We apply the national percentage change to this state. The real effect "
            "would differ by state."
        )
    with st.expander("Why we included it, and its limits"):
        why(scenario)
    with st.expander("Save this what-if with the forecast (optional)"):
        answer_form(store, forecast, scenario, outcomes)
    result = st.session_state.pop("scenario_result", None)
    if result:
        kind, text = result
        getattr(st, kind)(text)
    return shown, list(drawn.values())
