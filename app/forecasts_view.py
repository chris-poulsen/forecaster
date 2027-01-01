"""Reads saved forecasts and draws them. Every page that shows a forecast uses this."""

from collections.abc import Sequence
from dataclasses import dataclass

import bend_notes
import pandas as pd
import plotly.graph_objects as go
import shell
import streamlit as st

from forecaster.bends import Note
from forecaster.forecasts.record import Case, Forecast
from forecaster.scenarios import of_saved
from forecaster.series import CATALOGUE
from forecaster.targets import ALL_STATES, TARGETS, Target, actual, combine, weights

ACTUAL_COLOR = "#8a8f98"
KIND_NAMES = {
    "base": "Main forecast",
    "without": "Main forecast before assumptions",
    "upside": "Upside (higher)",
    "downside": "Downside (lower)",
}
WITHOUT = "Without assumptions"
HISTORY_YEARS = 3
HOVER_DATES = {"week": "Week of %-d %b %Y", "month": "%b %Y", "quarter": "Q%q %Y"}
MOST_SCENARIOS = 2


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
        return f"{(values - base).mean():+.1f} points against the main forecast"
    return f"{values.sum() / base.sum() - 1:+.1%} against the main forecast"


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


def chart(
    target: Target,
    happened: pd.Series,
    base: pd.Series,
    scenarios: dict[str, pd.Series],
    bands: dict[str, pd.DataFrame] | None = None,
    name: str = "Main forecast",
    marked: str | None = None,
    notes: Sequence[Note] = (),
) -> go.Figure:
    """Draw what happened in gray, and the forecast in the series' color.

    ``base`` is the only solid forecast line, called ``name``. ``bands`` holds the low and high
    estimates of the scenarios that have them. The last figure is written beside the scenario
    ``marked``, or else beside the main forecast. ``notes`` are numbered on the base case's line.
    """
    ending = (scenarios[marked] if marked else base).iloc[[-1]]
    ends = shell.in_words(target, ending.iloc[0])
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
    for limits in (bands or {}).values():
        figure.add_scatter(
            x=[*limits.index, *limits.index[::-1]],
            y=[*limits["high"], *limits["low"][::-1]],
            fill="toself",
            mode="lines",
            fillcolor=shade(target.color),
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
    # The last figure is written beside its line, so that it needs no hovering.
    figure.add_annotation(
        x=ending.index[0],
        y=ending.iloc[0] * (target.dollars or 1),
        text=f"<b>{ends}</b>",
        xanchor="left",
        xshift=6,
        showarrow=False,
        font={"color": target.color},
    )
    if len(happened):
        figure.add_vline(
            x=happened.index[-1],
            line={"color": "rgba(128,128,128,0.6)", "width": 1, "dash": "dot"},
        )
    for dash, (title, values) in zip(("dash", "dot", "dashdot"), scenarios.items(), strict=False):
        figure.add_scatter(
            x=values.index,
            y=values,
            name=title,
            mode="lines",
            line={"color": target.color, "width": 2, "dash": dash},
            hovertemplate=number,
        )
    bend_notes.mark(figure, notes, base)
    scale = {"ticksuffix": "%"} if target.is_rate else {"tickformat": "~s"}
    if target.dollars:
        scale = {"tickformat": "$~s"}
    # Income and prices are far from zero, so starting there would hide where they are heading.
    far = target.dollars or target.is_average
    layout(figure, rangemode="normal" if far else "tozero", **scale)
    figure.update_xaxes(hoverformat=HOVER_DATES[target.frequency])
    figure.update_layout(margin={"r": 88})
    figure.update_xaxes(range=[(happened if len(happened) else base).index[0], base.index[-1]])
    return figure


def shading(bands: dict[str, pd.DataFrame], chosen: list[str], state: str, target: Target) -> str:
    """Explain the shaded areas of the chart, where there are any."""
    text = ""
    if not bands["Base"].empty:
        text = " The shaded area around it is meant to hold 8 in 10 outcomes."
        if state == ALL_STATES:
            joined = "averages" if target.is_rate or target.is_average else "adds up"
            text += f" For all states it {joined} the ranges of each area."
    if chosen:
        text += " Each scenario has its own shaded range."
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
            compared = f" · {likely.short if likely else 'likelihood not researched'}"
        if case.kind != "base":
            change = against_base(shown.lines[case.label], shown.base, target)
            compared += f" · {change} on average"
        st.markdown(
            f"**{shown.forecast.id} {case.label}** · {KIND_NAMES[case.kind]}{compared}  \n"
            f"**{case.title}.** " + ("" if case.kind == "without" else case.description)
        )
