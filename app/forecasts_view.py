"""The Forecast part of a forecast's page: its base case, apart from any scenarios.

Compare and Scenarios also use the readers and charts here.
"""

import pandas as pd
import plotly.graph_objects as go
import series_look
import streamlit as st

from forecaster.forecasts.record import Case, Forecast
from forecaster.scenarios import load_all
from forecaster.series import CATALOGUE
from forecaster.targets import ALL_STATES, TARGETS, Target, actual, combine, weights

ACTUAL_COLOR = "#8a8f98"
KIND_NAMES = {
    "base": "Base case",
    "without": "Base case before assumptions",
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
        return f"{(values - base).mean():+.1f} points against base"
    return f"{values.sum() / base.sum() - 1:+.1%} against base"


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
        legend={"orientation": "h", "y": 1.14, "x": 1, "xanchor": "right"},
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
) -> go.Figure:
    """Draw what happened in gray, and the forecast in the series' color.

    The base case is the only solid forecast line. ``bands`` holds the low and high estimates of
    the scenarios that have them.
    """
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
        name="Base case",
        mode="lines",
        line={"color": target.color, "width": 3},
        hovertemplate=number,
    )
    for dash, (name, values) in zip(("dash", "dot", "dashdot"), scenarios.items(), strict=False):
        figure.add_scatter(
            x=values.index,
            y=values,
            name=name,
            mode="lines",
            line={"color": target.color, "width": 2, "dash": dash},
            hovertemplate=number,
        )
    scale = {"ticksuffix": "%"} if target.is_rate else {"tickformat": "~s"}
    if target.dollars:
        scale = {"tickformat": "$~s"}
    # Income and prices are far from zero, so starting there would hide where they are heading.
    far = target.dollars or target.is_average
    layout(figure, rangemode="normal" if far else "tozero", **scale)
    figure.update_xaxes(hoverformat=HOVER_DATES[target.frequency])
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


def has_suggestions(target: Target) -> bool:
    return any(scenario.series == target.series for scenario in load_all())


def show(state: str, target: Target, outcomes: pd.DataFrame, store, saved: list[Forecast]) -> None:
    """Draw a chosen version, its chart, its cases and a download."""
    st.warning(
        "The base case comes from a simple method, picked by testing it on past figures. It is a "
        "starting point, not yet accurate enough to plan with."
    )
    with series_look.card(target, "forecast"):
        by_number = {forecast.number: forecast for forecast in reversed(saved)}
        number = st.selectbox(
            "Version",
            list(by_number),
            format_func=lambda n: described(by_number[n]),
            key=f"version_of_{target.series}",
        )
        forecast = by_number[number]
        cases = read_cases(store, forecast.ref)
        stored = {case.label: read_values(store, case.ref) for case in cases}
        lines = {
            label: line(values, target, state, outcomes, forecast.data_to)
            for label, values in stored.items()
        }
        base = lines["Base"]
        if base.empty:
            st.info("This forecast has no figures for this state.")
            return
        scenarios = [case for case in cases if case.kind not in ("base", "without")]

        st.markdown(f"**{forecast.id} Base: {cases[0].title}**")
        chosen = []
        if scenarios:
            names = {case.label: f"What if {case.label}: {case.title}" for case in scenarios}
            chosen = st.multiselect(
                "Compare with a scenario",
                list(names),
                format_func=names.get,
                max_selections=MOST_SCENARIOS,
                key=f"scenarios_{forecast.number}",
            )
        shown = {f"What if {label}": lines[label] for label in chosen}
        if WITHOUT in lines:
            shown = {WITHOUT: lines[WITHOUT]} | shown
        bands = {
            label: band(stored[label], target, state, outcomes, forecast.data_to)
            for label in ["Base", *chosen]
        }
        figure = chart(target, history_of(target, state, outcomes), base, shown, bands)
        st.plotly_chart(figure, config={"displayModeBar": False}, key=f"chart_{target.series}")
        st.caption(
            "The solid colored line is the base case, the likeliest path. Figures after "
            f"{target.period(forecast.data_to)} were not known when this forecast was made."
            + shading(bands, chosen, state, target)
            + (
                " It includes the assumptions people approved, and the dashed line leaves them out."
                if WITHOUT in lines
                else ""
            )
        )

        # A block per case rather than a table, so long descriptions read well on a phone.
        for case in cases:
            compared = ""
            if case.kind != "base":
                compared = f" · {against_base(lines[case.label], base, target)} on average"
            st.markdown(
                f"**{forecast.id} {case.label}** · {KIND_NAMES[case.kind]}{compared}  \n"
                f"**{case.title}.** " + ("" if case.kind == "without" else case.description)
            )
        if not scenarios and has_suggestions(target):
            st.caption("No scenario is saved yet. Choose **Scenarios** above to see suggestions.")
        limits = {
            label: band(values, target, state, outcomes, forecast.data_to)
            for label, values in stored.items()
        }
        st.download_button(
            "Download these figures",
            pd.concat(
                pd.DataFrame(
                    {
                        "id": f"{forecast.id} {label}",
                        "series": target.series,
                        "kind": {"Base": "base case", WITHOUT: "without assumptions"}.get(
                            label, "what if"
                        ),
                        "state": state,
                        target.frequency: values.index.date,
                        "value": values.to_numpy(),
                        "unit": CATALOGUE[target.series].unit,
                        "low": limits[label]["low"].reindex(values.index).to_numpy(),
                        "high": limits[label]["high"].reindex(values.index).to_numpy(),
                    }
                )
                for label, values in lines.items()
            ).to_csv(index=False),
            file_name=f"{forecast.id}-{state}.csv",
            mime="text/csv",
            key=f"download_{target.series}",
        )
        st.caption(f"{forecast.id}: {forecast.description} Run by {forecast.run_by}.")

    st.caption(
        "Upside means higher than the base case, and downside means lower. Neither word says "
        "whether that is good."
    )
