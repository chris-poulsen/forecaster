"""Reads saved forecasts and draws them. Every page that shows a forecast uses this."""

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import cycle, pairwise

import bend_notes
import pandas as pd
import plotly.graph_objects as go
import shell
import streamlit as st
from what_if_colors import DASHES

from forecaster.bends import Note
from forecaster.forecasts.record import Case, Forecast
from forecaster.scenarios import of_saved
from forecaster.series import CATALOGUE
from forecaster.targets import ALL_STATES, TARGETS, Target, actual, combine, weights

ACTUAL_COLOR = "#8a8f98"
KIND_NAMES = {
    "base": "Main forecast",
    "without": "Main forecast before assumptions",
    "upside": "Upside",
    "downside": "Downside",
}
WITHOUT = "Without assumptions"
HISTORY_YEARS = 3
HOVER_DATES = {"week": "Week of %-d %b %Y", "month": "%b %Y", "quarter": "Q%q %Y"}
PLOT_HEIGHT = 270
LABEL_HEIGHT = 17
"""Rough sizes in pixels, used to keep the labels at the ends of lines apart."""


# A saved forecast never changes, so its values can be kept. The list and cases can grow.
@st.cache_data(ttl=600, show_spinner="Loading forecasts")
def read_forecasts(_store) -> list[Forecast]:
    return _store.forecasts()


@st.cache_data(ttl=600, show_spinner=False)
def read_cases(_store, ref: str) -> list[Case]:
    order = {kind: place for place, kind in enumerate(KIND_NAMES)}
    return sorted(_store.cases(ref), key=lambda case: (order[case.kind], case.rank))


@st.cache_data(show_spinner=False)
def read_values(_store, case_ref: str) -> pd.DataFrame:
    return _store.values(case_ref)


def line(
    values: pd.DataFrame,
    target: Target,
    state: str,
    outcomes: pd.DataFrame,
    data_to,
    column: str = "mid",
) -> pd.Series:
    """Return a case's months for one state, or for all of them together."""
    return combine(values, target, state, weights(outcomes, data_to), column)


def against_base(values: pd.Series, base: pd.Series, target: Target) -> str:
    if target.is_rate:
        gap = (values - base).mean()
        amount, higher = f"{abs(gap):.1f} points", gap > 0
    else:
        gap = values.sum() / base.sum() - 1
        amount, higher = f"{abs(gap):.1%}", gap > 0
    return f"{amount} {'higher' if higher else 'lower'} than the main forecast"


def band(
    values: pd.DataFrame, target: Target, state: str, outcomes: pd.DataFrame, data_to
) -> pd.DataFrame:
    """Return a scenario's low and high estimates, or nothing if it was saved without them."""
    if state != ALL_STATES:
        values = values[values["region"] == target.area(state)]
    if values[["low", "high"]].isna().any(axis=None):
        return pd.DataFrame(columns=["low", "high"])
    return pd.DataFrame(
        {
            column: line(values, target, state, outcomes, data_to, column)
            for column in ("low", "high")
        }
    )


def shade(color: str, strength: float = 0.14) -> str:
    red, green, blue = (int(color[i : i + 2], 16) for i in (1, 3, 5))
    return f"rgba({red},{green},{blue},{strength})"


def layout(figure: go.Figure, **yaxis) -> go.Figure:
    figure.update_layout(
        height=360,
        margin={"l": 0, "r": 0, "t": 8, "b": 0},
        hovermode="x unified",
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        legend={"orientation": "h", "y": -0.12, "yanchor": "top", "x": 0, "xanchor": "left"},
        yaxis={"gridcolor": "rgba(128,128,128,0.18)", **yaxis},
        xaxis={"showgrid": False, "hoverformat": "%b %Y"},
    )
    return figure


def spread(values: Sequence[float], span: float) -> list[float]:
    """Return how many pixels to move each label up or down so that none covers another."""
    places = [value / (span or 1) * PLOT_HEIGHT for value in values]
    order = sorted(range(len(places)), key=places.__getitem__)
    moved = list(places)
    for below, above in pairwise(order):
        moved[above] = max(moved[above], moved[below] + LABEL_HEIGHT)
    # The main forecast's label stays beside its line, and the others move around it.
    shift = moved[0] - places[0]
    return [new - shift - old for new, old in zip(moved, places, strict=True)]


def chart(
    target: Target,
    happened: pd.Series,
    base: pd.Series,
    scenarios: dict[str, pd.Series],
    bands: dict[str, pd.DataFrame] | None = None,
    name: str = "Main forecast",
    colors: dict[str, str] | None = None,
    ends: dict[str, str] | None = None,
    picked: str | None = None,
    notes: Sequence[Note] = (),
) -> go.Figure:
    """Draw what happened in gray, and the forecast in the series' color.

    ``base`` is the only solid forecast line, called ``name``. ``bands`` holds the low and high
    estimates of the scenarios that have them. ``colors`` holds the scenarios with a color of their
    own, and ``ends`` the words beside the end of their lines. The one ``picked`` is thicker.
    The main forecast's last figure is always written beside it. ``notes`` are numbered on its line.
    """
    colors, ends = colors or {}, ends or {}
    figure_at_end = shell.in_words(target, base.iloc[-1])
    number = "%{y:.1f}%" if target.is_rate else "%{y:,.0f}"
    if target.is_average:
        number = "%{y:,.1f}"
    if target.dollars:
        number = "%{y:$.4s}"
        happened, base = happened * target.dollars, base * target.dollars
        scenarios = {name: values * target.dollars for name, values in scenarios.items()}
        bands = {name: limits * target.dollars for name, limits in (bands or {}).items()}
    figure = go.Figure(
        go.Scatter(
            x=happened.index,
            y=happened,
            name="What happened",
            mode="lines",
            line={"color": ACTUAL_COLOR, "width": 2},
            hovertemplate=number,
        )
    )
    for title, limits in (bands or {}).items():
        figure.add_scatter(
            x=[*limits.index, *limits.index[::-1]],
            y=[*limits["high"], *limits["low"][::-1]],
            fill="toself",
            mode="lines",
            fillcolor=shade(colors.get(title, target.color)),
            line={"width": 0},
            hoverinfo="skip",
            showlegend=False,
        )
    figure.add_scatter(
        x=base.index,
        y=base,
        name=name,
        mode="lines",
        line={"color": target.color, "width": 3},
        hovertemplate=number,
    )
    if len(happened):
        figure.add_vline(
            x=happened.index[-1],
            line={"color": "rgba(128,128,128,0.6)", "width": 1, "dash": "dot"},
        )
    for dash, (title, values) in zip(cycle(DASHES), scenarios.items(), strict=False):
        figure.add_scatter(
            x=values.index,
            y=values,
            name=title,
            mode="lines",
            line={
                "color": colors.get(title, target.color),
                "width": 4 if title == picked else 2,
                "dash": dash,
            },
            hovertemplate=number,
        )
    # Words at the ends of lines say which is which without hovering, or telling colors apart.
    labels = [(base.iloc[-1], figure_at_end, target.color)]
    labels += [
        (scenarios[t].iloc[-1], text, colors.get(t, target.color)) for t, text in ends.items()
    ]
    # Income and prices are far from zero, so starting there would hide where they are heading.
    # The same holds for several what-ifs, which would be squeezed together.
    far = target.dollars or target.is_average or bool(colors)
    drawn = pd.concat([happened, base, *scenarios.values()])
    span = drawn.max() - (drawn.min() if far else min(drawn.min(), 0))
    moves = spread([value for value, *_ in labels], span)
    for (value, text, color), move in zip(labels, moves, strict=True):
        figure.add_annotation(
            x=base.index[-1],
            y=value,
            text=f"<b>{text}</b>",
            xanchor="left",
            xshift=6,
            yshift=move,
            showarrow=False,
            font={"color": color},
        )
    bend_notes.mark(figure, notes, base)
    scale = {"ticksuffix": "%"} if target.is_rate else {"tickformat": "~s"}
    if target.dollars:
        scale = {"tickformat": "$~s"}
    layout(figure, rangemode="normal" if far else "tozero", **scale)
    figure.update_xaxes(hoverformat=HOVER_DATES[target.frequency])
    # The legend takes a row for each line, so a taller chart keeps its plot the same size.
    figure.update_layout(margin={"r": 88}, height=360 + 19 * len(colors))
    figure.update_xaxes(range=[(happened if len(happened) else base).index[0], base.index[-1]])
    return figure


def shading(bands: dict[str, pd.DataFrame], chosen: list[str]) -> str:
    """Explain the shaded areas of the chart, where there are any."""
    text = ""
    if not bands["Base"].empty:
        text = " The shaded area is the range, designed to cover 8 in 10 outcomes."
    if chosen:
        text += (
            " Each what-if has its own color. They are separate, so their effects are not added "
            "together. The vertical axis does not start at zero."
        )
    return text


def described(forecast: Forecast) -> str:
    data_to = TARGETS[forecast.series].period(forecast.data_to)
    return f"{forecast.id}, made {forecast.as_of:%-d %b %Y}, data to {data_to}"


def history_of(target: Target, state: str, outcomes: pd.DataFrame) -> pd.Series:
    return actual(outcomes, target, state).iloc[-HISTORY_YEARS * target.per_year :]


@dataclass(frozen=True)
class Opened:
    """One saved version of a forecast, worked out for a state. Each part is by a case's label."""

    forecast: Forecast
    cases: list[Case]
    lines: dict[str, pd.Series]
    limits: dict[str, pd.DataFrame]

    @property
    def base(self) -> pd.Series:
        return self.lines["Base"]

    @property
    def what_ifs(self) -> list[Case]:
        return [case for case in self.cases if case.kind not in ("base", "without")]


def opened(state: str, target: Target, outcomes: pd.DataFrame, store, forecast) -> Opened:
    cases = read_cases(store, forecast.ref)
    given = (target, state, outcomes, forecast.data_to)
    stored = {case.label: read_values(store, case.ref) for case in cases}
    return Opened(
        forecast,
        cases,
        {label: line(values, *given) for label, values in stored.items()},
        {label: band(values, *given) for label, values in stored.items()},
    )


def figures(shown: Opened, target: Target, state: str) -> pd.DataFrame:
    """Return every case of a version as one table, to download."""
    kinds = {"Base": "base case", WITHOUT: "without assumptions"}
    found = {case.label: of_saved(target.series, case.title) for case in shown.what_ifs}
    chances = {label: one.mid for label, one in found.items() if one}
    return pd.concat(
        pd.DataFrame(
            {
                "id": f"{shown.forecast.id} {label}",
                "series": target.series,
                "kind": kinds.get(label, "what if"),
                "state": state,
                "likelihood_percent": chances.get(label),
                target.frequency: values.index.date,
                "value": values.to_numpy(),
                "unit": CATALOGUE[target.series].unit,
                "low": shown.limits[label]["low"].reindex(values.index).to_numpy(),
                "high": shown.limits[label]["high"].reindex(values.index).to_numpy(),
            }
        )
        for label, values in shown.lines.items()
    )


def list_cases(shown: Opened, target: Target) -> None:
    """Describe each case in a block rather than a table, so that it reads well on a phone."""
    for case in shown.cases:
        compared = ""
        if case in shown.what_ifs:
            likely = of_saved(target.series, case.title)
            compared = f" · {likely.short if likely else 'chance not yet researched'}"
        if case.kind != "base":
            change = against_base(shown.lines[case.label], shown.base, target)
            compared += f" · {change} on average"
        st.markdown(
            f"**{shown.forecast.id} {case.label}** · {KIND_NAMES[case.kind]}{compared}  \n"
            f"**{case.title}.** " + ("" if case.kind == "without" else case.description)
        )
