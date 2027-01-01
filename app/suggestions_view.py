"""The Data sources page of Research: sources an AI suggested, and a person's yes or no to each."""

import logging
from collections.abc import Callable
from datetime import UTC, datetime

import answers as decided
import shell
import streamlit as st

from forecaster import suggestions
from forecaster.suggestions import Decision, Suggestion
from forecaster.targets import TARGETS

WAITING = "Waiting for your answer"
PUBLISHED = {"week": "Weekly", "month": "Monthly"}


def status(suggestion: Suggestion, decision: Decision | None) -> str:
    if decision is None:
        return WAITING
    if decision.version != suggestion.version:
        return "Changed since the last answer, so it needs another"
    said = "Approved" if decision.approved else "Declined"
    note = f": {decision.comment}" if decision.comment else ""
    return f"{said} by {decision.reviewer}, {decision.decided:%-d %b %Y}{note}"


def is_waiting(suggestion: Suggestion, decision: Decision | None) -> bool:
    return decision is None or decision.version != suggestion.version


def record(store, suggestion: Suggestion, approved: bool, changed: Callable) -> None:
    """Save the answer given in a card. Runs before the page is drawn."""
    form = st.session_state
    reviewer = form.get(f"reviewer_{suggestion.id}", "").strip()
    result = f"source_result_{suggestion.id}"
    if not reviewer:
        form[result] = ("warning", "Type your name first.")
        return
    try:
        store.add(
            Decision(
                suggestion.id,
                suggestion.version,
                reviewer,
                datetime.now(UTC),
                approved,
                form.get(f"comment_{suggestion.id}", "").strip(),
            )
        )
    except Exception:
        logging.exception("Could not save the decision")
        form[result] = ("error", "This could not be saved. The app's log gives the reason.")
        return
    changed()
    decided.clear()
    shell.remember(reviewer)
    done = "Approved. It loads with the next weekly load." if approved else "Declined."
    form[result] = ("success", done)


def card(store, suggestion: Suggestion, decision: Decision | None, changed: Callable) -> None:
    series = suggestion.series
    with st.container(border=True, key=f"source_card_{series.id}"):
        st.subheader(series.name)
        said = status(suggestion, decision)
        shell.badge(said.split(" by ")[0].split(",")[0])
        if decision:
            st.caption(said)
        st.markdown(suggestion.why)
        st.markdown(
            f"- **Public:** an open file from {series.source}, with no key or sign-in. "
            f"[File]({suggestion.file.url}) (large)\n"
            f"- **Free to reuse:** {suggestion.license} [Terms]({series.terms_url}), checked "
            f"{suggestion.license_checked:%-d %B %Y}.\n"
            f"- **No personal data:** {suggestion.personal} Only the state, date and one figure "
            "are read.\n"
            f"- **Why it could help ({TARGETS[suggestion.forecast].name} forecast):** "
            f"{suggestion.helps}"
        )
        st.markdown("**Limits**\n" + "\n".join(f"- {text}" for text in suggestion.limits))
        st.caption(
            f"{PUBLISHED[series.frequency]} by state, in {series.unit}. Suggested by AI on "
            f"{suggestion.drafted:%-d %B %Y}."
        )
        left, right = st.columns(2)
        shell.reviewer(left, f"reviewer_{series.id}")
        right.text_input("Comment (optional)", key=f"comment_{series.id}")
        with st.container(horizontal=True):
            for text, approved, kind in (
                ("Approve", True, "primary"),
                ("Decline", False, "secondary"),
            ):
                st.button(
                    text,
                    key=f"{'yes' if approved else 'no'}_{series.id}",
                    type=kind,
                    on_click=record,
                    args=(store, suggestion, approved, changed),
                )
        result = st.session_state.pop(f"source_result_{series.id}", None)
        if result:
            kind, text = result
            getattr(st, kind)(text)


def show(store, changed: Callable) -> None:
    """``changed`` is called after a decision, so that other pages list the right series."""
    st.markdown(
        "More public data could make the forecasts better. These are sources an AI thinks are "
        "worth adding. Nothing is downloaded from one until a person approves it."
    )
    try:
        last = suggestions.latest(store.read())
    except Exception:
        logging.exception("Could not read the source approvals")
        st.error(
            "The suggestions could not be loaded. The weekly data load creates their table, so it "
            "may not exist yet."
        )
        return
    found = suggestions.load_all()
    # Those still waiting come first.
    found.sort(key=lambda s: not is_waiting(s, last.get(s.id)))
    for suggestion in found:
        card(store, suggestion, last.get(suggestion.id), changed)
    st.caption(
        "Declining an approved source stops further loads and takes it off the lists. Figures "
        "already stored stay in the database. The app has no sign-in, so names are not checked."
    )
