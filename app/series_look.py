"""How each forecast series is marked, the same way on every page."""

import streamlit as st

from forecaster.targets import TARGETS, Target


def card(target: Target, name: str, height: str = "content"):
    """A card about one series. ``name`` tells apart the cards of one series."""
    return st.container(border=True, height=height, key=f"card_{target.series}_{name}")


def label(series: str) -> str:
    target = TARGETS[series]
    return f"{target.icon} {target.name}"
