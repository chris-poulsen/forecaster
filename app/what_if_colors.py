"""A color for each what-if, so that several can share a chart and keep their color everywhere."""

import streamlit as st

from forecaster import scenarios
from forecaster.targets import Target

MOST = 5
"""The most what-ifs a forecast can have. More lines than this are hard to tell apart."""

# Every pair was checked on the light and dark cards, for color-blind readers too.
COLORS = ("#f9601f", "#5aa26b", "#c92970", "#2a78d6", "#945f0e", "#bf7fb9")
DASHES = ("dash", "dot", "dashdot", "longdash", "longdashdot")


def _apart(one: str, other: str) -> int:
    return sum(abs(int(one[i : i + 2], 16) - int(other[i : i + 2], 16)) for i in (1, 3, 5))


def free(target: Target) -> list[str]:
    """Return the colors left once the one most like the main forecast's is taken out."""
    taken = min(COLORS, key=lambda color: _apart(color, target.color))
    return [color for color in COLORS if color != taken]


def of(target: Target) -> dict[str, str]:
    """Return the color of each scenario. Newer ones come last, so that none changes color."""
    found = [one for one in scenarios.load_all() if one.series == target.series]
    found.sort(key=lambda one: (one.drafted, one.id))
    return dict(zip((one.id for one in found), free(target), strict=False))


def for_cases(target: Target, cases: list) -> dict[str, str]:
    """Return the color of each saved what-if. A second one of the same event takes a spare."""
    known = of(target)
    titles = {one.title: known.get(one.id) for one in scenarios.load_all()}
    spare = [color for color in free(target) if color not in known.values()]
    used, found = set(), {}
    for case in cases:
        color = titles.get(case.title)
        if color is None or color in used:
            left = [one for one in [*spare, *free(target)] if one not in used]
            color = left[0] if left else target.color
        used.add(color)
        found[case.label] = color
    return found


def style_choices(key: str, colors: list[str]) -> None:
    """Put each choice's color beside its name in the radio list called ``key``."""
    rules = "\n".join(
        f'.st-key-{key} [role="radiogroup"] > div:nth-of-type({place}) '
        f'[data-testid="stMarkdownContainer"] p::before '
        f'{{content:""; display:inline-block; width:0.7rem; height:0.7rem; margin-right:0.45rem; '
        f"border-radius:50%; background:{color}}}"
        for place, color in enumerate(colors, 1)
    )
    st.html(f"<style>\n{rules}\n</style>")
