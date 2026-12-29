"""The Track record page: how past forecasts compared with what happened.

Each series has a tab of its own. It draws the files written by ``app/export_backtest.py``.
It does not forecast the future.
"""

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import series_picker
import streamlit as st

from forecaster.targets import ALL_STATES, SNAP, Target, place

DATA = Path(__file__).with_name("backtest")
EVERY_STATE = "all"

# Method column in the files, and its name on screen.
SIMPLE = {
    "unchanged": "No change",
    "same season": "No change but the season",
    "baseline": "Seasonal baseline",
}
MODELS = {
    "with income": "Model with income",
    "with claims": "Model with claims",
    "with both": "Model with both",
    "past growth": "Model with past growth",
}
NAMES = SIMPLE | MODELS
EXPLAINED = (
    "**No change** repeats the latest known number. **No change but the season**, where shown, "
    "also adds back the usual swing of each month. **Seasonal baseline** takes the same months a "
    "year earlier, scaled to the recent level. Each **model** corrects the baseline using past "
    "growth and any other figures named."
)
# Chosen to stay apart for color-blind readers, on light and dark cards.
MODEL_COLOR, BASELINE_COLOR, UNCHANGED_COLOR = "#2a78d6", "#d9581a", "#1baf7a"
ACTUAL_COLOR = "#8a8f98"
COLORS = {
    "unchanged": UNCHANGED_COLOR,
    "baseline": BASELINE_COLOR,
    "same season": "#8a63d2",
}
GRID = "rgba(128,128,128,0.18)"

# Column in stories.csv, and its name on screen.
STORY_COLUMNS = {
    "unchanged": "No change",
    "no change and stories": "No change, with stories",
    "past growth": "Past growth",
    "past growth and stories": "Past growth, with stories",
}


@st.cache_data
def load(folder: Path, modified: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return the errors and forecast paths. ``modified`` reloads them when they change."""
    errors = pd.read_csv(folder / "errors.csv", dtype={"span": str})
    paths = pd.read_csv(folder / "paths.csv", parse_dates=["as_of", "month"])
    return errors, paths


def pivot(errors: pd.DataFrame, kind: str) -> pd.DataFrame:
    """Return errors with a row per period or year, in file order, and a column per method."""
    rows = errors[errors["kind"] == kind]
    table = rows.pivot(index="span", columns="method", values="error")
    return table.reindex(rows["span"].unique())[[m for m in NAMES if m in table]]


def verdict(overall: pd.Series, first_year: int) -> str:
    """Say in one sentence which method had the lowest error, and by how much."""
    best = overall.idxmin()
    if best in ("unchanged", "same season"):
        season = " but the season" if best == "same season" else ""
        return (
            f"Over all years since {first_year}, no method beat assuming that nothing changes"
            f"{season}, which was off by {overall[best]:.1%} on average."
        )
    return (
        f"Over all years since {first_year}, {NAMES[best].lower()} had the lowest average error, "
        f"{overall[best]:.1%}, against {overall['unchanged']:.1%} for assuming that nothing "
        "changes."
    )


def stories_card() -> None:
    """Show the test of forecasts with and without stories, over every state together."""
    errors = pd.read_csv(DATA / "stories.csv", index_col="span")
    since = errors.loc["2021 on"]
    with st.container(border=True, key="stories_card"):
        st.subheader("Did stories help?")
        st.markdown(
            "**Not so far.** For forecasts made since 2021, adding the four stories raised the "
            f"error of the past growth model from {since['past growth']:.1%} to "
            f"{since['past growth and stories']:.1%}. Assuming that nothing changes was off by "
            f"{since['unchanged']:.1%}."
        )
        table = errors[list(STORY_COLUMNS)].rename(columns=STORY_COLUMNS)
        table = table.rename(index={"2021 on": "All since 2021"})
        table.index.name = "Forecasts made"
        st.dataframe(table.style.format("{:.1%}"))
        st.caption(
            "Average error over all states. A story such as COVID-19 brought one sudden rise, and "
            "the model wrongly expected it to repeat. The stories were chosen in December 2026, "
            "knowing how they turned out."
        )


def layout(figure: go.Figure, **axes) -> go.Figure:
    figure.update_layout(
        height=340,
        margin={"l": 0, "r": 0, "t": 8, "b": 0},
        hovermode="x unified",
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        legend={"orientation": "h", "y": 1.14, "x": 1, "xanchor": "right"},
        **axes,
    )
    return figure


def paths_chart(paths: pd.DataFrame, model: str) -> go.Figure:
    """Draw what happened, with each six-month forecast as a short line leaving it."""
    actual = paths.drop_duplicates("month").sort_values("month")
    figure = go.Figure(
        go.Scatter(
            x=actual["month"],
            y=actual["actual"],
            name="What happened",
            mode="lines",
            line={"color": ACTUAL_COLOR, "width": 3},
            hovertemplate="%{y:,.0f}",
        )
    )
    # A gap after each forecast keeps separate forecasts from being joined.
    months, values = [], []
    for _, path in paths.groupby("as_of"):
        months += [*path["month"], None]
        values += [*path[model], None]
    figure.add_scatter(
        x=months,
        y=values,
        name=f"{NAMES[model]} forecasts",
        mode="lines",
        line={"color": COLORS.get(model, MODEL_COLOR), "width": 2},
        hovertemplate="%{y:,.0f}",
    )
    return layout(
        figure,
        yaxis={"gridcolor": GRID, "tickformat": "~s"},
        xaxis={"showgrid": False, "hoverformat": "%b %Y"},
    )


def years_chart(years: pd.DataFrame, methods: list[str]) -> go.Figure:
    figure = go.Figure()
    for method in methods:
        figure.add_scatter(
            x=years.index.astype(int),
            y=years[method],
            name=NAMES[method],
            mode="lines+markers",
            line={"color": COLORS.get(method, MODEL_COLOR), "width": 2},
            marker={"size": 8},
            hovertemplate="%{y:.1%}",
        )
    return layout(
        figure,
        yaxis={"rangemode": "tozero", "gridcolor": GRID, "tickformat": ".0%"},
        xaxis={"showgrid": False},
    )


def folder(target: Target) -> Path:
    """SNAP's files are at the top, and each other series has a folder of its own."""
    return DATA if target is SNAP else DATA / target.series


def show(state: str) -> None:
    st.title(place(state))
    st.caption("Testing forecasts on past data, up to six months ahead")
    chosen = series_picker.pick()
    if not chosen:
        return
    if len(chosen) == 1:
        show_series(state, chosen[0])
        return
    tabs = st.tabs([series_picker.label(target.series) for target in chosen])
    for tab, target in zip(tabs, chosen, strict=True):
        with tab:
            show_series(state, target)


def show_series(state: str, target: Target) -> None:
    region = EVERY_STATE if state == ALL_STATES else state
    files = [folder(target) / "errors.csv", folder(target) / "paths.csv"]
    if not all(file.exists() for file in files):
        st.info(f"The {target.noun} forecasts have not been tested on past data yet.")
        return
    errors, paths = load(folder(target), max(file.stat().st_mtime for file in files))
    errors = errors[errors["region"] == region]
    paths = paths[paths["region"] == region]
    if errors.empty or paths.empty:
        st.info("There are no test results for this state.")
        return

    st.warning(
        "These are tests of forecasts on months that have already happened, not predictions. "
        "No method is accurate enough to plan with yet."
    )
    periods = pivot(errors, "period")
    overall = periods.loc["All"]
    first_year = int(pivot(errors, "year").index[0])
    st.markdown(f"**{verdict(overall, first_year)}**")

    with series_picker.card(target, "errors"):
        st.subheader("Average error")
        st.caption("How far off the forecasts were, in percent. Lower is better.")
        table = periods.rename(columns=NAMES).rename(index={"All": "All years"})
        table.index.name = "Forecasts made"
        # A see-through shade reads in both color modes.
        st.dataframe(
            table.style.format("{:.1%}").highlight_min(
                axis=1, props="background-color: rgba(42,120,214,0.28)"
            )
        )
        st.caption(f"The lowest error in each row is shaded. {EXPLAINED}")

    methods = list(periods.columns)
    first = "same season" if target.seasonal else "with income"
    model = st.selectbox(
        "Method to chart",
        methods,
        index=methods.index(first),
        format_func=NAMES.get,
        key=f"method_{target.series}",
    )

    with series_picker.card(target, "paths"):
        st.subheader("Forecasts against what happened")
        figure = paths_chart(paths, model)
        if target.is_rate:
            figure.update_traces(hovertemplate="%{y:.1f}%")
            figure.update_yaxes(tickformat=None, ticksuffix="%")
        st.plotly_chart(figure, config={"displayModeBar": False}, key=f"paths_{target.series}")
        combined = "averaged by labor force" if target.is_rate else "summed"
        total = f" All states are {combined}." if region == EVERY_STATE else ""
        st.caption(
            "Each short line is one forecast, made every January and July for the six months "
            f"from then.{total}"
        )

    with series_picker.card(target, "years"):
        st.subheader("Error by year")
        shown = list(dict.fromkeys([model, *(m for m in SIMPLE if m in methods)]))
        st.plotly_chart(
            years_chart(pivot(errors, "year"), shown),
            config={"displayModeBar": False},
            key=f"years_{target.series}",
        )
        st.caption("By the year the forecast was made. The latest year is not complete.")

    if target is SNAP:
        stories_card()

    st.caption(
        f"Tested on data up to {paths['month'].max():%B %Y}. It uses the latest revised figures, "
        "so live forecasts would likely do somewhat worse. These results are saved with the app "
        "and do not update with the weekly data load."
    )
    if target.is_rate:
        retrieved = folder(target) / "retrieved.txt"
        date = f" Retrieved {retrieved.read_text().strip()}." if retrieved.exists() else ""
        st.caption(target.source_note + date)
