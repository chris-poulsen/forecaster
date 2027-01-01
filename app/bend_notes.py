"""Numbered marks on a forecast chart, and the key under it that says what each one is.

Numbers keep the chart clean however many there are, and the key works on a phone, where nothing
can be hovered over.
"""

import html
import re
from collections.abc import Sequence

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from forecaster import bends
from forecaster.bends import Note

# Shape and color by kind, so that color is never all that tells two kinds apart.
LOOKS = {
    bends.SEASON: ("circle", "#5f6875"),
    bends.REPEAT: ("square", "#5f6875"),
    bends.ASSUMPTION: ("diamond", "#7a5af0"),
    bends.WHAT_IF: ("diamond", "#c2408f"),
    bends.PLAN: ("diamond", "#7a5af0"),
}
MOST = 8
WHY = {
    bends.SEASON: "**Circles** are the usual swing with the time of year, not a new event.",
    bends.REPEAT: "**Squares** copy a move from the past year that the season does not explain. "
    "It may have been a one-off, so do not read it as a predicted event.",
}


def ordered(notes: Sequence[Note]) -> list[Note]:
    """Return the notes by date. Things people added are kept first when there are too many."""
    added = [n for n in notes if n.kind not in (bends.SEASON, bends.REPEAT)]
    own = [n for n in notes if n.kind in (bends.SEASON, bends.REPEAT)]
    return sorted((added + own)[:MOST], key=lambda n: n.at)


def _height(line: pd.Series, at: pd.Timestamp) -> float:
    return float(line.iloc[max(line.index.searchsorted(at, side="right") - 1, 0)])


def _literal(text: str) -> str:
    """Keep a name a person typed from being read as a link, an image or formatting."""
    return re.sub(r"([\\`*_\[\]<>$:~#|!])", r"\\\1", text)


def starting(line: pd.Series, at) -> pd.Timestamp | None:
    """Return the first period of ``line`` on or after ``at``, or nothing if it ends before."""
    later = line.index[line.index >= pd.Timestamp(at)]
    return later[0] if len(later) else None


def added(
    changed: pd.Series,
    before: pd.Series,
    starts,
    title: str,
    kind: str = bends.ASSUMPTION,
) -> tuple[Note, ...]:
    """Note where something a person added begins, and how far it has moved the line by the end.

    ``changed`` is the forecast with it and ``before`` without. Nothing is noted if it begins
    after the forecast ends.
    """
    at = starting(changed, starts)
    if at is None or changed.empty:
        return ()
    if pd.Timestamp(starts) < changed.index[0]:
        detail = "This is already under way."
    else:
        detail = f"This begins in {pd.Timestamp(starts):%b %Y}."
    end = before.get(changed.index[-1])
    if end:
        share = changed.iloc[-1] / end - 1
        if abs(share) >= 0.0005:
            way = "higher" if share > 0 else "lower"
            detail += (
                f" It leaves the forecast {abs(share):.1%} {way} by {changed.index[-1]:%b %Y}."
            )
    return (Note(at, None, kind, title, detail),)


def mark(figure: go.Figure, notes: Sequence[Note], line: pd.Series, scale: float = 1) -> None:
    """Put a numbered mark on ``line`` for each note, in the order of ``ordered``."""
    if not notes or line.empty:
        return
    # Notes at the same date share a mark, which lists their numbers.
    at: dict[pd.Timestamp, list[tuple[int, Note]]] = {}
    for number, note in enumerate(notes, 1):
        at.setdefault(note.at, []).append((number, note))
    figure.add_scatter(
        x=list(at),
        y=[_height(line, when) * scale for when in at],
        mode="markers+text",
        # Plotly fades markers of differing sizes unless told not to.
        opacity=1,
        marker={
            "opacity": 1,
            "size": [20 + 6 * (len(group) - 1) for group in at.values()],
            "symbol": [LOOKS[group[0][1].kind][0] for group in at.values()],
            "color": [LOOKS[group[0][1].kind][1] for group in at.values()],
            "line": {"color": "white", "width": 1.5},
        },
        text=[",".join(str(number) for number, _ in group) for group in at.values()],
        textfont={"color": "white", "size": 11},
        textposition="middle center",
        # A title can be one that a person proposed, so none of it is read as markup.
        customdata=[
            "<br>".join(f"{n}. {html.escape(note.title, quote=False)}" for n, note in group)
            for group in at.values()
        ],
        hovertemplate="%{customdata}<extra></extra>",
        showlegend=False,
        cliponaxis=False,
    )


def key(notes: Sequence[Note], line: pd.Series) -> None:
    """List what each number on the chart means. ``line`` is the forecast that was marked."""
    if not notes:
        level = line.abs().mean() if len(line) else 0
        if len(line) and line.max() - line.min() < bends.LEAST_MOVE * level:
            st.caption(
                "This forecast is nearly flat. Nothing in it, such as the time of year, moves it "
                "enough to mark."
            )
        return
    st.markdown("**Why the line moves**")
    st.markdown(
        "\n".join(
            f"{number}. **{_literal(note.title)}.** {note.detail}"
            for number, note in enumerate(notes, 1)
        )
    )
    kinds = {note.kind for note in notes}
    why = [text for kind, text in WHY.items() if kind in kinds]
    if why:
        st.caption(" ".join(why))
