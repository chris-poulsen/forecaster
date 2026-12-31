"""The Assumptions page: what the base forecasts assume, what it rests on and who approved it."""

import logging
from collections.abc import Callable
from datetime import UTC, date, datetime

import pandas as pd
import series_look
import streamlit as st
from forecasts_view import (
    WITHOUT,
    band,
    chart,
    history_of,
    line,
    read_cases,
    read_forecasts,
)
from versions_view import read_all_cases

from forecaster import assumptions, scenarios
from forecaster.assumptions import Answer, Approved, Assumption, Decision, Source
from forecaster.assumptions.assumption import DAY, MONTHS, NUMBER, PERCENT, QUESTIONS
from forecaster.assumptions.decisions import APPROVE, DECLINE, WITHDRAW, Added, approval
from forecaster.assumptions.effect import full_effect, level_before
from forecaster.forecasts import base
from forecaster.targets import TARGETS

PARAMETER = "assumption"
BASIS = {
    "measured": "Measured from our data",
    "researched": "Researched, with sources",
    "judgment": "Judgment",
}
DONE = {APPROVE: "Approved", DECLINE: "Declined", WITHDRAW: "Withdrawn"}


def today() -> date:
    return datetime.now(UTC).date()


def approved_now(store, series: str) -> list[Approved]:
    """Return the assumptions that belong in a series' base forecast today."""
    return assumptions.active(
        assumptions.load_all(), store.answers(), store.decisions(), series, today()
    )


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
    where = "in the states it covers" if assumption.states else "in every state"
    return (
        f"At its full effect it makes the series about "
        f"**{size['mid']:.1%} {assumption.direction}** {where} "
        f"(from {size['low']:.1%} to {size['high']:.1%}). It builds evenly over "
        f"{answers['timing'].mid:g} months from {assumption.starts:%B %Y}."
    )


def show_answers(assumption: Assumption, answers: dict[str, Answer]) -> None:
    findings = {finding.answer: finding for finding in assumption.findings}
    missing = {one.question: one.looked for one in assumption.not_found}
    for name, question in QUESTIONS.items():
        answer = answers.get(name)
        st.markdown(f"**{question.text}**")
        if answer is None:
            st.caption(f"No answer yet. {question.helps}")
            if name in missing:
                st.caption(f"Research did not find one. {missing[name]}")
            continue
        figure = said(answer)
        st.markdown(f"{f'**{figure}.** ' if figure else ''}{answer.text}")
        st.caption(
            f"{BASIS[answer.basis]}. Answered by {answer.answered_by}, "
            f"{answer.answered:%-d %b %Y}. Public by {answer.known_on:%-d %b %Y}."
        )
        if finding := findings.get(answer):
            st.caption(
                f"**How sure:** {finding.sure}. **Where sources differ:** {finding.disagree} "
                f"**What would change it:** {finding.would_change}"
            )
        for source in answer.sources:
            st.caption(f"[{source.publisher}]({source.url}): “{source.passage}”")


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
    st.session_state[result] = (
        "success",
        "Saved. It changes a forecast only after someone approves the assumption.",
    )


def answer_form(store, assumption: Assumption) -> None:
    with st.expander("Add or correct an answer"):
        name = st.selectbox(
            "Question",
            list(QUESTIONS),
            format_func=lambda key: QUESTIONS[key].text,
            key=f"question_{assumption.id}",
        )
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
        st.text_input("Your name", key=f"answerer_{assumption.id}")
        st.button("Save answer", on_click=save_answer, args=(store, assumption, name))


def remake(forecast_store, store, assumption: Assumption, outcomes, reviewer: str) -> str:
    """Make the series' base forecast again, and say what happened."""
    target = TARGETS[assumption.series]
    approved = approved_now(store, assumption.series)
    try:
        saved = base.reapply(forecast_store, outcomes, reviewer, target, approved)
        if saved is None:
            return "The base forecast did not change."
        scenarios.carry_over(
            forecast_store,
            saved,
            scenarios.load_all(),
            outcomes,
            assumptions.overlapped(approved),
        )
        return f"The new base forecast is {saved.id}."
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


def decision_form(forecast_store, store, assumption, answers, outcomes, standing) -> None:
    code = assumptions.answers_code(answers)
    st.markdown("**Your decision**")
    left, right = st.columns(2)
    left.text_input("Your name", key=f"decider_{assumption.id}")
    right.text_input("Comment (optional)", key=f"why_{assumption.id}")
    given = (forecast_store, store, assumption, code, outcomes)
    first, second, third = st.columns(3)
    unchanged = standing is not None and standing.decision.answers == code
    first.button(
        "Approve",
        type="primary",
        width="stretch",
        disabled=unchanged,
        key=f"approve_{assumption.id}",
        on_click=decide,
        args=(*given, APPROVE),
    )
    with second.popover("Research with Claude", width="stretch"):
        st.markdown("Research runs in the Claude project, not in this app. Ask there:")
        st.code(f"Research the assumption “{assumption.title}”", language=None, wrap_lines=True)
        st.caption(
            "Claude looks for sources and proposes answers in a pull request. Once it is merged, "
            "they show here for you to approve. It uses the project owner's Claude plan, so there "
            "is no charge for each question."
        )
    third.button(
        "Withdraw" if standing else "Decline",
        width="stretch",
        key=f"decline_{assumption.id}",
        on_click=decide,
        args=(*given, WITHDRAW if standing else DECLINE),
    )
    result = st.session_state.pop(f"assumption_result_{assumption.id}", None)
    if result:
        kind, text = result
        getattr(st, kind)(text)
    st.caption(
        "Approving means that you want this in the base forecast, not that you checked the "
        "figures. Each answer says what it rests on. Names "
        "are not checked."
    )


def compare(state: str, assumption: Assumption, answers, outcomes, forecast_store) -> None:
    """Draw the latest base forecast with only this assumption, and with none."""
    target = TARGETS[assumption.series]
    saved = [f for f in read_forecasts(forecast_store) if f.series == assumption.series]
    if not saved:
        st.info("This series has no saved forecast yet, so there is nothing to compare with.")
        return
    forecast = saved[-1]
    _, plain, _ = base.saved_values(forecast_store, forecast)
    if assumption.states and state != "US" and state not in assumption.states:
        st.info("This does not apply to the chosen state.")
        return
    values = assumptions.apply([(assumption, answers)], plain, outcomes, forecast.data_to)
    given = (target, state, outcomes, forecast.data_to)
    changed, before = line(values, *given), line(plain, *given)
    if before.empty:
        st.info("The latest forecast has no figures for this state.")
        return
    limits = band(values, *given)
    st.plotly_chart(
        chart(
            target,
            history_of(target, state, outcomes),
            changed,
            {WITHOUT: before},
            {"Base": limits},
        ),
        config={"displayModeBar": False},
        key=f"assumption_chart_{assumption.id}",
    )
    at = changed.index[-1]
    st.markdown(
        f"By {target.period(at)}: about **{target.approximately(changed[at])}** with it, against "
        f"{target.approximately(before[at])} without "
        f"(**{changed[at] / before[at] - 1:+.1%}**)."
    )
    st.caption(
        "The solid line is the base forecast with only this assumption added, and the dashed line "
        "has none. The shaded area allows for the forecast being wrong and for the size being "
        "wrong."
    )


def card(state: str, assumption, added, decisions, histories, forecast_store, store, page) -> None:
    target = TARGETS[assumption.series]
    answers = assumptions.current(assumption, added)
    standing = approval(assumption, added, decisions)
    last = assumptions.latest(decisions).get(assumption.id)
    outcomes = histories(assumption.series)
    with series_look.card(target, "assumption"):
        st.subheader(assumption.title)
        note = assumptions.status(assumption, added, decisions, today())
        if last:
            note += f" · {last.reviewer}, {last.decided:%-d %b %Y}"
            note += f": {last.comment}" if last.comment else ""
        st.caption(f"{target.name} · {note}")
        st.markdown(assumption.summary)
        if outcomes is None or outcomes.empty:
            st.info("The figures for this series could not be read, so it cannot be sized.")
        elif not assumptions.sized(answers):
            st.warning("This has no size yet, so it cannot change a forecast.")
        else:
            data_to = pd.to_datetime(outcomes["month"]).max().date()
            try:
                st.markdown(size_text(assumption, answers, outcomes, data_to))
                compare(state, assumption, answers, outcomes, forecast_store)
            except ValueError as reason:
                st.warning(f"This cannot be sized: {reason}.")
        st.markdown(f"**Why it could be right.** {assumption.reason}")
        st.markdown(f"**Why it could be wrong.** {assumption.against}")
        st.markdown(
            "**What it leaves out**\n" + "\n".join(f"- {text}" for text in assumption.leaves_out)
        )
        with st.expander("The questions behind it, and what each answer rests on", expanded=True):
            show_answers(assumption, answers)
        answer_form(store, assumption)
        st.divider()
        decision_form(forecast_store, store, assumption, answers, outcomes, standing)
        st.page_link(
            page,
            label=f"Open the {target.name} forecast",
            icon=":material/arrow_forward:",
            query_params={"series": target.series},
        )


def show(
    state: str,
    histories: Callable[[str], pd.DataFrame | None],
    forecast_store,
    store,
    forecast_page,
) -> None:
    """``histories`` returns the figures of a series, and ``forecast_page`` shows its forecast."""
    st.title("Assumptions")
    st.caption(
        "Events that could move a base forecast, and who approved them. Nothing here changes a "
        "forecast until a person approves it."
    )
    try:
        added, decisions = store.answers(), store.decisions()
    except Exception:
        logging.exception("Could not read the assumptions")
        st.error(
            "The assumptions could not be loaded. The weekly data load creates their tables, so "
            "they may not exist yet."
        )
        return
    found = {assumption.id: assumption for assumption in assumptions.load_all()}
    last = assumptions.latest(decisions)
    with st.container(border=True, key="assumptions_card"):
        st.dataframe(
            pd.DataFrame(
                {
                    "Assumption": one.title,
                    "Status": assumptions.status(one, added, decisions, today()),
                    "Changes": f"{TARGETS[one.series].name}, {one.direction}",
                    "Starts": one.starts,
                    "Decided by": last[one.id].reviewer if one.id in last else "",
                }
                for one in found.values()
            ),
            hide_index=True,
            column_config={"Starts": st.column_config.DateColumn(format="MMM YYYY")},
        )
    named = st.query_params.get(PARAMETER)
    chosen = st.selectbox(
        "Assumption to look at",
        list(found),
        index=list(found).index(named) if named in found else 0,
        format_func=lambda key: found[key].title,
        key="assumption_shown",
    )
    card(state, found[chosen], added, decisions, histories, forecast_store, store, forecast_page)
