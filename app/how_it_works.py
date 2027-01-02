"""The How it works page: what the forecasting logic does, in plain language.

Keep it matching the code. When the way a forecast is made, tested or fed changes, change this
page in the same pull request. The data table and the numbers in the text are read from the code.
"""

import re
from html import escape

import checks_view
import links_view
import pandas as pd
import streamlit as st

from forecaster import checks, links
from forecaster.backtest.monthly import MONTHS_AHEAD, RECENT
from forecaster.backtest.snap import MODELS, PERIODS
from forecaster.checks import CHECKS
from forecaster.checks.score import CHANCE, CONSISTENT, FEWEST, KNOWN
from forecaster.links.score import GAIN, PARTS
from forecaster.method import METHODS, MOST_TESTS
from forecaster.series import CATALOGUE
from forecaster.targets import TARGETS

REPOSITORY = "https://github.com/chris-poulsen/forecaster"
DOCS = f"{REPOSITORY}/blob/main/docs"
DRIVERS = sorted({driver for model in MODELS.values() for driver in model.drivers})
FIRST_YEAR = PERIODS["All"][0].year

RULES = {
    "sense": "Is there a sensible reason, written before the test, that survives a case against?",
    "repeats": f"Has it happened at least {FEWEST} separate times?",
    "consistent": f"Did the figures clearly move the expected way in at least {CONSISTENT:.0%} "
    "of cases? Events with no effect count against it.",
    "chance": f"Is the average move bigger than on {1 - CHANCE:.0%} of sets of ordinary dates?",
    "order": "Did the move come after the event, not before it?",
    "else": "Is it still there without the usual season, and without cases that overlap another "
    "known event?",
    "predicts": "Would earlier cases have helped to predict later ones?",
    "time": f"In at least {KNOWN:.0%} of cases, did we know of the event before the figures "
    "showed it?",
}

UPDATED = {"week": "Weekly", "month": "Monthly", "quarter": "Every 3 months", "year": "Yearly"}
AREAS = {"state": "State", "census region": "Region of the country"}

# Each diagram sizes itself to the space it has, and stacks when that is narrow.
STYLE = """
<style>
.flow-box {container-type:inline-size; margin:0.25rem 0 0.5rem}
.status + .flow-box {margin-top:1rem}
.flow {display:flex; align-items:stretch; list-style:none; margin:0 !important;
  padding:0 !important}
.flow > .step {flex:1 1 0; min-width:0; margin:0 !important; padding:0.9rem 1rem !important;
  border-radius:0.6rem; border:1px solid rgba(128,128,128,0.3); background:var(--card);
  font-size:0.95rem; line-height:1.45}
.flow .step b {display:block; margin-bottom:0.2rem; font-size:1rem}
.flow .step .example {display:block; margin-top:0.5rem; font-weight:600; color:var(--accent)}
.flow > .step.result {border:2px solid var(--accent)}
.flow > .join {flex:0 0 2.2rem; display:flex; align-items:center; justify-content:center;
  font-size:1.3rem; margin:0 !important; padding:0 !important; opacity:0.75}
.flow > .join.arrow::before {content:"\\2192"}
.flow .drop {display:block; margin-top:0.7rem; padding-top:0.6rem;
  border-top:1px dashed rgba(128,128,128,0.5)}
.loop {margin:0 12% 0; padding:0.5rem 0.75rem 0.45rem; text-align:center; font-size:0.95rem;
  border:2px solid var(--accent); border-top:0; border-radius:0 0 0.6rem 0.6rem;
  position:relative}
.loop::before {content:""; position:absolute; left:-7px; top:-2px; border:6px solid transparent;
  border-top:0; border-bottom:9px solid var(--accent)}
.status {display:inline-block; padding:0.1rem 0.6rem; border-radius:999px; font-size:0.85rem;
  font-weight:600; border:1px solid var(--accent); color:var(--accent)}
.status.planned {border-style:dashed; border-color:currentColor; color:inherit; opacity:0.8}
:root {--accent:#1a62b3}
@media (prefers-color-scheme: dark) {:root {--accent:#6cb0f7}}
@container (max-width: 760px) {
  .flow {flex-direction:column}
  .flow > .join {flex-basis:2rem}
  .flow > .join.arrow::before {content:"\\2193"}
  .loop {margin:0.5rem 0 0; border:2px solid var(--accent); border-radius:0.6rem}
  .loop::before {display:none}
}
</style>
"""


def step(title: str, text: str, example: str = "", drop: str = "", result: bool = False) -> str:
    """Return one box. ``example`` is a sample number and ``drop`` says when to stop here."""
    extra = f'<span class="example">{escape(example)}</span>' if example else ""
    extra += f'<span class="drop">{escape(drop)}</span>' if drop else ""
    kind = "step result" if result else "step"
    return f'<li class="{kind}"><b>{escape(title)}</b>{escape(text)}{extra}</li>'


def flow(steps: list[str], joins: list[str] | None = None, loop: str = "") -> str:
    """Join boxes with arrows, or with the signs in ``joins`` such as ``=``."""
    signs = joins or [""] * (len(steps) - 1)
    parts = [steps[0]]
    for sign, box in zip(signs, steps[1:], strict=True):
        kind = "join" if sign else "join arrow"
        hidden = "" if sign else ' aria-hidden="true"'
        parts += [f'<li class="{kind}"{hidden}>{escape(sign)}</li>', box]
    again = f'<div class="loop">{escape(loop)}</div>' if loop else ""
    return f'<div class="flow-box"><ol class="flow">{"".join(parts)}</ol>{again}</div>'


def status(working: bool) -> str:
    kind, label = ("status", "Working today") if working else ("status planned", "Planned")
    return f'<span class="{kind}">{label}</span>'


def overview() -> str:
    return flow(
        [
            step("1. Collect", "Every week, download public figures from government agencies."),
            step("2. Store", "Keep them in one database, with every version we have seen."),
            step("3. Forecast", "Use past patterns to estimate what comes next."),
            step("4. Test", "Check the method on the past, where the answer is known."),
            step("5. Show", "Share the results in this app, including the misses."),
        ]
    )


def what_ifs() -> str:
    return flow(
        [
            step("1. Suggest", "AI suggests an event and says why it is worth a look."),
            step("2. Measure", "Past figures set the size, not AI."),
            step("3. Weigh", "Claude researches how likely it is, and quotes its sources."),
            step(
                "4. Compare",
                "Each line says how likely it is. You can keep one beside the main forecast.",
                result=True,
            ),
        ]
    )


def picking() -> str:
    return flow(
        [
            step("1. Try", f"Forecast with {len(METHODS)} simple methods."),
            step(
                "2. Test",
                f"Replay up to {MOST_TESTS} past dates, hiding what came after each.",
            ),
            step("3. Pick", "Use the simplest one that did about as well as the best."),
            step(
                "4. Add a range",
                "Past misses show how far off it could be.",
                result=True,
            ),
        ]
    )


def bringing() -> str:
    return flow(
        [
            step("1. Upload", "A spreadsheet of totals, such as meals served each week."),
            step("2. Check", "We show gaps and repeats. Records about people are refused."),
            step("3. Forecast", "The same four steps, plus your plans and public data that helps."),
            step("4. Save", "You download a file. We keep nothing.", result=True),
        ]
    )


def baseline() -> str:
    return flow(
        [
            step("Same month last year", "Captures the time of year.", "100,000 households"),
            step(
                "Recent change",
                f"The latest {RECENT['month']} months against the same months a year earlier.",
                "5% lower",
            ),
            step("Starting estimate", "We call this the seasonal baseline.", "95,000", result=True),
        ],
        ["×", "="],
    )


def correction() -> str:
    return flow(
        [
            step("Starting estimate", "From the step above.", "95,000"),
            step(
                "Correction",
                "How far off the starting estimate was in the past, when growth, jobs and "
                "income looked like they do now.",
                "1,000 too high",
            ),
            step("Forecast", "The estimate after the correction.", "94,000", result=True),
        ],
        ["−", "="],
    )


def testing() -> str:
    return flow(
        [
            step("Go back in time", "Pick a past date, such as January 2015."),
            step("Hide the future", "Use only the months already published by then."),
            step("Forecast", f"Estimate that month and the next {MONTHS_AHEAD - 1}."),
            step("Compare", "Measure how far each estimate was from what happened."),
        ],
        loop=f"Repeat for every month since {FIRST_YEAR} and every state",
    )


def suggesting() -> str:
    return flow(
        [
            step("1. Suggest", "AI finds a public source and says why it might help."),
            step("2. Check", "Public, free to reuse, no personal data, likely to help."),
            step("3. Approve", "A person says yes or no.", drop="No: nothing is downloaded"),
            step("4. Load", "The next weekly load collects it.", result=True),
        ]
    )


def choosing() -> str:
    return flow(
        [
            step("A new idea", "For example: rising rents push up SNAP."),
            step("Does it make sense?", "AI and people judge it first.", drop="No: leave it out"),
            step(
                "Does it help?",
                "It must make forecasts of past months more accurate.",
                drop="No: leave it out",
            ),
            step("Use it", "And keep checking it as new months arrive.", result=True),
        ]
    )


def saving() -> str:
    return flow(
        [
            step("New figures arrive", "The weekly load finds a change in a series."),
            step("Main forecast", "The likeliest path, with a range.", "F-0042 Base"),
            step("Keep it", "It gets the next number and is never changed.", result=True),
        ]
    )


def assuming() -> str:
    return flow(
        [
            step(
                "An event is proposed",
                "With reasons for it and against it.",
                "A Medicaid work rule starts in January 2027",
            ),
            step(
                "Questions are answered",
                "How many people, what share, how fast. Each answer says what it rests on.",
                "18.4 million people, 27% affected, over 24 months",
            ),
            step(
                "A person decides",
                "Nothing changes a forecast without this.",
                drop="Decline: it stays on the list, unused",
            ),
            step(
                "The forecast changes",
                "It is saved with and without the assumption.",
                result=True,
            ),
        ]
    )


def judging() -> str:
    return flow(
        [
            step(
                "Write the reason",
                "AI says why the event could move the series, which way and how soon, then argues "
                "against itself. This comes before any test.",
                "Shutdowns push claims up around Washington within weeks",
            ),
            step(
                "Measure every past case",
                "How far did the figures move each time, beyond the usual change?",
                "{cases} shutdowns, about {size:.0%} more claims".format(**shutdowns()),
            ),
            step(
                "Try to explain it away",
                "Could luck, the season or another event have done it?",
                drop="Any check fails: not used",
            ),
            step("It passed", "Its scorecard shows every result.", result=True),
        ]
    )


def shutdowns() -> dict:
    """Return the example in the diagram, from the saved scorecards."""
    [card] = [checks_view.cards(checks_view.saved())["shutdowns-claims"]]
    return {"cases": len(card["cases"]), "size": card["size"]}


def error_table() -> pd.DataFrame:
    """Return how often the checks were right and wrong on made-up histories."""
    rates = checks_view.error_rates()
    return pd.DataFrame(
        {
            "Past cases": rates.index,
            "No real effect, but accepted": rates[0.0].map("{:.0%}".format),
            "Effect as big as a usual change, found": rates[1.0].map("{:.0%}".format),
            "Effect twice as big, found": rates[2.0].map("{:.0%}".format),
        }
    )


def link_error_table() -> pd.DataFrame:
    """Return how often the test of a link was right and wrong on made-up series."""
    rates = links_view.error_rates().pivot(index="years", columns="size", values="helps")
    return pd.DataFrame(
        {
            "Years of figures": rates.index,
            "Not linked, but accepted": rates[0.0].map("{:.0%}".format),
            "A half-size link, found": rates[0.5].map("{:.0%}".format),
            "A full-size link, found": rates[1.0].map("{:.0%}".format),
        }
    )


def data_table(hidden: frozenset[str] = frozenset()) -> pd.DataFrame:
    """Return every series in the database, with those used in a forecast first."""
    rows = []
    for series in CATALOGUE.values():
        if series.id in hidden:
            continue
        if series.id in TARGETS:
            use = "Forecast target"
        else:
            use = "Being tested" if series.id in DRIVERS else "Not yet"
        rows.append(
            (
                series.name.split(", ")[0],
                UPDATED[series.frequency],
                AREAS[series.area],
                use,
                series.source.split(", ")[0],
            )
        )
    table = pd.DataFrame(
        rows, columns=["Data", "Published", "Level of detail", "Used in forecasts?", "Source"]
    )
    order = {"Forecast target": 0, "Being tested": 1, "Not yet": 2}
    return table.sort_values("Used in forecasts?", key=lambda use: use.map(order), kind="stable")


SECTIONS = (
    "The big picture",
    "How a forecast is made",
    "Your own numbers",
    "More detailed methods we tested",
    "How forecasts are saved",
    "How an event gets into a forecast",
    "How we check that an event matters",
    "How we test links between series",
    "How scenarios are made",
    "How we test it",
    "How new data gets in",
    "How new information earns its place",
    "What information we have",
    "What comes next",
    "Under the hood",
)
"""Every heading of the page, in order, for the list beside it."""


def anchor(title: str) -> str:
    return re.sub(r"\W+", "-", title.lower()).strip("-")


def section(title: str) -> None:
    st.header(title, anchor=anchor(title))


def pipeline() -> str:
    return flow(
        [
            step("Public sources", "Government agencies publish figures, disasters and rules."),
            step("Weekly load", "A scheduled job on GitHub downloads and checks them."),
            step("Database", "Databricks keeps each figure and the versions we have seen."),
            step("Forecasts", "Tested methods make new versions. Old ones are never changed."),
            step(
                "This app", "Reads the database. People's decisions are saved to it.", result=True
            ),
        ]
    )


def under_the_hood(hidden: frozenset[str], saved: int) -> None:
    """Say what runs behind the pages. The counts come from the code and the database."""
    section("Under the hood")
    st.html(status(True) + pipeline())
    shown = [series for series in CATALOGUE if series not in hidden]
    counts = {
        "public figures": len(shown),
        "with a forecast": sum(series in TARGETS for series in shown),
        "event checks": len(checks.load_all()),
        "links tested": len(links.load_all()),
    }
    if saved:
        counts["saved forecast versions"] = saved
    with st.container(horizontal=True):
        for name, count in counts.items():
            st.metric(name[0].upper() + name[1:], f"{count:,}", width="content")
    st.markdown(
        "Every change to the code is proposed as a pull request, where automated tests and "
        "style checks run. Tests also change later figures and require the same forecast, so "
        "that no forecast can use what was not yet known."
    )
    st.markdown(
        "**Technical documentation**\n\n"
        f"- [Architecture]({DOCS}/architecture.md): how the parts fit and what each guarantees\n"
        f"- [Data sources]({DOCS}/data-sources.md): what we load and what its terms allow\n"
        f"- [Decisions]({DOCS}/decisions/README.md): why it was built this way\n"
        f"- [Operations]({DOCS}/operations.md): how it keeps running\n"
        f"- [Tests]({REPOSITORY}/tree/main/tests): what is checked on every change"
    )


def show(hidden: frozenset[str] = frozenset(), saved: int = 0) -> None:
    st.html(STYLE)
    side, text = st.columns([1, 3], gap="large")
    with side:
        links = "".join(f'<a href="#{anchor(title)}">{title}</a>' for title in SECTIONS)
        st.markdown(f'<div class="contents">{links}</div>', unsafe_allow_html=True)
    with text:
        explain(hidden)
        with st.container(key="under_the_hood"):
            under_the_hood(hidden, saved)


def explain(hidden: frozenset[str]) -> None:
    st.markdown(
        "Forecaster estimates where a number is heading by learning from how it moved before. "
        "Every figure it tracks weekly, monthly or every three months has a **main forecast**: the "
        "likeliest path if nothing unusual happens. That includes how many households receive "
        "SNAP, the food assistance program once called food stamps, as well as unemployment, "
        "income, benefits and prices. Each is built the same way."
    )
    st.info(
        "Forecasts are still very simple. Many, such as SNAP, are expected to stay where they are, "
        "because nothing else we tried was clearly better. Others add the usual rise and fall "
        "with the time of year, or keep growing as they did over the last year. An event "
        "changes a main forecast only after a person approves it as an assumption."
    )

    section("The big picture")
    st.html(status(True) + overview())

    section("How a forecast is made")
    st.html(status(True))
    st.markdown(
        "Every figure goes through the same four steps, and a new one gets a forecast on its own."
    )
    st.html(picking())
    st.markdown(
        "\n".join(f"- **{method.title}.** {method.explained}" for method in METHODS)
        + "\n\nThe range is designed to cover 8 in 10 outcomes. In tests two years "
        "ahead it covered about 7 in 10 for SNAP and the unemployment rate, and fewer in a "
        "shock such as 2020. A series with too short a history gets no range."
    )

    st.markdown(
        "**How far ahead** depends on how often figures arrive: two years for monthly figures, "
        "and one year for weekly figures and for those that come every 3 months. Yearly figures, "
        "such as population, and rules, such as work-rule waivers, are not forecast. Claims "
        "jump around from week to week, and their forecast starts from "
        "the latest week alone, so one unusual week can move the whole year."
    )

    st.markdown(
        "**Counties.** Choose a state and then a county to forecast its unemployment rate or "
        "number of employed people. It goes through the same four steps, on that county's "
        "figures alone, and shows how far off it has been. It is made on request, is not saved and "
        "takes no assumptions or what-ifs. Small counties swing more, so expect larger misses. "
        "Other county figures can be seen on the Trends and Map pages but are not forecast."
    )

    st.markdown(
        "**Why a forecast line rises and falls.** Numbers on a forecast chart mark the larger "
        "moves and say why. A move is either the usual swing with the time of year, last year's "
        "pattern repeated, or something a person added, such as an assumption, a what-if or a "
        "plan. We never name an outside event as the cause unless someone added it."
    )

    section("Your own numbers")
    st.html(status(True))
    st.markdown("An organization can forecast something it counts, without an account.")
    st.html(bringing())
    st.markdown(
        "You can say which state, county or city your figures are from. It is kept in your saved "
        "file. Public figures are still by state or region, so tests use your state."
    )
    st.markdown(
        "With a shorter history, fewer methods can be tested. Following last year's pattern takes "
        "a little over two years of figures. Open the saved file next time to add newer figures "
        "and see how the earlier forecast did."
    )
    st.markdown(
        "**Your plans.** List campaigns, closures and other plans, with past dates. We measure how "
        "far your numbers moved each time, compared with the weeks around it. With three or more "
        "past dates, a kind of plan counts only if the earlier ones would have predicted the later "
        "ones. With fewer, it is marked as weak evidence. For something new, you can enter your "
        "own guess, and it is labelled as one."
    )
    st.markdown(
        "**Public data.** Pick public figures that could drive yours, such as unemployment claims. "
        "We go back to each past date, look only at what had been published by then, and ask "
        "whether it would have made your forecast more accurate. At most one is used, and only if "
        "the gain was clear and steady. This takes about three and a half years of history. Most "
        "tests find nothing, because one organization's history is often too short to prove a link."
    )

    st.markdown(
        "**Ask Claude.** If you choose to, the page sends your figures, plans and a flyer to "
        "Claude, an AI made by Anthropic. It points out odd figures, lists the plans it finds for "
        "you to confirm, and suggests public data with its reasons. It has not seen any test when "
        "it chooses, so it cannot explain away a lucky match. The test decides what is used, and "
        "Claude never makes the forecast. Nothing is sent unless you press the button."
    )

    section("More detailed methods we tested")
    st.html(status(True))
    st.markdown(
        "We also test methods that use other information, on past months only. They have not been "
        "accurate enough to use for SNAP or the unemployment rate.\n\n"
        "**First, make a simple estimate.** Take the same month last year and adjust it for how "
        "things have changed since. The numbers here are made up."
    )
    st.html(baseline())
    st.markdown(
        "**Then, correct it.** The simple estimate tends to miss in similar ways, so we look at "
        "its past misses and adjust. The example is for SNAP. The app compares several versions "
        "of this step, which use "
        "different information: recent growth, unemployment claims, personal income, or all of "
        "them."
    )
    st.html(correction())

    section("How forecasts are saved")
    st.html(status(True))
    st.markdown(
        "Every forecast gets an ID, so you can say exactly which one you mean and check it later. "
        "Open a forecast and choose **Versions** to see who ran "
        "each one and why. Scoring them is not built yet."
    )
    st.html(saving())
    st.markdown(
        "A forecast can also hold **what-if scenarios**. An upside (U1, U2) is higher than the "
        "main forecast and a downside (D1, D2) is lower. Neither word says whether that is good."
    )

    section("How an event gets into a forecast")
    st.html(status(True))
    st.markdown(
        "Some events are known before the figures show them, such as a law with a start date. "
        "**Open questions**, in Research, shows the evidence for each. A person approves "
        "one in the **Known changes** step of its forecast."
    )
    st.html(assuming())
    st.markdown(
        "- **AI** proposes the event, argues both sides and finds sources. It may not make up a "
        "size.\n"
        "- **Python** does all the arithmetic. The effect builds evenly, and only the part still "
        "to come is added, because the rest is already in the figures.\n"
        "- **A person** approves. That means they want it in the forecast, not that they checked "
        "the numbers. Each answer is marked as measured from our data, researched with sources, "
        "or judgment.\n\n"
        "An assumption without a size cannot change a forecast. If an answer or the proposal "
        "changes, it needs a new approval. The range gets wider, to allow for the size being "
        "wrong.\n\n"
        "**When the person is unsure,** the project's owner can ask Claude to research it. Claude "
        "looks for original sources, widens the range where they differ, and says when it found "
        "nothing. A separate check, with no AI, then opens each page and looks for the quoted "
        "words. The new answers still wait for a person to approve them.\n\n"
        "**How often is research right?** In a first test on 13 questions about the past, it "
        "answered 8 of the 9 that had an answer. 6 were close, 1 was right only within its range, "
        "and 1 was wrong. It correctly found no answer for the other 4.\n\n"
        "**Do estimates made before an event help?** We went back to nine past events, such as "
        "states expanding Medicaid, and used only what had been published beforehand. Adding "
        "those estimates cut the average miss from 19.5% to 12.9%, and helped in 8 of 9. But the "
        "true figure was inside the published range only 3 times, so treat a range as too narrow. "
        "The one that got worse had a second event going on that we had not added.\n\n"
        "**If you disagree,** open **Your copy** on any forecast. You can switch these assumptions "
        "on or off, change their size, or add a change of your own. The sizes you enter are your "
        "own guesses, and we do not test them. Only you see the result. The shared forecast stays "
        "as it is, and we store nothing, so save your copy to a file to keep it.\n\n"
        "**To suggest a change for everyone,** propose it from your copy. The page shows what will "
        "be shared, and nothing else is sent. It joins the list marked as your own guess, and "
        "changes the shared forecast only if a person approves it.\n\n"
        "**Planned:** a comparison on the review date of whether the assumption helped."
    )

    section("How we check that an event matters")
    st.html(status(True))
    st.markdown(
        "With enough events, every jump in a chart has one nearby. So a kind of event that "
        "repeats, such as a hurricane, has to pass eight checks. We test every kind against every "
        "series, because a storm could move one and not another. **What affects what** shows the "
        "whole "
        "grid, with a scorecard for each pairing. For now this only tells us which events matter. "
        "No forecast uses the results yet."
    )
    st.html(judging())
    st.markdown(
        "\n".join(
            f"- **{CHECKS[name][0]}.** {rule} :gray[Decided by {CHECKS[name][1]}.]"
            for name, rule in RULES.items()
        )
    )
    st.markdown(
        "**Where AI is used.** It writes the reasons and judges whether they make sense. Python "
        "does all the counting. If the numbers pass but AI finds no good reason, the event is "
        "listed as an unexplained match and not used. AI cannot overrule a failed number.\n\n"
        "**How often the checks are wrong.** We ran them on made-up histories where we knew the "
        "truth. They rarely accept an event that does nothing, but they often miss a real effect "
        "that is no bigger than the series' usual changes. The checks were not adjusted after "
        "seeing results for real events."
    )
    st.dataframe(error_table(), hide_index=True, height="content")
    st.markdown(
        "**Why testing everything needs care.** The more pairs we test, the more pass by luck. So "
        "AI wrote a reason and a direction for every pair before that pair was tested, and said "
        "which ones make no sense. **What affects what**, in Learn, shows how "
        "many lucky passes to expect."
    )
    st.markdown(
        "**Rare events** such as COVID-19 or a new law can never pass, because there are too few "
        "past cases. They need a different list: a reason and a case against it, a size from "
        "something concrete, a wide range, a review date and a person's approval. They are "
        "always labelled as assumptions.\n\n"
        "**Two cautions.** AI already knows how many past events turned out, so its reasons are "
        "not a completely fair test. And the checks leave out figures from March 2020 to "
        "September 2021, because the pandemic would hide everything else."
    )

    section("How we test links between series")
    st.html(status(True))
    st.markdown(
        "What happens to one series may show up later in another. More people losing jobs could "
        "mean more people on SNAP some months on. **What affects what**, in Learn, lists each "
        "link that we tested.\n\n"
        "- **AI** writes the reason, the direction and the delay before the link is tested. It "
        "also rules out pairs where one series is part of the other.\n"
        "- **Python** goes back to each past date and forecasts the second series twice, with "
        "and without the first. It uses only figures that were out by then.\n"
        f"- **A link passes** if it cuts the average miss by more than {GAIN:.0%}, and cuts it "
        f"in each of {PARTS} stretches of time.\n\n"
        "We also try each link as if the future of the first series were known. Nobody could do "
        "that, but it tells us whether the two are really tied. If they are, then a law that "
        "changes the first should reach the second.\n\n"
        "**How often the test is wrong.** We ran it on made-up series where we knew the truth. "
        "With a full-size link, a 10% rise in one series means a 10% rise in the other."
    )
    st.dataframe(link_error_table(), hide_index=True, height="content")
    st.markdown(
        "No forecast uses a link yet, and the settings were not changed after seeing real results."
    )

    section("How scenarios are made")
    st.html(status(True))
    st.markdown(
        "A scenario shows what one event could do. It is not a prediction. The **Try what-ifs** "
        "step of a forecast shows all of them on one chart, each in its own color. Each line "
        "is the main forecast with one event added, so the effects are never added together. A "
        "forecast has five what-ifs at most."
    )
    st.html(what_ifs())
    st.markdown(
        "For a recession, we measure what followed the 1990, 2001 and 2007 recessions: how far "
        "SNAP moved from its earlier trend, or how far unemployment rose once the usual swings "
        "of the year are taken out. The average is the estimate, and the smallest and largest "
        "are the range. A new pandemic and a new SNAP law have only one past case each, so "
        "their range is our assumption: half to one and a half times the size.\n\n"
        "A rule that has never been tried has no past to measure. For the eligibility rule USDA "
        "proposed in November 2026, we use USDA's own estimate, quote it, and leave out the seven "
        "states it would not reach. Its range is assumed in the same way.\n\n"
        "**How likely is it?** Every what-if states the chance that its event happens, such as a "
        "4% chance of another severe pandemic by the end of 2028. Claude looks for published "
        "estimates, says what has to happen and by when, and explains how it reached the number. "
        "Where nobody has published an estimate, Claude gives its own and says so. If the event "
        "happens, the figures could still differ from the line. These chances never change "
        "the main forecast, and we have not tested how accurate they are yet.\n\n"
        "The effect is added once, from the month you choose, and never repeats by itself. If you "
        "say you don't expect a scenario, your reason is kept and it is not planned for. So far, "
        "AI suggestions are written during development and do not arrive on a schedule."
    )

    section("How we test it")
    st.html(status(True))
    st.markdown(
        "A forecast is only worth trusting if it would have worked before. So we replay the past "
        "and score every method."
    )
    st.html(testing())
    st.markdown(
        "Every method also has to beat a very simple rival: assuming that nothing changes. For "
        "SNAP, averaged over every state and year tested, none has. For unemployment, adding "
        "the usual swing of the year to that rival cuts its error from about 15% to 10%, and "
        "nothing else tried does better. For claims and personal income, the method picked also "
        "did better than assuming no change. For Medicaid enrollment it did worse, so its forecast "
        "is weak. Each forecast's page says how far off its method was. "
        "**Track record**, on the SNAP and unemployment rate "
        "pages, shows the scores for each state.\n\n"
        "One caution: agencies correct their figures later, and the tests use the corrected "
        "ones. Real forecasts would probably do a little worse."
    )

    st.markdown(
        "**We tested event timelines this way too.** A timeline is the list of related events "
        "of one major disruption. We gave the forecast how serious four of them were, such as "
        "COVID-19, using only what was public on each date. They made it worse. COVID-19 brought "
        "one sudden rise in SNAP, and the forecast wrongly expected another each time it was "
        "active. For now, timelines help to explain the past and are not used to forecast."
    )

    section("How new data gets in")
    st.html(status(True))
    st.markdown(
        "AI can suggest a new source, but cannot add it alone. **New data sources**, in Research, "
        "shows each one with its answers to four questions. An approved source appears in the "
        "data library, with figures after the next load. It is not used in a forecast until a "
        "test shows that it helps. So far, suggestions are written during development and do not "
        "arrive on a schedule."
    )
    st.html(suggesting())

    section("How new information earns its place")
    st.html(status(False))
    st.markdown(
        "Two numbers can move together by chance. To avoid being fooled, each new idea will have "
        "to pass two questions, in this order."
    )
    st.html(choosing())

    section("What information we have")
    st.markdown(
        "All of it is public. Having a set of figures does not mean that the forecast uses it."
    )
    st.dataframe(data_table(hidden), hide_index=True, height="content")
    st.caption(
        "The database also holds federal disaster declarations, federal nutrition rules and a list "
        "of national SNAP rule changes. You can see them on the **Events** page. None is used in "
        "SNAP forecasts yet."
    )

    section("What comes next")
    st.html(status(False))
    st.markdown(
        "- **Rule changes.** Work out how many people each new SNAP rule could affect in each "
        "state. Every method missed the fall that began in 2025, and rule changes are a likely "
        "reason.\n"
        "- **Better use of event timelines.** A first test did not improve the forecast. Next, "
        "use the dates that rules start and how many people they reach, not only how serious "
        "an event is.\n"
        "- **Questions before answers.** Have the AI ask what you expect when it has to assume "
        "something.\n"
        "- **More scenarios.** Have AI suggest new ones as news arrives, and let you describe "
        "your own in plain words.\n"
        "- **Scores.** Measure each saved forecast against what happened.\n"
        "- **Daily forecasts.** For figures such as emergency calls. The method can already "
        "follow the usual week and time of year. A first test on Seattle and "
        "San Francisco fire calls was about a fifth closer than repeating last week. No daily "
        "figures are in the app yet.\n"
        "- **Better forecasts.** Let other information, such as unemployment claims, into the "
        "forecast when it proves more accurate, and show the reasons."
    )
