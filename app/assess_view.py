"""The part of Your own numbers that asks Claude to look over the figures.

Nothing is sent until the button is pressed. Never cache, log or save what is sent or returned.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date

import pandas as pd
import streamlit as st

from forecaster import assess, own_data
from forecaster.own_data import Plan, Problem
from forecaster.series.catalogue import CATALOGUE
from forecaster.states import STATES

ANSWER, USES = "own_answer", "own_uses"
MOST_PER_VISIT, MOST_PER_DAY = 3, 10


@dataclass
class Claude:
    """How to reach Claude. One is shared by every visitor, to count uses. It holds no content."""

    send: Callable
    uses: dict[date, int] = field(default_factory=dict)
    """Requests by day. A restart clears it, so prepaid credits are the real limit."""

    def left(self, today: date) -> int:
        here = MOST_PER_VISIT - st.session_state.get(USES, 0)
        return max(0, min(here, MOST_PER_DAY - self.uses.get(today, 0)))

    def count(self, today: date) -> None:
        st.session_state[USES] = st.session_state.get(USES, 0) + 1
        self.uses[today] = self.uses.get(today, 0) + 1


def ask(plan: Plan, claude: Claude, today: date, turn: int, hidden: frozenset[str]) -> None:
    """Offer to send the figures, and say what goes where before it does."""
    last = plan.versions[-1]
    codes = sorted(STATES, key=STATES.get)
    with st.form(f"own_ask_{turn}"):
        state = st.selectbox(
            "Your state",
            codes,
            index=codes.index(last.state) if last.state else None,
            format_func=STATES.get,
            placeholder="Choose",
            key=f"own_ask_state_{turn}",
        )
        file = st.file_uploader(
            "A flyer or calendar with your plans (optional)",
            type=list(assess.KINDS),
            help="PDF up to 10 pages, a picture or a text file. Leave out anything with names or "
            "contact details of people you serve.",
            key=f"own_flyer_{turn}",
        )
        st.caption(
            "**What pressing the button sends:** your figures and their name, your plans, your "
            "state and the document go to Anthropic, the company that makes Claude. Anthropic "
            "keeps them for 30 days, or up to two years if its safety checks flag them, and does "
            "not train on them without permission "
            "([its rules](https://platform.claude.com/docs/en/manage-claude/api-and-data-retention"
            ")). Nothing is sent if you do not press it, and the forecast works without it."
        )
        pressed = st.form_submit_button("Assess with Claude", type="primary")
    if not pressed:
        return
    if not state:
        st.warning("Choose your state first, so that Claude can suggest public data for it.")
        return
    if not claude.left(today):
        st.warning("Claude has reached its limit for now. Try again tomorrow.")
        return
    try:
        document = assess.read_document(file.name, file.getvalue()) if file else None
        claude.count(today)
        with st.spinner("Claude is reading your figures. This can take a minute or two."):
            answer = assess.ask(claude.send, plan, state, today, document, hidden)
    except Problem as reason:
        st.warning(str(reason))
        return
    except Exception as error:
        # Only the kind of error, because its text can quote what was sent.
        logging.error("Claude could not be asked: %s", type(error).__name__)
        st.warning("Claude could not be reached. Your forecast is unchanged.")
        return
    st.session_state[ANSWER] = (state, answer)


def show_answer(
    plan: Plan, turn: int, use_series: Callable[[str, list[str]], None], use_plans: Callable
) -> None:
    """Show what Claude said. Series and plans are used only when the person says so."""
    state, answer = st.session_state[ANSWER]
    with st.container(border=True, key="card_own_answer"):
        st.markdown("**What Claude noticed**")
        st.markdown(answer.summary)
        for day, what in answer.odd:
            st.markdown(f"- **{day:%-d %b %Y}:** {what}")
        if not answer.odd:
            st.markdown("It found no figures that look like mistakes.")
        if answer.questions:
            st.markdown("**Worth thinking about**")
            for question in answer.questions:
                st.markdown(f"- {question}")
        st.caption("Written by Claude, which can be wrong. It did not change your forecast.")

    listed = plan.versions[-1].events
    found = [(event, words) for event, words in answer.plans if event not in listed]
    if found:
        st.markdown("**Plans found in your document.** Untick any that are wrong, then add them.")
        with st.form(f"own_found_{turn}"):
            ticks = [
                st.checkbox(
                    f"**{event.kind}**, {event.start:%-d %b %Y} to {event.end:%-d %b %Y}. "
                    f"From: “{words}”",
                    value=True,
                    key=f"own_found_{turn}_{place}",
                )
                for place, (event, words) in enumerate(found)
            ]
            added = st.form_submit_button("Add these plans")
        if added and any(ticks):
            events = tuple(event for (event, _), tick in zip(found, ticks, strict=True) if tick)
            use_plans(pd.concat([own_data.events_table(part) for part in (listed, events) if part]))

    if answer.suggested:
        st.markdown(f"**Public data Claude would test for {STATES[state]}**")
        for name, why in answer.suggested:
            st.markdown(f"- **{CATALOGUE[name].title}:** {why}")
        st.caption(
            "Claude chose these by reasoning, before any test. The test on your past figures "
            "decides whether one is used."
        )
        if st.button("Test these"):
            use_series(state, [name for name, _ in answer.suggested])
    else:
        st.markdown("Claude found no public series with a good reason to drive these figures.")
