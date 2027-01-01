"""What the main forecasts assume: its open questions, and the decision about each assumption.

The Open questions page in Research shows the evidence, with the least certain answer first. A
forecast's **Known changes** step is where a person approves an assumption or declines it.
"""

import logging
from dataclasses import dataclass
from datetime import UTC, date, datetime

import answers as decided
import bend_notes
import pandas as pd
import shell
import streamlit as st
from forecasts_view import (
    band,
    line,
    read_cases,
    read_forecasts,
)
from versions_view import read_all_cases

from forecaster import assumptions, scenarios
from forecaster.assumptions import Answer, Approved, Assumption, Decision, Source
from forecaster.assumptions.assumption import (
    DAY,
    MONTHS,
    NUMBER,
    PERCENT,
    QUESTIONS,
    Finding,
)
from forecaster.assumptions.decisions import APPROVE, DECLINE, WITHDRAW, Added, approval
from forecaster.assumptions.effect import full_effect, level_before
from forecaster.bends import Note
from forecaster.forecasts import base
from forecaster.targets import PROPER_NAMES, TARGETS

PARAMETER = "assumption"
QUESTION = "question"
BASIS = {
    "measured": "Measured from our data",
    "researched": "Researched, with sources",
    "judgment": "Judgment",
}
DONE = {APPROVE: "Approved", DECLINE: "Declined", WITHDRAW: "Withdrawn"}


def today() -> date:
    return datetime.now(UTC).date()


def approved_now(store, series: str) -> list[Approved]:
    """Return the assumptions that belong in a series' main forecast today."""
    return assumptions.active(decided.listed(store), *decided.assumptions(store), series, today())


def said(answer: Answer) -> str:
    """Write an answer's figures in words."""
    kind = QUESTIONS[answer.question].kind
    if kind == DAY:
        return f"Review on {answer.day:%-d %B %Y}"
    if answer.mid is None:
        return ""
    low, high = answer.limits
    unit = {PERCENT: "%", MONTHS: " months"}.get(kind, "")
    text = f"{answer.mid:,g}{unit}" if kind != NUMBER else f"{answer.mid:,.0f}"
    if low == high:
        return text
    if kind == NUMBER:
        return f"{text} (from {low:,.0f} to {high:,.0f})"
    return f"{text} (from {low:g} to {high:g}{unit})"


def size_text(assumption: Assumption, answers: dict[str, Answer], outcomes, data_to: date) -> str:
    """Say the full effect as a share of the series where it applies."""
    size = full_effect(answers, level_before(assumption, outcomes, data_to).sum())
    name = TARGETS[assumption.series].name
    if name.split()[0] not in PROPER_NAMES:
        name = name[0].lower() + name[1:]
    where = "in the states it covers" if assumption.states else "in every state"
    return (
        f"We estimate that {name} would be **{size['mid']:.1%} {assumption.direction}** {where} "
        f"{answers['timing'].mid:g} months after {assumption.starts:%B %Y}. The effect could be as "
        f"small as {size['low']:.1%} or as large as {size['high']:.1%}."
    )


def answer_from_form(assumption: Assumption, name: str) -> Answer:
    """Build an answer from the form. Raises ValueError with a reason to show."""
    form = st.session_state

    def typed(field: str):
        return form.get(f"{field}_{name}_{assumption.id}")

    reviewer = (form.get(f"answerer_{assumption.id}") or "").strip()
    if not reviewer:
        raise ValueError("type your name first")
    url, passage = (typed("url") or "").strip(), (typed("passage") or "").strip()
    publisher = (typed("publisher") or "").strip()
    sources = ()
    if any((url, passage, publisher)):
        if not all((url, passage, publisher)):
            raise ValueError("a source needs its publisher, link and words")
        if not url.startswith(("https://", "http://")):
            raise ValueError("a link starts with https://")
        sources = (Source(publisher, url, typed("published"), passage),)
    known = max([source.published for source in sources], default=today())
    return Answer(
        question=name,
        text=(typed("text") or "").strip(),
        basis=typed("basis"),
        known_on=known,
        answered_by=reviewer,
        answered=datetime.now(UTC),
        low=typed("low"),
        mid=typed("mid"),
        high=typed("high"),
        day=typed("day"),
        sources=sources,
    )


def save_answer(store, assumption: Assumption, name: str) -> None:
    """Save the answer in the form. Runs before the page is drawn."""
    result = f"assumption_result_{assumption.id}"
    try:
        store.add_answer(Added(assumption.id, answer_from_form(assumption, name)))
    except ValueError as reason:
        st.session_state[result] = ("warning", f"Not saved: {reason}.")
        return
    except Exception:
        logging.exception("Could not save the answer")
        st.session_state[result] = ("error", "This could not be saved. The app's log says why.")
        return
    decided.clear()
    shell.remember(st.session_state[f"answerer_{assumption.id}"].strip())
    st.session_state[result] = (
        "success",
        "Saved. It changes a forecast only after someone approves the assumption.",
    )


def answer_form(store, assumption: Assumption, name: str) -> None:
    with st.expander("Add or correct an answer", icon=":material/edit:"):
        question = QUESTIONS[name]
        st.caption(question.helps)

        def key(field: str) -> str:
            return f"{field}_{name}_{assumption.id}"

        if question.kind in (NUMBER, PERCENT):
            unit = " (%)" if question.kind == PERCENT else ""
            for column, field, label in zip(
                st.columns(3), ("low", "mid", "high"), ("Low", "Middle", "High"), strict=True
            ):
                column.number_input(f"{label}{unit}", min_value=0.0, value=None, key=key(field))
        elif question.kind == MONTHS:
            st.number_input("Months", min_value=1.0, value=None, key=key("mid"))
        elif question.kind == DAY:
            st.date_input("Review on", value=None, key=key("day"))
        st.text_area("Explain it", key=key("text"))
        st.selectbox("What it rests on", list(BASIS)[::-1], format_func=BASIS.get, key=key("basis"))
        left, right = st.columns(2)
        left.text_input("Source (needed if researched)", key=key("publisher"))
        right.text_input("Link", key=key("url"))
        left.date_input("Published", max_value=today(), key=key("published"))
        right.text_input("The exact words that support it", key=key("passage"))
        shell.reviewer(st, f"answerer_{assumption.id}")
        st.button("Save answer", on_click=save_answer, args=(store, assumption, name))


def remake(forecast_store, store, assumption: Assumption, outcomes, reviewer: str) -> str:
    """Make the series' main forecast again, and say what happened."""
    target = TARGETS[assumption.series]
    approved = approved_now(store, assumption.series)
    try:
        saved = base.reapply(forecast_store, outcomes, reviewer, target, approved)
        if saved is None:
            return "The main forecast did not change."
        scenarios.carry_over(
            forecast_store,
            saved,
            scenarios.load_all(),
            outcomes,
            assumptions.overlapped(approved),
        )
        return f"The new main forecast is {saved.id}."
    finally:
        read_forecasts.clear()
        read_cases.clear()
        read_all_cases.clear()


def decide(forecast_store, store, assumption: Assumption, code: str, outcomes, choice: str) -> None:
    """Save the decision in the form and forecast again. Runs before the page is drawn."""
    form = st.session_state
    result = f"assumption_result_{assumption.id}"
    reviewer = form[f"decider_{assumption.id}"].strip()
    if not reviewer:
        form[result] = ("warning", "Type your name first.")
        return
    comment = form[f"why_{assumption.id}"].strip()
    try:
        store.decide(
            Decision(
                assumption.id,
                assumption.version,
                code,
                choice,
                reviewer,
                datetime.now(UTC),
                comment,
            )
        )
    except Exception:
        logging.exception("Could not save the decision")
        form[result] = ("error", "This could not be saved. The app's log says why.")
        return
    decided.clear()
    shell.remember(reviewer)
    if choice == DECLINE:
        form[result] = ("success", "Declined. It stays on this list with your comment.")
        return
    try:
        with st.spinner("Forecasting again. This can take a minute."):
            done = remake(forecast_store, store, assumption, outcomes, reviewer)
    except Exception:
        logging.exception("Could not make the forecast again")
        form[result] = (
            "warning",
            f"{DONE[choice]}, but the forecast could not be made again. The next weekly load "
            "will do it.",
        )
        return
    form[result] = ("success", f"{DONE[choice]}. {done}")


def result_of(assumption: Assumption) -> None:
    """Show what the last save did, once."""
    result = st.session_state.pop(f"assumption_result_{assumption.id}", None)
    if result:
        kind, text = result
        getattr(st, kind)(text)


def decision_form(forecast_store, store, assumption, answers, outcomes, standing) -> None:
    code = assumptions.answers_code(answers)
    left, right = st.columns(2)
    shell.reviewer(left, f"decider_{assumption.id}")
    right.text_input("Comment (optional)", key=f"why_{assumption.id}")
    given = (forecast_store, store, assumption, code, outcomes)
    unchanged = standing is not None and standing.decision.answers == code
    with st.container(horizontal=True):
        st.button(
            "Approve",
            type="primary",
            disabled=unchanged,
            key=f"approve_{assumption.id}",
            on_click=decide,
            args=(*given, APPROVE),
        )
        st.button(
            "Withdraw" if standing else "Decline",
            key=f"decline_{assumption.id}",
            on_click=decide,
            args=(*given, WITHDRAW if standing else DECLINE),
        )
    result_of(assumption)
    st.caption(
        "**Approve** adds this change to the main forecast for everyone, and you can withdraw it "
        "later. It does not mean that you checked the figures."
    )


@dataclass(frozen=True)
class Preview:
    """The latest main forecast with only one assumption, and with none."""

    changed: pd.Series
    before: pd.Series
    limits: pd.DataFrame
    notes: tuple[Note, ...] = ()
    """What was added to ``before``, to mark on the chart."""


def preview(state: str, assumption, answers, outcomes, forecast_store, forecast) -> Preview | None:
    """Return both forecasts for a state, or nothing where the assumption has no effect."""
    if assumption.states and state != "US" and state not in assumption.states:
        return None
    target = TARGETS[assumption.series]
    _, plain, _ = base.saved_values(forecast_store, forecast)
    values = assumptions.apply([(assumption, answers)], plain, outcomes, forecast.data_to)
    given = (target, state, outcomes, forecast.data_to)
    before = line(plain, *given)
    if before.empty:
        return None
    changed = line(values, *given)
    return Preview(
        changed,
        before,
        band(values, *given),
        bend_notes.added(changed, before, assumption.starts, assumption.title),
    )


def weigh(
    state: str, target, outcomes, forecast_store, store, forecast, research_page
) -> Preview | None:
    """Draw the decision on a series' assumptions. Return what the chosen one would change."""
    try:
        added, decisions = decided.assumptions(store)
        every = decided.listed(store)
    except Exception:
        logging.exception("Could not read the assumptions")
        st.error(
            "The assumptions could not be loaded. The weekly data load creates their tables, so "
            "they may not exist yet."
        )
        return None
    found = {one.id: one for one in every if one.series == target.series}
    if not found:
        st.subheader(f"No known change to {target.name} yet")
        st.markdown(
            f"Nobody has proposed an event that would change the {target.name} forecast, so it "
            "rests on past figures alone."
        )
        return None
    chosen = next(iter(found))
    if len(found) > 1:
        chosen = (
            st.pills(
                "Assumption",
                list(found),
                default=chosen,
                format_func=lambda key: found[key].title,
                key=f"weigh_{target.series}",
            )
            or chosen
        )
    assumption = found[chosen]
    answers = assumptions.current(assumption, added)
    standing = approval(assumption, added, decisions)
    last = assumptions.latest(decisions).get(assumption.id)
    st.subheader(assumption.title)
    shell.badge(assumptions.status(assumption, added, decisions, today()))
    if last:
        note = f"{last.reviewer}, {last.decided:%-d %b %Y}"
        st.caption(note + (f": {last.comment}" if last.comment else ""))
    st.markdown(assumption.summary)
    shown = None
    if not assumptions.sized(answers):
        st.warning("Nobody has estimated the size of this change yet, so it cannot be added.")
    else:
        try:
            data_to = pd.to_datetime(outcomes["month"]).max().date()
            st.markdown(size_text(assumption, answers, outcomes, data_to))
            shown = preview(state, assumption, answers, outcomes, forecast_store, forecast)
            if shown is None:
                st.info("This does not change the forecast for the chosen state.")
        except ValueError as reason:
            st.warning(f"This cannot be sized: {reason}.")
    st.markdown(f"**Why it may happen:** {assumption.reason}")
    st.markdown(f"**Why it may not:** {assumption.against}")
    with st.expander("Limits of this estimate"):
        st.markdown("\n".join(f"- {text}" for text in assumption.leaves_out))
    if research_page:
        st.page_link(
            research_page,
            label="See the evidence behind it",
            icon=":material/search:",
            query_params={PARAMETER: assumption.id},
        )
    decision_form(forecast_store, store, assumption, answers, outcomes, standing)
    return shown


@dataclass(frozen=True)
class Open:
    """One question about an assumption, with how far to trust its answer."""

    assumption: Assumption
    question: str
    answer: Answer | None
    finding: Finding | None
    label: tuple[str, str]
    rank: int


SURE = {
    "low": ("Low certainty", 0),
    "medium": ("Medium certainty", 2),
    "high": ("High certainty", 5),
}


def certainty(answer: Answer | None, finding: Finding | None) -> tuple[tuple[str, str], int]:
    """Return a badge for an answer, and its place in a list that starts with the least certain."""
    if answer is None:
        return ("No answer yet", "low"), -1
    if finding:
        text, rank = SURE[finding.sure]
        return (text, finding.sure), rank
    if answer.basis == "judgment":
        return ("Judgment", "off"), 1
    return (("Measured", "good"), 4) if answer.basis == "measured" else (("Researched", "off"), 3)


def open_questions(found: list[Assumption], added: list[Added]) -> list[Open]:
    """Return every question of these assumptions, least certain first."""
    listed = []
    for assumption in found:
        answers = assumptions.current(assumption, added)
        findings = {finding.answer: finding for finding in assumption.findings}
        looked = {one.question for one in assumption.not_found}
        for name in QUESTIONS:
            answer = answers.get(name)
            # A question without an answer matters only while the size is missing.
            if answer is None and assumptions.sized(answers) and name not in looked:
                continue
            finding = findings.get(answer) if answer else None
            label, rank = certainty(answer, finding)
            listed.append(Open(assumption, name, answer, finding, label, rank))
    return sorted(listed, key=lambda one: one.rank)


def evidence(one: Open, store, forecast_page, status: str) -> None:
    """Draw one question: its answer, what that rests on, and how to look again."""
    assumption, answer, question = one.assumption, one.answer, QUESTIONS[one.question]
    with st.container(border=True, key="question_card"):
        st.caption(f"{assumption.title} · {TARGETS[assumption.series].name}")
        st.subheader(question.text)
        if answer is None:
            st.markdown("No answer yet.")
            st.caption(question.helps)
            for missing in assumption.not_found:
                if missing.question == one.question:
                    st.markdown(f"**Research did not find one.** {missing.looked}")
        else:
            figure = said(answer)
            if figure:
                st.markdown(f"## {figure}")
            shell.badge(*one.label, help=question.helps)
            st.markdown(answer.text)
            if one.finding:
                st.markdown(f"**Where sources differ:** {one.finding.disagree}")
                st.markdown(f"**What would change it:** {one.finding.would_change}")
            for source in answer.sources:
                st.markdown(f"[{source.publisher}]({source.url}): “{source.passage}”")
            st.caption(
                f"{BASIS[answer.basis]}. Answered by {answer.answered_by}, "
                f"{answer.answered:%-d %b %Y}. Public by {answer.known_on:%-d %b %Y}."
            )
        with st.container(key="ask_claude", border=True):
            st.markdown("**Want Claude to look again?**")
            st.caption("This runs in the Claude project, not in this app. Ask there:")
            st.code(f"Research the assumption “{assumption.title}”", language=None, wrap_lines=True)
            st.caption(
                "Claude proposes answers in a pull request. Once it is merged, they show here. "
                "It uses the project owner's Claude plan, so there is no charge for each question."
            )
        answer_form(store, assumption, one.question)
        result_of(assumption)
        with st.expander("About this assumption", icon=":material/info:"):
            shell.badge(status)
            st.markdown(assumption.summary)
            st.markdown(f"**Why it may happen:** {assumption.reason}")
            st.markdown(f"**Why it may not:** {assumption.against}")
            st.markdown(
                "**What it leaves out**\n"
                + "\n".join(f"- {text}" for text in assumption.leaves_out)
            )
        st.page_link(
            forecast_page,
            label="Decide in the forecast",
            icon=":material/arrow_forward:",
            query_params={"series": assumption.series, "step": "weigh"},
        )


def show(store, page, forecast_page) -> None:
    """List the open questions beside the chosen one. ``page`` is this page, for its own links."""
    st.markdown(
        "A forecast sometimes has to assume something, such as how many people a new rule will "
        "affect. These are the open questions, least certain first. Nothing here changes a "
        "forecast until a person approves it."
    )
    try:
        added, decisions = decided.assumptions(store)
        found = {assumption.id: assumption for assumption in decided.listed(store)}
    except Exception:
        logging.exception("Could not read the assumptions")
        st.error(
            "The assumptions could not be loaded. The weekly data load creates their tables, so "
            "they may not exist yet."
        )
        return
    named = st.query_params.get(PARAMETER)
    listed = open_questions([found[named]] if named in found else list(found.values()), added)
    asked = st.query_params.get(QUESTION)
    chosen = next((one for one in listed if key_of(one) == asked), listed[0])
    left, right = st.columns([2, 3], gap="medium")
    with left:
        if named in found:
            st.page_link(page, label="Show every question", icon=":material/arrow_back:")
        for one in listed:
            figure = said(one.answer) if one.answer else ""
            params = {QUESTION: key_of(one)} | ({PARAMETER: named} if named in found else {})
            shell.row(
                f"question_{key_of(one)}",
                page,
                QUESTIONS[one.question].text,
                f"{one.assumption.title}{f' · {figure}' if figure else ''}",
                label=one.label,
                params=params,
                on=one is chosen,
            )
    with right:
        evidence(
            chosen,
            store,
            forecast_page,
            assumptions.status(chosen.assumption, added, decisions, today()),
        )


def key_of(one: Open) -> str:
    return f"{one.assumption.id}.{one.question}"
