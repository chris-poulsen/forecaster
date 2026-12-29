"""The Forecasts page: saved forecasts by ID, the base case apart from any scenarios.

Each series has its own card and its own scale, because households and percentages cannot share
one. To set them side by side, one chart shows each as its change from the latest figure.
"""

import logging

import pandas as pd
import plotly.graph_objects as go
import series_picker
import streamlit as st

from forecaster import season
from forecaster.forecasts.record import Case, Forecast
from forecaster.targets import ALL_STATES, Target, actual, combine, place, weights

ACTUAL_COLOR = "#8a8f98"
KIND_NAMES = {"base": "Base case", "upside": "Upside (higher)", "downside": "Downside (lower)"}
HISTORY_MONTHS = 36
MOST_SCENARIOS = 2
SIDE_BY_SIDE, TOGETHER = "Each on its own scale", "Together, as % change"


# A saved forecast never changes, so its values can be kept. The list and cases can grow.
@st.cache_data(ttl=600, show_spinner="Loading forecasts")
def read_forecasts(_store) -> list[Forecast]:
    return _store.forecasts()


@st.cache_data(ttl=600, show_spinner=False)
def read_cases(_store, ref: str) -> list[Case]:
    order = {"base": 0, "upside": 1, "downside": 2}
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
        values = values[values["region"] == state]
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
    for dash, (name, values) in zip(("dash", "dot"), scenarios.items(), strict=False):
        figure.add_scatter(
            x=values.index,
            y=values,
            name=name,
            mode="lines",
            line={"color": target.color, "width": 2, "dash": dash},
            hovertemplate=number,
        )
    scale = {"ticksuffix": "%"} if target.is_rate else {"tickformat": "~s"}
    return layout(figure, rangemode="tozero", **scale)


def together(lines: dict[Target, tuple[pd.Series, pd.Series]]) -> go.Figure:
    """Draw each series as its change from the latest figure, so all share one scale.

    ``lines`` holds what happened and the base case of each series.
    """
    figure = go.Figure()
    for target, (happened, base) in lines.items():
        if target.seasonal:
            # The swing through the year would hide the changes being compared.
            swing = season.factors(happened)
            happened, base = (
                values / swing.reindex(values.index.month).to_numpy() for values in (happened, base)
            )
        happened = happened.iloc[-HISTORY_MONTHS:]
        latest = base.iloc[0]
        for values, part, width in ((happened, "what happened", 1.5), (base, "base case", 3.5)):
            figure.add_scatter(
                x=values.index,
                y=values / latest - 1,
                name=f"{target.name}, {part}",
                legendgroup=target.series,
                mode="lines",
                line={"color": target.color, "width": width},
                hovertemplate="%{y:+.1%}",
            )
    figure = layout(figure, tickformat="+.0%", zerolinecolor="rgba(128,128,128,0.6)")
    figure.update_layout(height=420, legend={"y": -0.12, "yanchor": "top", "x": 0})
    figure.update_layout(legend_xanchor="left")
    return figure


def described(forecast: Forecast) -> str:
    return f"{forecast.id}, made {forecast.as_of:%-d %b %Y}, data to {forecast.data_to:%B %Y}"


def history_of(target: Target, state: str, outcomes: pd.DataFrame) -> pd.Series:
    return actual(outcomes, target, state).iloc[-HISTORY_MONTHS:]


def series_card(
    target: Target, state: str, outcomes: pd.DataFrame, store, saved: list[Forecast], span
) -> None:
    """Draw one series: a chosen version, its chart, its cases and a download."""
    with series_picker.card(target, "forecast"):
        st.subheader(series_picker.label(target.series))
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
        scenarios = [case for case in cases if case.kind != "base"]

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
        bands = {
            label: band(stored[label], target, state, outcomes, forecast.data_to)
            for label in chosen
        }
        figure = chart(target, history_of(target, state, outcomes), base, shown, bands)
        figure.update_xaxes(range=span)
        st.plotly_chart(figure, config={"displayModeBar": False}, key=f"chart_{target.series}")
        st.caption(
            "The solid colored line is the base case, the likeliest path. Figures after "
            f"{forecast.data_to:%B %Y} were not known when this forecast was made."
            + (" The shaded areas show each scenario's range." if chosen else "")
        )

        # A block per case rather than a table, so long descriptions read well on a phone.
        for case in cases:
            compared = ""
            if case.kind != "base":
                compared = f" · {against_base(lines[case.label], base, target)} on average"
            st.markdown(
                f"**{forecast.id} {case.label}** · {KIND_NAMES[case.kind]}{compared}  \n"
                f"**{case.title}.** {case.description}"
            )
        if not scenarios:
            st.caption("No scenario is saved yet. See the **Scenarios** page.")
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
                        "kind": "base case" if label == "Base" else "what if",
                        "state": state,
                        "month": values.index.date,
                        "value": values.to_numpy(),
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


def show(state: str, histories: dict[str, pd.DataFrame], store) -> None:
    st.title(place(state))
    st.caption("Saved forecasts, up to two years ahead")
    chosen = series_picker.pick()
    if not chosen:
        return
    try:
        forecasts = read_forecasts(store)
    except Exception:
        logging.exception("Could not load forecasts")
        st.error(
            "The forecasts could not be loaded. The weekly data load creates their tables, "
            "so they may not exist yet."
        )
        return

    ready: dict[Target, list[Forecast]] = {}
    for target in chosen:
        saved = [forecast for forecast in forecasts if forecast.series == target.series]
        if saved and target.series in histories:
            ready[target] = saved
        else:
            st.info(
                f"No forecast of the {target.noun} can be shown yet. The weekly data load saves "
                "one. On local files, run `python -m forecaster.forecasts`."
            )
    if not ready:
        return

    st.warning(
        "Each base case assumes that nothing changes, apart from the usual time-of-year swing "
        "in unemployment. It is a simple starting point, not yet accurate enough to plan with."
    )
    view = SIDE_BY_SIDE
    if len(ready) > 1:
        view = (
            st.segmented_control(
                "View", [SIDE_BY_SIDE, TOGETHER], default=SIDE_BY_SIDE, key="forecast_view"
            )
            or SIDE_BY_SIDE
        )
    latest = {}
    for target, saved in ready.items():
        forecast = saved[-1]
        base = read_values(store, read_cases(store, forecast.ref)[0].ref)
        happened = actual(histories[target.series], target, state)
        latest[target] = (
            happened.iloc[-HISTORY_MONTHS - 72 * target.seasonal :],
            line(base, target, state, histories[target.series], forecast.data_to),
        )
    shown = {t: pair for t, pair in latest.items() if not pair[0].empty and not pair[1].empty}
    if view == TOGETHER and shown:
        with st.container(border=True, key="together_card"):
            st.subheader("Change from the latest figure")
            figure = together(shown)
            first = min(happened.index[-1] for happened, _ in shown.values())
            figure.update_xaxes(
                range=[
                    first - pd.DateOffset(months=HISTORY_MONTHS),
                    max(base.index[-1] for _, base in shown.values()),
                ]
            )
            st.plotly_chart(figure, config={"displayModeBar": False})
            st.caption(
                "Each series is measured against its own latest figure, so 0% is today and +10% "
                "of an unemployment rate of 4% is 4.4%. The usual time-of-year swing is taken "
                "out of the unemployment rate here. Thick lines are base cases. Choose "
                f"{SIDE_BY_SIDE.lower()} to see real values and scenarios."
            )
    else:
        # The same months across every card, so that they can be read against each other.
        span = None
        if len(shown) > 1:
            span = [
                min(happened.iloc[-HISTORY_MONTHS:].index[0] for happened, _ in shown.values()),
                max(base.index[-1] for _, base in shown.values()),
            ]
        for target, saved in ready.items():
            series_card(target, state, histories[target.series], store, saved, span)

    st.caption(
        "Upside means higher than the base case, and downside means lower. Neither word says "
        "whether that is good. Every saved forecast is listed on the **Versions** page."
    )
