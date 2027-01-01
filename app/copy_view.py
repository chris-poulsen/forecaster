"""**Your copy** of a forecast: change it for yourself, without touching the shared one.

It is held in memory while the page is open and saved only to the person's own file.
"""

import logging
import re
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

import answers as decided
import bend_notes
import pandas as pd
import shell
import streamlit as st
from assumptions_view import Preview, approved_now
from forecasts_view import band, line

from forecaster import own_copy
from forecaster.assumptions.decisions import propose
from forecaster.assumptions.effect import full_effect, level_before
from forecaster.assumptions.proposal import Proposal, Refused, can_propose
from forecaster.forecasts import base
from forecaster.own_copy import HIGHER, LOWER, MOST_CHANGES, Choice, Copy, OwnChange, Problem
from forecaster.targets import Target

TURN = "copy_turn"


def held(target: Target) -> str:
    return f"copy_of_{target.series}"


def plain_text(text: str) -> str:
    """Keep a name from a file from being read as a link, an image or formatting."""
    return re.sub(r"([\\`*_{}\[\]()#+\-.!|<>$:~])", r"\\\1", text)


def put(target: Target, copy: Copy | None, notes: list[str] = ()) -> None:
    """Replace the copy, and give every field a new key so that it shows the new values."""
    st.session_state[TURN] = st.session_state.get(TURN, 0) + 1
    st.session_state["copy_notes"] = list(notes)
    if copy is None:
        st.session_state.pop(held(target), None)
    else:
        st.session_state[held(target)] = copy


def add(target: Target, copy: Copy, turn: int) -> None:
    """Add the change in the form. Runs before the page is drawn."""
    form = st.session_state
    try:
        change = OwnChange(
            form[f"own_title_{turn}"].strip(),
            form[f"own_direction_{turn}"],
            form[f"own_percent_{turn}"],
            form[f"own_starts_{turn}"],
            form[f"own_months_{turn}"],
        )
        put(target, replace(copy, own=(*copy.own, change)))
    except Problem as reason:
        form["copy_notes"] = [str(reason)]


def remove(target: Target, copy: Copy, place: int) -> None:
    put(target, replace(copy, own=copy.own[:place] + copy.own[place + 1 :]))


def shared_choices(copy: Copy, known: dict, turn: int) -> tuple[Choice, ...]:
    """Draw each shared assumption with its switch and size. Return what was chosen."""
    chosen = []
    for choice in copy.choices:
        assumption, _, _ = known[choice.assumption]
        key = f"{choice.assumption}_{turn}"
        included = st.toggle(assumption.title, value=choice.included, key=f"copy_on_{key}")
        percent, months = choice.percent, choice.months
        if included:
            left, right = st.columns(2)
            percent = left.number_input(
                f"Full effect (% {assumption.direction})",
                0.0,
                100.0,
                float(round(choice.percent, 1)),
                0.5,
                key=f"copy_percent_{key}",
            )
            months = right.number_input(
                "Months to reach full effect",
                1.0,
                120.0,
                float(choice.months),
                1.0,
                format="%g",
                key=f"copy_months_{key}",
            )
            if percent == round(choice.percent, 1):
                percent = choice.percent  # Showing it with one decimal must not change it.
        chosen.append(replace(choice, included=included, percent=percent, months=months))
    return tuple(chosen)


def own_changes(target: Target, copy: Copy, periods: pd.Series, turn: int) -> None:
    first, last = periods.min().date(), periods.max().date()
    for place, change in enumerate(copy.own):
        left, right = st.columns([5, 1], vertical_alignment="center")
        left.markdown(
            f"**{plain_text(change.title)}**  \n{change.percent:g}% {change.direction} over "
            f"{change.months:g} months from {change.starts:%B %Y}"
        )
        right.button(
            "",
            icon=":material/delete:",
            help="Remove this change",
            key=f"own_remove_{place}_{turn}",
            on_click=remove,
            args=(target, copy, place),
        )
    if len(copy.own) >= MOST_CHANGES:
        st.caption(f"A copy can hold up to {MOST_CHANGES} changes of your own.")
        return
    with st.expander("Add a change of your own", icon=":material/add:"):
        st.text_input(
            "What happens?",
            placeholder="A large employer closes",
            max_chars=own_copy.LONGEST_TITLE,
            key=f"own_title_{turn}",
        )
        left, right = st.columns(2)
        left.selectbox(
            "Direction", [HIGHER, LOWER], format_func=str.capitalize, key=f"own_direction_{turn}"
        )
        right.number_input(
            "Full effect (%)",
            0.0,
            100.0,
            5.0,
            0.5,
            key=f"own_percent_{turn}",
            help="A share of the forecast itself. For example, 5% higher turns 4.0 into 4.2.",
        )
        left.date_input(
            "Starts",
            min(max(first, date.today().replace(day=1)), last),
            min_value=first,
            max_value=last,
            key=f"own_starts_{turn}",
        )
        right.number_input(
            "Months to reach full effect",
            1.0,
            120.0,
            6.0,
            1.0,
            format="%g",
            key=f"own_months_{turn}",
        )
        st.button("Add it", key=f"own_add_{turn}", on_click=add, args=(target, copy, turn))


def send(store, target: Target, change: OwnChange, slot: str) -> None:
    """Share one change as a proposal. Runs before the page is drawn."""
    form = st.session_state
    try:
        sent = propose(
            store,
            Proposal(
                series=target.series,
                title=change.title,
                direction=change.direction,
                low=form[f"propose_low_{slot}"],
                mid=change.percent,
                high=form[f"propose_high_{slot}"],
                starts=change.starts,
                months=change.months,
                reason=form[f"propose_reason_{slot}"],
                against=form[f"propose_against_{slot}"],
                review=form[f"propose_review_{slot}"],
                proposer=form[f"propose_name_{slot}"],
                proposed=datetime.now(UTC),
            ),
        )
    except Refused as reason:
        form["copy_notes"] = [f"Not sent: {reason}"]
        return
    except Exception:
        logging.exception("Could not save a proposal")
        form["copy_notes"] = [
            "This could not be sent. The weekly data load creates the table for it, so it may "
            "not exist yet."
        ]
        return
    decided.clear()
    shell.remember(form[f"propose_name_{slot}"].strip())
    form["copy_notes"] = [
        f"Sent: {plain_text(sent.title)}. It now waits under Known changes, where anyone can "
        "approve or decline it. It is on your copy as a shared assumption too, switched off, so "
        "that it does not count twice."
    ]


def propose_form(target: Target, copy: Copy, store, turn: int) -> None:
    if not copy.own or not can_propose(target.series):
        return
    with st.expander("Propose a change for everyone", icon=":material/group_add:"):
        place = 0
        if len(copy.own) > 1:
            place = st.selectbox(
                "Which change?",
                range(len(copy.own)),
                format_func=lambda one: copy.own[one].title,
                key=f"propose_which_{turn}",
            )
        change, slot = copy.own[place], f"{turn}_{place}"
        st.markdown(
            f"**What will be shared:** “{plain_text(change.title)}”, {change.percent:g}% "
            f"{change.direction} over {change.months:g} months from {change.starts:%B %Y}, and "
            "what you write here. Anyone who opens this app can read it. The rest of your copy "
            "is not sent."
        )
        left, right = st.columns(2)
        left.number_input(
            "It could be as low as, %",
            0.0,
            100.0,
            change.percent / 2,
            0.5,
            key=f"propose_low_{slot}",
        )
        right.number_input(
            "Or as high as, %",
            0.0,
            100.0,
            min(change.percent * 1.5, 100.0),
            0.5,
            key=f"propose_high_{slot}",
        )
        st.text_area("Why would it happen?", max_chars=500, key=f"propose_reason_{slot}")
        st.text_area("Why could it be wrong?", max_chars=500, key=f"propose_against_{slot}")
        left, right = st.columns(2)
        shell.reviewer(left, f"propose_name_{slot}")
        right.date_input(
            "Look again on", date.today() + timedelta(days=180), key=f"propose_review_{slot}"
        )
        st.caption("Your name is shown beside it. Initials are fine. Do not name other people.")
        st.button(
            "Send it",
            key=f"propose_send_{slot}",
            on_click=send,
            args=(store, target, change, slot),
        )


def reopen(target: Target, fresh: Copy, titles: dict[str, str], turn: int) -> None:
    uploaded = st.file_uploader("Open a copy you saved", type=["json"], key=f"copy_file_{turn}")
    if uploaded is None:
        return
    try:
        copy = own_copy.from_file(uploaded.getvalue())
        if copy.series != target.series:
            raise Problem("This copy is of another forecast. Open it on that forecast's page.")
        put(target, *own_copy.refresh(copy, fresh, titles))
    except Problem as reason:
        st.warning(str(reason))
        return
    st.rerun()


def show(
    state: str, target: Target, outcomes: pd.DataFrame, store, decision_store, forecast
) -> Preview | None:
    """Draw the choices. Return the copy and the shared forecast, to chart side by side."""
    st.subheader(f"Your own copy of the {target.name} forecast")
    st.caption(
        "Change the forecast here to test your own view. Only you can see your copy, and the "
        "shared forecast does not change. The app stores nothing unless you propose a change."
    )
    try:
        added, _ = decided.assumptions(decision_store)
        every = decided.listed(decision_store)
        agreed = approved_now(decision_store, target.series)
    except Exception:
        logging.exception("Could not read the assumptions")
        st.error("The shared assumptions could not be loaded, so a copy cannot be made now.")
        return None
    shared, plain, _ = base.saved_values(store, forecast)
    found = [one for one in every if one.series == target.series]
    known = own_copy.sizes(found, added, outcomes, forecast.data_to)
    approved = {
        one.assumption.id: {
            "percent": 100
            * full_effect(
                one.answers, level_before(one.assumption, outcomes, forecast.data_to).sum()
            )["mid"],
            "months": one.answers["timing"].mid,
        }
        for one in agreed
    }
    fresh = own_copy.start(target.series, forecast.id, known, approved)
    titles = {key: assumption.title for key, (assumption, _, _) in known.items()}
    turn = st.session_state.get(TURN, 0)
    copy = st.session_state.get(held(target), fresh)
    if copy.made_from != fresh.made_from or len(copy.choices) != len(fresh.choices):
        copy, _ = own_copy.refresh(copy, fresh, titles)

    for note in st.session_state.pop("copy_notes", []):
        st.info(note)
    st.markdown("**Changes proposed for everyone**")
    if not known:
        st.caption("Nobody has proposed a change to this forecast yet.")
    copy = replace(copy, choices=shared_choices(copy, known, turn))
    st.markdown("**Your own changes**")
    own_changes(target, copy, plain["month"], turn)
    propose_form(target, copy, decision_store, turn)
    st.session_state[held(target)] = copy

    values = own_copy.forecast(copy, known, plain, outcomes, forecast.data_to)
    given = (target, state, outcomes, forecast.data_to)
    changed, before = line(values, *given), line(shared, *given)
    begun = [
        (known[choice.assumption][0].starts, known[choice.assumption][0].title)
        for choice in copy.choices
        if choice.included
    ] + [(change.starts, change.title) for change in copy.own]
    # Each is listed with where it begins. How far each one alone moves the line is not split out.
    notes = tuple(
        note
        for starts, title in begun
        for note in bend_notes.added(changed, changed, starts, title)
    )
    picture = Preview(changed, before, band(values, *given), notes)
    with st.container(horizontal=True):
        st.download_button(
            "Save your copy",
            own_copy.to_file(copy),
            file_name=f"{target.series}-my-copy.json",
            mime="application/json",
            type="primary",
            on_click="ignore",
            key=f"copy_save_{target.series}",
        )
        st.download_button(
            "Download the figures",
            pd.DataFrame({"your copy": picture.changed, "shared": picture.before}).to_csv(
                index_label=target.frequency, date_format="%Y-%m-%d"
            ),
            file_name=f"{target.series}-my-copy-{state}.csv",
            mime="text/csv",
            on_click="ignore",
            key=f"copy_figures_{target.series}",
        )
        st.button("Start over", key=f"copy_reset_{turn}", on_click=put, args=(target, None))
    st.caption(
        "The saved file holds your choices, not figures. Open it later to apply them to the "
        "latest forecast."
    )
    reopen(target, fresh, titles, turn)
    return picture
