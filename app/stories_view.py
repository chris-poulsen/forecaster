"""The Stories page: each story's phases beside SNAP, its events and what to check."""

from datetime import date

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from forecaster import dashboard
from forecaster.states import STATES
from forecaster.stories import Phase, Story, load_all, phases

BLUE = "#257de0"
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
    return pd.DataFrame(
        {
            "Date": [event.starts for event in story.events],
            "Known": [event.known for event in story.events],
            "Event": [event.title for event in story.events],
            "Sign": [SIGNS[event.signal] for event in story.events],
            "Source": [event.reports[0].url for event in story.events],
        }
    )


def dates(*names: str) -> dict:
    return {name: st.column_config.DateColumn(format="D MMM YYYY") for name in names}


def show(state: str, snap: pd.DataFrame, ledger: pd.DataFrame) -> None:
    """Draw one story beside ``snap``. ``ledger`` holds the FEMA events."""
    today = date.today()
    stories = {story.title: story for story in load_all()}
    found = {title: phases(story, today) for title, story in stories.items()}
    stories = dict(sorted(stories.items(), key=lambda item: found[item[0]][0].starts))
    found = {title: found[title] for title in stories}
    st.title("Stories")
    st.caption("Related events over time, and the phases they move through")
    st.warning(
        "Drafts written by AI, mostly from official records. Nobody has approved them, and no "
        "forecast uses them."
    )

    with st.container(border=True, key="story_card"):
        st.subheader(f"SNAP households in {STATES.get(state, 'all states')}, and every story")
        households = dashboard.total_series(snap, state, "month")
        first = min(story_phases[0].starts for story_phases in found.values())
        households = households[households.index >= pd.Timestamp(first) - pd.DateOffset(years=1)]
        if households.empty:
            st.info("No SNAP data for this state.")
        else:
            st.plotly_chart(stories_chart(households, found), config={"displayModeBar": False})
        shades = ", ".join(f"**{name}** ({MEANINGS[name].lower()})" for name in MEANINGS)
        st.caption(
            f"The bars show the phases, stronger when more serious: {shades}. Phases are "
            "national. The scale does not start at zero. Moving together does not prove that one "
            "caused the other."
        )

    title = st.selectbox("Story to read", list(stories))
    story = stories[title]
    st.header(title)
    st.markdown(story.summary)

    with st.container(border=True, key="phases_card"):
        st.subheader("Phases")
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
        st.subheader("How it could affect SNAP")
        for channel in story.channels:
            first, last = channel.lag_months
            st.markdown(
                f"- **{channel.name}: {channel.direction}**, after {first} to {last} months. "
                f"{channel.reason}"
            )
        st.caption("Expectations written down before testing. None has been tested.")

    with st.container(border=True, key="uncertain_card"):
        st.subheader("What the AI was unsure about")
        st.markdown("\n".join(f"- {point}" for point in story.uncertain))

    with st.container(border=True, key="story_events_card"):
        st.subheader(f"Events ({len(story.events)})")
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
                "to this story."
            )
