"""The guided tour: its stops, its card and the button that starts it.

``STOPS`` is the only list to edit. ``python app/export_tour.py`` writes it to ``docs/tour.md`` for
those who cannot open the app, and ``tests/test_tour.py`` checks that every stop still finds what it
points at. A stop must never ask a visitor to save, approve or plan anything, or to ask Claude:
the live app is open to anyone, keeps approvals for good and pays for each question.
"""

from dataclasses import dataclass, field

import streamlit as st

PARAMETER = "tour"
"""In the address, names the stop that is open."""
_AT, _GO = "tour_at", "tour_go"


@dataclass(frozen=True)
class Stop:
    name: str
    """Used in links, so keep it when stops are reordered."""
    page: str
    """The page's address, as in the menu."""
    outline: str
    """The ``key`` of the container to outline."""
    title: str
    text: str
    code: str
    """The file that draws what is outlined."""
    try_it: str = ""
    control: str = ""
    """The ``key`` of the control that ``try_it`` names."""
    params: dict[str, str] = field(default_factory=dict)


SNAP_FORECAST = {"series": "snap_households"}

STOPS = (
    Stop(
        "home",
        "home",
        "pairs",
        "Where things stand today",
        "This page shows the latest figures, the decisions waiting for a person and the events "
        "coming up. The menu follows the work. **Learn** covers the past, **Research** covers "
        "open questions and **Forecast** looks ahead.",
        "app/home_view.py",
        try_it="Choose a state at the top to see its figures.",
        control="state",
    ),
    Stop(
        "stories",
        "stories",
        "story_card",
        "Major events beside SNAP households",
        "The line shows households receiving SNAP, a food assistance program. Each bar is a "
        "major event, such as COVID-19, and is darker when more serious. AI drafted these "
        "timelines. No forecast uses them, because a first test found they did not help.",
        "app/stories_view.py",
        try_it="Pick an event in **Read about one event**, below the chart.",
        control="story_shown",
    ),
    Stop(
        "compare",
        "compare",
        "compare_charts",
        "Compare public figures",
        "These charts show figures from different public sources over the same dates. Lines that "
        "move together do not prove that one causes the other.",
        "app/compare_view.py",
        try_it="Choose **Together, as % change** to see the figures on one chart.",
        control="compare_view",
    ),
    Stop(
        "checks",
        "event-checks",
        "event_checks_card",
        "Does an event really change the figures?",
        "We test whether each kind of event really moves each figure. A pairing of the two must "
        "pass every check to count. Most tested pairings fail, and the grid shows those too.",
        "app/checks_view.py",
        try_it="Choose a cell in the grid to see the test results.",
        control="checks_grid",
    ),
    Stop(
        "research",
        "assumptions",
        "question_card",
        "AI researches, and a person decides",
        "This page lists open questions behind the forecasts, with the least certain first. Each "
        "answer shows and quotes its sources. The research changes no forecast until a person "
        "approves it.",
        "app/assumptions_view.py",
        try_it="Choose another question from the list.",
    ),
    Stop(
        "forecast",
        "forecast",
        "stay_card",
        "The main forecast and its range",
        "The chart shows where SNAP households are heading if nothing new happens. The shaded "
        "area shows how far the real figure could differ. The app keeps every saved version of a "
        "forecast.",
        "app/workflow_view.py",
        try_it="Open **Track record**, above the chart, to see how far off past forecasts were.",
        control="go_track-record",
        params=SNAP_FORECAST,
    ),
    Stop(
        "what-ifs",
        "forecast",
        "stay_card",
        "What if something big happens?",
        "Each dashed or dotted line shows the forecast if one major event happens. The label on "
        "the line gives the chance of that event. AI suggested the events. Past figures or a "
        "published estimate set the size of each effect.",
        "app/scenarios_view.py",
        try_it="Pick another what-if from the list, or change its **Strength**.",
        control="scenario_of_snap_households",
        params=SNAP_FORECAST | {"step": "what-ifs"},
    ),
    Stop(
        "own-numbers",
        "own-numbers",
        "own_numbers",
        "Forecast your own numbers",
        "An organization can forecast something it counts, such as meals served. The app does "
        "not store the uploaded file.",
        "app/upload_view.py",
        try_it="Press **Try a made-up example**. The example figures are invented.",
        control="own_try",
    ),
    Stop(
        "under-the-hood",
        "how-it-works",
        "under_the_hood",
        "Under the hood",
        "A weekly job downloads public figures and stores them in a database. Tested methods "
        "then make the forecasts. Automated tests check every change to the code.",
        "app/how_it_works.py",
        try_it="Open the technical documentation from the links below the diagram.",
    ),
)

SKIPPED = {
    "overview": "Compare and Event timelines show the same figures with more to see.",
    "events": "A long table. Event timelines shows events in a more visual way.",
    "series-links": "None of the links helped, and the events page already shows how we test.",
    "library": "A list for finding a series, reached from Compare.",
    "story-reviews": "Its actions save approvals.",
    "suggestions": "Its actions save approvals.",
    "forecasts": "The tour opens one forecast directly.",
    "map": "Compare already introduces the public figures. The map shows them by place.",
}
"""The pages that the tour leaves out, and why. A new page needs a stop or an entry here."""

BY_NAME = {stop.name: stop for stop in STOPS}

STYLE = """
<style>
.st-key-{outline} {{outline:3px solid #d9581a; outline-offset:4px; border-radius:.8rem;
  scroll-margin-top:5rem}}
.st-key-tour_card {{position:fixed; right:1.25rem; bottom:1.25rem; width:23rem !important;
  max-height:70vh; overflow-y:auto; z-index:200; background:var(--card);
  box-shadow:0 8px 32px rgba(0,0,0,.28)}}
.stMainBlockContainer {{padding-bottom:22rem}}
@media (max-width:767px) {{.st-key-tour_card {{left:.5rem; right:.5rem; bottom:4.6rem;
  width:auto !important; max-height:42vh; gap:.4rem; padding:.7rem .85rem}}
  .st-key-tour_card p {{font-size:.85rem; line-height:1.4}}
  .st-key-{outline} {{scroll-margin-top:8rem}}}}
</style>
"""

# Streamlit keeps the scroll position between pages, so each stop brings its own part into view.
# The part may be drawn a moment after this runs.
SCROLL = """
<script>
(() => {{
  let tries = 0;
  const look = () => {{
    const found = document.querySelector(".st-key-{outline}");
    if (found) setTimeout(() => found.scrollIntoView({{block: "start"}}), 400);
    else if (tries++ < 150) setTimeout(look, 100);
  }};
  look();
}})(); // {name}
</script>
"""


def running() -> bool:
    return st.session_state.get(_AT) in BY_NAME or st.query_params.get(PARAMETER) in BY_NAME


def go(name: str) -> None:
    """Ask for a stop. ``follow`` opens it on the run that comes after."""
    st.session_state[_GO] = name


def end() -> None:
    st.session_state.pop(_AT, None)
    st.session_state.pop("tour_scrolled", None)
    st.query_params.pop(PARAMETER, None)


def follow(links: dict) -> None:
    """Open the stop that was asked for. Call before the page is drawn."""
    stop = BY_NAME.get(st.session_state.pop(_GO, None))
    if stop:
        st.session_state[_AT] = stop.name
        st.session_state.pop("tour_scrolled", None)
        st.switch_page(links[stop.page], query_params=stop.params | {PARAMETER: stop.name})


def button(label: str = "Take a tour", key: str = "tour_start", **options) -> None:
    st.button(label, key=key, icon=":material/tour:", on_click=go, args=(STOPS[0].name,), **options)


def show(page: str) -> None:
    """Draw the card of the open stop, if a tour is running. Call after the page is drawn."""
    named = st.query_params.get(PARAMETER)
    if named in BY_NAME:
        st.session_state[_AT] = named
    stop = BY_NAME.get(st.session_state.get(_AT))
    if not stop:
        return
    here = page == stop.page
    if here and named != stop.name:
        st.query_params[PARAMETER] = stop.name
    number = STOPS.index(stop)
    st.html(STYLE.format(outline=stop.outline))
    with st.container(border=True, key="tour_card"):
        st.caption(f"Tour · stop {number + 1} of {len(STOPS)}")
        st.markdown(f"**{stop.title}**")
        if here:
            st.markdown(stop.text)
            if stop.try_it:
                st.markdown(f"Try it: {stop.try_it}")
        else:
            st.markdown("You left the tour's page. Look around, then come back.")
        with st.container(horizontal=True, horizontal_alignment="distribute"):
            if not here:
                st.button("Back to the tour", key="tour_return", on_click=go, args=(stop.name,))
            elif number:
                st.button("Back", key="tour_back", on_click=go, args=(STOPS[number - 1].name,))
            st.button("End tour", key="tour_end", type="tertiary", on_click=end)
            if here and number + 1 < len(STOPS):
                after = STOPS[number + 1].name
                st.button("Next", key="tour_next", type="primary", on_click=go, args=(after,))
        # Once for each stop, so that using the page does not pull it back.
        if here and st.session_state.get("tour_scrolled") != stop.name:
            st.session_state["tour_scrolled"] = stop.name
            st.html(
                SCROLL.format(outline=stop.outline, name=stop.name), unsafe_allow_javascript=True
            )
