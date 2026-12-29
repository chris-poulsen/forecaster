"""How each forecast series is marked, the same way on every page."""

import streamlit as st

from forecaster.targets import TARGETS, Target


def _rules() -> str:
    """Give each series its color on the edge of its cards."""
    return "\n".join(
        f'[class*="st-key-card_{target.series}"] '
        f"{{background:var(--card); border-left:5px solid {target.color}}}"
        for target in TARGETS.values()
    )


STYLE = f"<style>\n{_rules()}\n</style>"


def card(target: Target, name: str, height: str = "content"):
    """A card edged in the series' color. ``name`` tells apart the cards of one series."""
    return st.container(border=True, height=height, key=f"card_{target.series}_{name}")


def label(series: str) -> str:
    target = TARGETS[series]
    return f"{target.icon} {target.name}"
