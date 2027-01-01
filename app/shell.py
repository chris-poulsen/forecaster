"""The frame around every page: the side menu, the header, the tabs and the shared styles.

Pages draw their own content and use the small pieces here, such as ``row`` and ``badge``, so that
the same thing looks the same everywhere.
"""

import base64
import re
from pathlib import Path
from urllib.parse import urlencode, urlsplit, urlunsplit

import pandas as pd
import streamlit as st

from forecaster.states import STATES
from forecaster.targets import ALL_STATES, TARGETS, Target

STATIC = Path(__file__).with_name("static")
LOGO, ICON = STATIC / "logo.svg", STATIC / "icon.png"
NAME = "your_name"
"""The name a person last signed a decision with, so that they type it once."""
STATE = "state"
WRITTEN = "state_in_address"

# Streamlit has no settings for these. Its own names for parts of the page can change, and no test
# sees the result, so open a few pages in a browser after upgrading it. Check a phone's width too.
STYLE = """
<style>
:root {--card:#ffffff; --line:#e1e5eb; --soft:#eaedf2; --muted:#566070; --ink:#14181f;
  --bar:rgba(255,255,255,0.94); --lift:0 4px 16px rgba(20,24,31,0.10); --rail:5.75rem;
  --gap:max(2rem, calc((100vw - var(--rail) - 80rem) / 2))}
@media (prefers-color-scheme: dark) {:root {--card:#191e27; --line:#2b323e; --soft:#262d39;
  --muted:#a3adbb; --ink:#e6e9ee; --bar:rgba(15,18,24,0.94); --lift:0 4px 18px rgba(0,0,0,0.5)}
  [data-testid^="stBaseButton-primary"], [data-testid^="stBaseButton-primary"] * {color:#14181f}}

/* Streamlit's own top bar is empty here. Keep only the sign that a page is working. */
[data-testid="stHeader"] {height:0; min-height:0; background:none}
/* When hosted, that bar has the owner's buttons, so it gets a strip of its own above the page. */
.stApp:has([data-testid="stToolbarActionButton"]) [data-testid="stHeader"] {height:2.5rem;
  background:var(--card)}
.stApp:has([data-testid="stToolbarActionButton"]) [data-testid="stMain"]
  {border-top:2.5rem solid var(--card)}
[data-testid="stStatusWidget"] {position:fixed; right:1rem; bottom:1rem; z-index:1000}
[data-testid="stElementContainer"]:has(style) {display:none}
.stMainBlockContainer {padding:0 var(--gap) 4rem; max-width:none}
[data-testid="stMain"] {overflow-x:hidden}

/* The side menu: icons with a word under each. */
section[data-testid="stSidebar"] {width:var(--rail) !important; min-width:var(--rail) !important;
  max-width:var(--rail) !important; transform:none !important; margin-left:0 !important;
  background:var(--card); border-right:1px solid var(--line)}
[data-testid="stSidebarHeader"], [data-testid="stSidebarCollapseButton"],
[data-testid="stExpandSidebarButton"] {display:none !important}
[data-testid="stSidebarContent"] {padding:0}
[data-testid="stSidebarUserContent"] {padding:0.9rem 0.5rem 1rem}
section[data-testid="stSidebar"] > div {overflow-x:hidden}
.brand {display:grid; place-items:center; padding-bottom:1.5rem}
.brand img {width:2.6rem; height:2.6rem}
[class*="st-key-area_"] a, [class*="st-key-place_"] a {flex-direction:column; gap:0.2rem;
  align-items:center; justify-content:center; padding:0.55rem 0; min-height:3.6rem;
  border-radius:0.65rem; background:none; transition:background-color .15s}
[class*="st-key-area_"] a > *, [class*="st-key-place_"] a > * {margin:0; flex:none}
[class*="st-key-area_"] a p, [class*="st-key-place_"] a p {font-size:0.75rem !important;
  line-height:1.2; color:var(--muted)}
[class*="st-key-area_"] a [data-testid="stIconMaterial"],
[class*="st-key-place_"] a [data-testid="stIconMaterial"] {font-size:1.4rem; color:var(--muted)}
[class*="st-key-area_"] a:hover, [class*="st-key-area_"][class*="_isopen"] a
  {background:var(--soft)}
[class*="_isopen"][class*="st-key-area_"] a p, [class*="_isopen"][class*="st-key-place_"] a p,
[class*="_isopen"][class*="st-key-area_"] a [data-testid="stIconMaterial"],
[class*="_isopen"][class*="st-key-place_"] a [data-testid="stIconMaterial"] {color:var(--ink)}
[class*="_isopen"][class*="st-key-area_"] a p, [class*="_isopen"][class*="st-key-place_"] a p
  {font-weight:600}
.st-key-places {display:none}

/* The header stays in view. Only the box that Streamlit puts around it can be made to stick. */
[data-testid="stLayoutWrapper"]:has(> .st-key-bar) {position:sticky; top:0; z-index:90;
  width:calc(100% + 2 * var(--gap)); max-width:none; margin:0 calc(-1 * var(--gap)) 0.25rem}
.st-key-bar {padding:0.55rem var(--gap); background:var(--bar); backdrop-filter:blur(8px);
  border-bottom:1px solid var(--line); min-height:3.6rem; justify-content:center}
.st-key-bar h1 {font-size:1.2rem !important; line-height:1.4; font-weight:600; padding:0;
  margin:0; letter-spacing:0}
.st-key-bar [data-testid="stHeading"], .st-key-bar [data-testid="stHeading"] * {margin-block:0;
  padding-block:0}
.st-key-bar [data-testid="stHeadingWithActionElements"] a {display:none}
.st-key-help a p {color:var(--muted)}

/* Tabs inside an area. */
.st-key-tabs, .st-key-more {gap:0.25rem; flex-wrap:wrap}
[class*="st-key-tab_"] a {min-height:2.4rem; padding:0.35rem 0.9rem; border-radius:999px;
  background:none; transition:background-color .15s}
[class*="st-key-tab_"] a:hover {background:var(--soft)}
[class*="st-key-tab_"] a p {color:var(--muted); white-space:nowrap}
[class*="st-key-tab_"][class*="_isopen"] a {background:var(--ink)}
[class*="st-key-tab_"][class*="_isopen"] a p {color:var(--card); font-weight:600}
.st-key-more [class*="st-key-tab_"][class*="_isopen"] a {background:var(--soft)}
.st-key-more [class*="st-key-tab_"][class*="_isopen"] a p {color:var(--ink)}

/* Cards, and rows that open something. The link fills its row, so all of it can be chosen. */
[class*="st-key-"][class*="card"], [data-testid="stMetric"], [class*="st-key-row_"]
  {background:var(--card)}
[class*="st-key-row_"] {position:relative; padding:0.75rem 1rem; border-radius:0.8rem;
  transition:background-color .15s, box-shadow .15s}
[class*="st-key-row_"]:hover, [class*="st-key-tile_"]:hover {box-shadow:var(--lift)}
[class*="st-key-row_"]:hover {background:var(--soft)}
[class*="st-key-row_"][class*="_isopen"] {border-color:var(--ink)}
[class*="st-key-tile_"] {position:relative; transition:box-shadow .15s}
[class*="st-key-row_"] a[data-testid="stPageLink-NavLink"],
[class*="st-key-tile_"] a[data-testid="stPageLink-NavLink"] {position:static; background:none
  !important; padding:0; min-height:0}
[class*="st-key-row_"] [data-testid="stElementContainer"]:has(a[data-testid="stPageLink-NavLink"]),
[class*="st-key-tile_"] [data-testid="stElementContainer"]:has(a[data-testid="stPageLink-NavLink"])
  {position:static}
[class*="st-key-row_"] a[data-testid="stPageLink-NavLink"]::after,
[class*="st-key-tile_"] a[data-testid="stPageLink-NavLink"]::after {content:""; position:absolute;
  inset:0; border-radius:0.8rem; z-index:2}
[class*="st-key-row_"] a p {font-weight:600; white-space:normal; text-align:left}
[class*="st-key-row_"] a:focus-visible::after, [class*="st-key-tile_"] a:focus-visible::after
  {outline:2px solid var(--ink); outline-offset:2px}
[class*="st-key-row_"] [data-testid="stCaptionContainer"] {margin-top:-0.6rem}

/* Forecast steps. */
.st-key-steps {gap:0.5rem; margin:0.25rem 0 0.5rem}
[class*="st-key-step_"] button {width:100%; min-height:2.9rem; justify-content:flex-start;
  border-radius:0.75rem; background:none; border-color:var(--line)}
[class*="st-key-step_"] button:hover {background:var(--soft); border-color:var(--line);
  color:inherit}
[class*="st-key-step_"][class*="_isopen"] button {background:var(--card); border-color:var(--ink);
  font-weight:600}
.headline {font-size:2.6rem; line-height:1.15; font-weight:600; letter-spacing:-0.02em}
.versus {font-size:1.1rem; margin-left:0.8rem; white-space:nowrap}
.over, .under {color:var(--muted)}
.under {margin-top:0.25rem}
@media (min-width: 1000px) {
  [data-testid="stColumn"]:has(> [data-testid="stVerticalBlock"] > [data-testid="stLayoutWrapper"]
    > .st-key-stay_card) {position:sticky; top:4.6rem; align-self:flex-start}
}
.contents a {display:block; padding:0.3rem 0.6rem; border-radius:0.5rem; font-size:0.9rem;
  color:var(--muted) !important; text-decoration:none !important; line-height:1.35}
.contents a:hover {background:var(--soft); color:var(--ink) !important}
@media (min-width: 1000px) {
  [data-testid="stColumn"]:has(.contents) {position:sticky; top:4.6rem; align-self:flex-start}
}
h2, h3, h4 {scroll-margin-top:5rem; text-wrap:balance}

@media (max-width: 767px) {
  :root {--rail:0rem; --gap:1rem}
  section[data-testid="stSidebar"] {display:none !important}
  .stMainBlockContainer {padding-bottom:6.5rem}
  .st-key-places {display:flex; position:fixed; left:0; right:0; bottom:0; z-index:95;
    width:auto !important; gap:0;
    padding:0.25rem 0.5rem calc(0.25rem + env(safe-area-inset-bottom));
    background:var(--bar); border-top:1px solid var(--line); backdrop-filter:blur(8px)}
  [class*="st-key-place_"] {flex:1 1 0 !important; min-width:0 !important; width:auto !important}
  .st-key-places [data-testid="stLayoutWrapper"] {flex:1 1 0; min-width:0}
  [data-testid="stStatusWidget"] {bottom:5rem}
  .st-key-tabs {flex-wrap:nowrap; overflow-x:auto; scrollbar-width:none}
  .st-key-steps {flex-wrap:nowrap; overflow-x:auto; scrollbar-width:none}
  .headline {font-size:2.1rem}
  .versus {display:block; margin-left:0; white-space:normal}
  .st-key-help p, .st-key-start_tour p {display:none}
  .st-key-bar > * {min-width:0}
  .st-key-bar > [data-testid="stLayoutWrapper"]:first-child {flex:1 1 100%}
  .st-key-bar > .st-key-range {order:5; flex:1 1 100%}
  .st-key-bar > .st-key-state {flex:0 0 9rem !important}
  .st-key-state > * {width:9rem !important}
  .st-key-help a {padding:0.25rem}
  .st-key-bar {gap:0.5rem}
  .st-key-start_tour button {padding:0.25rem; min-width:2rem; border:0; background:none}
  .st-key-places > * {flex:1 1 0; min-width:0; width:auto}
  [class*="st-key-row_"] {flex-wrap:wrap; row-gap:0.5rem}
  [class*="st-key-row_"] > [data-testid="stLayoutWrapper"]:first-child {flex:1 1 100%}
  [class*="st-key-tile_"] a p {white-space:normal; text-align:left; line-height:1.3}
  .st-key-pairs [data-testid="stMetricValue"] {font-size:1.3rem}
  .st-key-pairs [data-testid="stHorizontalBlock"] {flex-wrap:wrap}
  .st-key-pairs [data-testid="stColumn"] {flex:1 1 calc(50% - 0.5rem) !important;
    min-width:calc(50% - 0.5rem) !important}
}
@media (prefers-reduced-motion: reduce) {* {transition:none !important}}
</style>
"""

TONES = {
    "wait": "orange",
    "good": "green",
    "off": "gray",
    "low": "red",
    "medium": "orange",
    "high": "green",
}
# How each status starts, so that a page need not choose a color.
STARTS = (
    (("Waiting", "Changed", "Needs", "Approved, but", "In the main forecast, "), "wait"),
    (("Approved", "In the main forecast", "Planning"), "good"),
)


def brand() -> None:
    drawing = base64.b64encode(LOGO.read_bytes()).decode()
    st.markdown(
        '<div class="brand"><img alt="Forecaster" '
        f'src="data:image/svg+xml;base64,{drawing}"></div>',
        unsafe_allow_html=True,
    )


def tone(status: str) -> str:
    return next((kind for starts, kind in STARTS if status.startswith(starts)), "off")


def badge(text: str, kind: str | None = None, help: str | None = None) -> None:
    """Draw a small label. Its color follows from the words unless ``kind`` says otherwise."""
    st.badge(text, color=TONES[kind or tone(text)], help=help)


def slug(text: str) -> str:
    return re.sub(r"\W+", "_", text).strip("_").lower()


def keyed(kind: str, name: str, on: bool) -> str:
    """Return a key that the styles read. ``_isopen`` marks the one that is open."""
    return f"{kind}_{slug(name)}{'_isopen' if on else ''}"


def row(
    name: str,
    page,
    title: str,
    detail: str = "",
    *,
    icon: str | None = None,
    label: tuple[str, str | None] | None = None,
    params: dict[str, str] | None = None,
    on: bool = False,
) -> None:
    """Draw a row that opens ``page``. ``label`` is a badge's words and kind."""
    with st.container(
        key=keyed("row", name, on), border=True, horizontal=True, vertical_alignment="center"
    ):
        with st.container():
            st.page_link(page, label=title, icon=icon, query_params=params)
            if detail:
                st.caption(detail)
        if label:
            badge(*label)


def reviewer(place, key: str) -> None:
    """Ask who is deciding, and offer the name they gave last time."""
    if key not in st.session_state:
        st.session_state[key] = st.session_state.get(NAME, "")
    place.text_input("Your name", key=key, max_chars=60)


def remember(name: str) -> None:
    st.session_state[NAME] = name


def sync_state() -> None:
    """Keep the chosen state in the address, so that a link or a reload keeps it."""
    known = {ALL_STATES, *STATES}
    named = st.query_params.get(STATE)
    # An address that this visit did not write comes from a link, so it wins.
    if named in known and named != st.session_state.get(WRITTEN):
        st.session_state[STATE] = named
    state = st.session_state[STATE]
    if state == ALL_STATES:
        if STATE in st.query_params:
            del st.query_params[STATE]
    elif named != state:
        st.query_params[STATE] = state
    st.session_state[WRITTEN] = state


def address() -> str:
    """Return this page's address with what is chosen on it, or nothing where it is unknown."""
    try:
        parts = urlsplit(st.context.url or "")
    except Exception:
        return ""
    if not parts.netloc:
        return ""
    query = urlencode({name: st.query_params[name] for name in st.query_params})
    return urlunsplit((parts.scheme, parts.netloc, parts.path, query, ""))


def in_words(target: Target, value: float) -> str:
    """Write a figure to be read at a glance, such as 19.4 million."""
    if target.is_rate or target.dollars or target.is_average or abs(value) < 1e6:
        return target.format(value) if target.dollars else _plain(target, value)
    size, name = (1e9, "billion") if abs(value) >= 1e9 else (1e6, "million")
    return f"{value / size:.1f} {name}"


def _plain(target: Target, value: float) -> str:
    if target.is_average:
        return target.format(value)
    return target.approximately(value)


def moved(target: Target, value: float, before: float) -> str:
    """Say how far ``value`` is from ``before``, in points for a rate and in percent otherwise."""
    if target.is_rate:
        change, text = value - before, f"{abs(value - before):.1f} points"
    else:
        change = value / before - 1 if before else 0.0
        text = f"{abs(change):.1%}"
    if text in ("0.0%", "0.0 points"):
        return "the same as"
    return f"{text} {'higher' if change > 0 else 'lower'} than"


def headline(over: str, figure: str, versus: str = "", under: str = "") -> None:
    """Draw the number a page is about. The words are ours, never a visitor's."""
    st.markdown(
        f'<div class="over">{over}</div><div><span class="headline">{figure}</span> '
        f'<span class="versus">{versus}</span></div><div class="under">{under}</div>',
        unsafe_allow_html=True,
    )


def year_on_year(series: pd.Series, target: Target) -> str | None:
    """Return the change over the last year, or nothing without a figure to compare with."""
    if series.empty:
        return None
    earlier = series.get(series.index[-1] - target.year)
    if not earlier:
        return None
    if target.is_rate:
        return f"{series.iloc[-1] - earlier:+.1f} points in a year"
    return f"{series.iloc[-1] / earlier - 1:+.1%} in a year"


def series_styles() -> str:
    """Give each series' icon its color wherever a card about it is drawn."""
    rules = "\n".join(
        f'[class*="{target.series}"][class*="st-key-"] h3 span[role="img"], '
        f'[class*="st-key-tile_home_{target.series}"] a [data-testid="stIconMaterial"], '
        f'[class*="st-key-heading_{target.series}"] h1 span[role="img"] '
        f"{{color:{target.color}}}"
        # A longer id can contain a shorter one, so it comes later and wins.
        for target in sorted(TARGETS.values(), key=lambda target: len(target.series))
    )
    return f"<style>\n{rules}\n</style>"
