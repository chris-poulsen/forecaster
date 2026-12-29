"""Choosing which forecast series to see, and marking each one the same way on every page."""

import streamlit as st

from forecaster.targets import TARGETS, Target

KEY = "series"


def _rules() -> str:
    """Give each series its color on its choice and on the edge of its cards."""
    rules = []
    for place, target in enumerate(TARGETS.values(), start=1):
        choice = f".st-key-{KEY} button:nth-of-type({place})"
        rules.append(
            f'{choice} [data-testid="stIconMaterial"] {{color:{target.color}}}\n'
            f'{choice}[aria-pressed="true"] '
            f"{{border-color:{target.color}; border-width:2px; color:inherit}}\n"
            f'[class*="st-key-card_{target.series}"] '
            f"{{background:var(--card); border-left:5px solid {target.color}}}"
        )
    return "\n".join(rules)


STYLE = f"<style>\n{_rules()}\n</style>"


def card(target: Target, name: str):
    """A card edged in the series' color. ``name`` tells apart the cards of one series."""
    return st.container(border=True, key=f"card_{target.series}_{name}")


def label(series: str) -> str:
    target = TARGETS[series]
    return f"{target.icon} {target.name}"


def pick() -> list[Target]:
    """Draw the choice of series and return the chosen ones, always in the same order.

    The choice is kept from page to page.
    """
    st.session_state.setdefault(KEY, list(TARGETS))
    chosen = st.pills(
        "Forecast series", list(TARGETS), selection_mode="multi", format_func=label, key=KEY
    )
    if not chosen:
        st.info("Choose at least one series.")
    return [target for series, target in TARGETS.items() if series in chosen]
