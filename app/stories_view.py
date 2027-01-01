"""Stories: each one's phases beside SNAP and its events, and their review by a person.

Learn shows ``show``. Research shows ``reviews``.
"""

import logging
from datetime import UTC, date, datetime

import answers as decided
import pandas as pd
import plotly.graph_objects as go
import shell
import streamlit as st

from forecaster import dashboard
from forecaster.events import policy
from forecaster.states import STATES
from forecaster.stories import (
    Approval,
    Phase,
    Story,
    is_approved,
    latest,
    load_all,
    phases,
    version,
)
from forecaster.stories.store import FileStore, TableStore

BLUE = "#257de0"
PARAMETER = "story"
ROW, LINE = 50, 300  # Heights in pixels of one story's bar and of the line above them.
# One hue, stronger when a story is more serious. The table below names every phase.
SHADES = {"escalating": 0.75, "sustained": 0.5, "emerging": 0.35, "easing": 0.25, "dormant": 0.08}
MEANINGS = {
    "emerging": "First signs, scale unclear",
    "escalating": "Getting worse",
    "sustained": "Still serious, no new sign for 60 days",
    "easing": "Signs of recovery",
    "dormant": "Over for now, but could return",
}
SIGNS = {"worse": "Worse", "better": "Better", "over": "Over", "none": "No effect on phase"}


def stories_chart(households: pd.Series, found: dict[str, list[Phase]]) -> go.Figure:
    """Draw SNAP households above a bar for each story, on the same dates.

    ``found`` holds each story's phases by its title.
    """
    figure = go.Figure(
        go.Scatter(
            x=households.index,
            y=households,
            mode="lines",
            line={"color": BLUE, "width": 2},
            hovertemplate="%{x|%b %Y}: %{y:,.0f} households<extra></extra>",
        )
    )
    today = pd.Timestamp(date.today())
    for row, (title, story_phases) in enumerate(found.items()):
        starts = [pd.Timestamp(phase.starts) for phase in story_phases]
        # A phase can be announced before it starts, so the last one may still be to come.
        ends = [*starts[1:], max(today, starts[-1])]
        for phase, start, end in zip(story_phases, starts, ends, strict=True):
            figure.add_bar(
                # Bars on a date axis take their length in milliseconds.
                x=[(end - start).total_seconds() * 1000],
                y=[row],
                base=[start],
                orientation="h",
                width=0.45,
                yaxis="y2",
                marker={
                    "color": f"rgba(217,88,26,{SHADES[phase.name]})",
                    "line": {"color": "rgba(128,128,128,0.35)", "width": 1},
                },
                customdata=[[phase.name.capitalize(), f"{start:%-d %b %Y}", f"{end:%-d %b %Y}"]],
                hovertemplate=title
                + ": %{customdata[0]}<br>%{customdata[1]} to %{customdata[2]}<extra></extra>",
            )
        figure.add_annotation(
            text=title,
            x=0,
            xref="paper",
            xanchor="left",
            y=row - 0.27,
            yref="y2",
            yanchor="bottom",
            showarrow=False,
        )
    rows = ROW * len(found)
    height = LINE + rows
    figure.update_layout(
        height=height,
        margin={"l": 0, "r": 0, "t": 8, "b": 0},
        showlegend=False,
        barmode="overlay",
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        xaxis={"showgrid": False, "type": "date", "anchor": "y2"},
        yaxis={
            "domain": [(rows + 20) / height, 1],
            "gridcolor": "rgba(128,128,128,0.18)",
            "tickformat": ".3~s",
        },
        yaxis2={
            "domain": [0, rows / height],
            "range": [len(found) - 0.7, -0.9],
            "visible": False,
            "fixedrange": True,
        },
    )
    return figure


def phase_table(found: list[Phase], story: Story) -> pd.DataFrame:
    titles = {event.id: event.title for event in story.events}
    return pd.DataFrame(
        {
            "Phase": [phase.name.capitalize() for phase in found],
            "Began": [phase.starts for phase in found],
            "Because": [
                "; ".join(titles[name] for name in phase.because) or "No new sign either way"
                for phase in found
            ],
        }
    )


def event_table(story: Story) -> pd.DataFrame:
    replaced = dashboard.replacements(policy.load())
    table = pd.DataFrame(
        {
            "Date": [event.starts for event in story.events],
            "Known": [event.known for event in story.events],
            "Event": [event.title for event in story.events],
            "Status": [replaced.get(event.id, "") for event in story.events],
            "Sign": [SIGNS[event.signal] for event in story.events],
            "Source": [event.reports[0].url for event in story.events],
        }
    )
    return table if any(table["Status"]) else table.drop(columns="Status")


def dates(*names: str) -> dict:
    return {name: st.column_config.DateColumn(format="D MMM YYYY") for name in names}


def read_approvals(store: FileStore | TableStore) -> list[Approval] | None:
    """Return the approvals, or None if they cannot be read. Kept for this visit only."""
    if "approvals" not in st.session_state:
        try:
            st.session_state["approvals"] = store.read()
        except Exception:
            logging.exception("Could not read the approvals")
            return None
    return st.session_state["approvals"]


def decision(approvals: list[Approval], story: Story, now: datetime) -> str:
    """Describe where a story stands with its reviewers."""
    last = latest(approvals, story, now)
    if last is None:
        return "Waiting for review"
    who = f"{last.reviewer}, {last.decided:%-d %b %Y}"
    if not last.approved:
        return f"Approval undone by {who}"
    if is_approved(approvals, story, now):
        return f"Approved by {who}"
    return f"Changed since it was approved by {who}"


def why_not_saved(error: Exception) -> str:
    """Say what to do about a failed save, without showing the database's own message."""
    # Databricks names the first for a read-only token and either for a missing grant.
    if any(name in str(error) for name in ("INSUFFICIENT_PERMISSIONS", "PERMISSION_DENIED")):
        return (
            "This could not be saved, because the app's Databricks token is not allowed to write "
            "to the approvals table. Nothing changed. The operations guide says how to fix it."
        )
    return "This could not be saved. Nothing changed. The app's log gives the reason."


def save(store: FileStore | TableStore, stories: dict[str, Story], approved: bool) -> None:
    """Record a decision about each story picked in the form. Runs before the page is drawn."""
    picked = [stories[title] for title in st.session_state["to_review"]]
    reviewer = st.session_state["reviewer"].strip()
    if not picked or not reviewer:
        st.session_state["review_result"] = ("warning", "Pick a timeline and type your name first.")
        return
    now = datetime.now(UTC)
    note = st.session_state["review_note"].strip()
    try:
        store.add(
            Approval(story.id, version(story, now), reviewer, now, approved, comment=note)
            for story in picked
        )
    except Exception as error:
        logging.exception("Could not save the approvals")
        st.session_state["review_result"] = ("error", why_not_saved(error))
        return
    st.session_state.pop("approvals", None)
    decided.clear()
    shell.remember(reviewer)
    st.session_state["to_review"] = []
    st.session_state["review_note"] = ""
    names = ", ".join(story.title for story in picked)
    done = "Approved" if approved else "Approval undone"
    st.session_state["review_result"] = ("success", f"{done}: {names}.")


def waiting(stories, approvals: list[Approval]) -> int:
    """Count the stories that nobody has approved as they are now."""
    now = datetime.now(UTC)
    return sum(not is_approved(approvals, story, now) for story in stories)


def in_order() -> tuple[dict[str, Story], dict[str, list[Phase]]]:
    """Return every story and its phases, by title, with the earliest first."""
    today = date.today()
    stories = {story.title: story for story in load_all()}
    found = {title: phases(story, today) for title, story in stories.items()}
    stories = dict(sorted(stories.items(), key=lambda item: found[item[0]][0].starts))
    return stories, {title: found[title] for title in stories}


def reviews(store: FileStore | TableStore, page) -> None:
    """Draw the review of every story. ``page`` is the one that shows a story in full."""
    st.markdown(
        "An event timeline lists the related events of one major disruption, such as COVID-19, "
        "and how serious it was over time. AI wrote these. Read one, then say whether its events "
        "make sense."
    )
    stories, found = in_order()
    review_card(stories, found, store)
    st.subheader("Read each timeline")
    for title, story in stories.items():
        shell.row(
            f"story_{story.id}",
            page,
            title,
            f"{found[title][-1].name.capitalize()} since {found[title][-1].starts:%-d %b %Y}. "
            f"{len(story.events)} events.",
            icon=":material/auto_stories:",
            params={PARAMETER: story.id},
        )


def review_card(
    stories: dict[str, Story], found: dict[str, list[Phase]], store: FileStore | TableStore
) -> None:
    """List every story with its approval, and let a reviewer decide on several at once."""
    now = datetime.now(UTC)
    with st.container(border=True, key="review_card"):
        st.subheader("Approve or undo a timeline")
        approvals = read_approvals(store)
        if approvals is None:
            st.info("Approvals are not available right now. You can still read the timelines.")
            return
        # Waiting before approved, and stories still under way before those that are over.
        order = sorted(
            stories,
            key=lambda title: (
                is_approved(approvals, stories[title], now),
                found[title][-1].name == "dormant",
                -found[title][-1].starts.toordinal(),
            ),
        )
        st.dataframe(
            pd.DataFrame(
                {
                    "Event timeline": order,
                    "Phase now": [found[title][-1].name.capitalize() for title in order],
                    "Review": [decision(approvals, stories[title], now) for title in order],
                }
            ),
            hide_index=True,
            height="content",
        )
        with st.form("review", border=False):
            st.multiselect(
                "Event timelines", order, key="to_review", placeholder="Pick one or more"
            )
            name, note = st.columns(2)
            shell.reviewer(name, "reviewer")
            note.text_input("Comment (optional)", key="review_note", max_chars=300)
            yes, no, _ = st.columns([1, 1, 3])
            yes.form_submit_button(
                "Approve",
                type="primary",
                width="stretch",
                on_click=save,
                args=(store, stories, True),
            )
            no.form_submit_button(
                "Undo approval", width="stretch", on_click=save, args=(store, stories, False)
            )
        if "review_result" in st.session_state:
            kind, message = st.session_state.pop("review_result")
            getattr(st, kind)(message)
        st.caption(
            "Approve a timeline if its events and phases make sense. That does not mean it "
            "improves a forecast. A change of phase asks for a new review. Anyone who can open "
            "this app can "
            "approve, and names are not checked."
        )


def chosen(stories: dict[str, Story]) -> str:
    """Ask which story to read. The address can name one, by its id."""
    titles = {story.id: title for title, story in stories.items()}
    named = st.query_params.get(PARAMETER)
    if named in titles and named != st.session_state.get("story_named"):
        st.session_state["story_shown"] = titles[named]
    title = st.selectbox("Read about one event", list(stories), key="story_shown")
    st.query_params[PARAMETER] = st.session_state["story_named"] = stories[title].id
    return title


def show(state: str, snap: pd.DataFrame, ledger: pd.DataFrame) -> None:
    """Draw every story beside ``snap``, then one in full. ``ledger`` holds the FEMA events."""
    stories, found = in_order()
    st.markdown(
        "SNAP is the food assistance program once called food stamps. Each bar under the chart "
        "is a major event, such as COVID-19, with its timeline of related events. AI wrote the "
        "timelines, mostly from official records. No forecast uses them yet, because a first "
        "test found that they did not help."
    )

    with st.container(border=True, key="story_card"):
        st.subheader(
            f"SNAP households in {STATES.get(state, 'all states')}, "
            "beside major events that may affect them"
        )
        households = dashboard.total_series(snap, state, "month")
        first = min(story_phases[0].starts for story_phases in found.values())
        households = households[households.index >= pd.Timestamp(first) - pd.DateOffset(years=1)]
        if households.empty:
            st.info("No SNAP data for this state.")
        else:
            st.plotly_chart(stories_chart(households, found), config={"displayModeBar": False})
        shades = ", ".join(f"**{name}** ({MEANINGS[name].lower()})" for name in MEANINGS)
        st.caption(
            f"Each bar shows how serious an event was, darker when more serious: {shades}. "
            "These are national. The scale does not start at zero. Moving together does not "
            "prove that one "
            "caused the other."
        )

    title = chosen(stories)
    story = stories[title]
    st.header(title)
    st.markdown(story.summary)

    with st.container(border=True, key="phases_card"):
        st.subheader(f"{title}: how serious it was over time")
        st.dataframe(
            phase_table(found[title], story),
            hide_index=True,
            height="content",
            column_config={
                **dates("Began"),
                "Because": st.column_config.TextColumn(width="large"),
            },
        )
        st.caption(
            "Set by fixed rules from the events below, using only what was public at the time."
        )

    with st.container(border=True, key="channels_card"):
        st.subheader(f"{title}: how it could affect SNAP households")
        for channel in story.channels:
            first, last = channel.lag_months
            st.markdown(
                f"- **{channel.name}: {channel.direction}**, after {first} to {last} months. "
                f"{channel.reason}"
            )
        st.caption("Expectations written down before testing. None has been tested.")

    with st.container(border=True, key="uncertain_card"):
        st.subheader(f"{title}: what the AI was unsure about")
        st.markdown("\n".join(f"- {point}" for point in story.uncertain))

    with st.container(border=True, key="story_events_card"):
        st.subheader(f"{title}: the {len(story.events)} events in its timeline")
        st.dataframe(
            event_table(story),
            hide_index=True,
            height="content",
            column_config={
                **dates("Date", "Known"),
                "Event": st.column_config.TextColumn(width="large"),
                "Source": st.column_config.LinkColumn(display_text="Open"),
            },
        )
        declarations = int(ledger["incident"].isin(story.fema_incidents).sum())
        if declarations:
            st.caption(
                f"{declarations} FEMA declarations, one for each state or territory, also belong "
                "to this timeline."
            )
