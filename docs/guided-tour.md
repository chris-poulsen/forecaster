# Design: guided tour

Status: **built**, 1 January 2027. The project page is [16. Guided tour](projects/16-guided-tour.md).
The stops as they read in the app are in [the tour](tour.md).

## Goal

A **Take a tour** button, for a person or an agent, that shows what the app does and how to use it. It
follows the user flows (Home, Learn, Research, Forecast), picks the most visual parts, and ends on how
the system works underneath.

## What Streamlit supports

Checked against Streamlit 1.69, which the app uses.

| Option | What it is | Verdict |
| --- | --- | --- |
| Built in | We found no tour feature in the package or its docs. It does have the pieces: pages can be opened from code with an address, containers can be styled by their `key`, and custom components run [without an iframe](https://docs.streamlit.io/develop/api-reference/custom-components/st.components.v2.component) | Enough to make our own |
| [`streamlit-tour`](https://pypi.org/project/streamlit-tour/) 1.1.0 | A third-party wrapper of [Driver.js](https://driverjs.com/), BSD-3, that dims the page and points at a widget by its `key` | Not recommended |
| Our own card | A small card drawn by Streamlit, with an outline around the thing it describes | **Chosen** |
| Our own component on Driver.js | The dimmed spotlight look, across pages | More code and a JavaScript library to maintain, mainly for looks |

Why not `streamlit-tour`: its code has no way to move between pages, and our tour crosses nine. It is
young (five releases, the latest in April 2026). It draws in JavaScript, which our tests cannot see.

## How it looks

Screenshots on real public data.

| Desktop | Phone |
| --- | --- |
| ![A tour stop on Stories](images/tour/stop.png) | ![The same stop on a phone](images/tour/stop-phone.png) |

- The button is in the header beside **How it works**, and on Home.
- The card stays in the corner, or above the bottom menu on a phone. The page is not dimmed or blocked,
  so a visitor can use it while the card is open.
- **Next** opens the next page and outlines one thing on it.
- Each stop has its own address, such as `stories?tour=stories`, so a stop can be linked or reloaded.
  Stops are named, not numbered, so reordering them does not break links.
- A visitor who wanders off gets **Back to the tour**.

## The stops

About three minutes. The words are in [the tour](tour.md). A stop never types in a figure that the app
works out.

| # | Page | Outlined | What it shows | Try it |
| --- | --- | --- | --- | --- |
| 1 | Home | Latest figures | Where things stand, and what needs a person | Change the state |
| 2 | Learn, Event timelines | Chart with a bar for each event | Major events beside the figures | Pick an event |
| 3 | Learn, Compare | The charts | Public figures over the same dates | Switch to "Together, as % change" |
| 4 | Learn, What affects what | The grid | Whether an event really moves a figure | Choose a cell |
| 5 | Research, Open questions | A question and its sources | AI researches, a person decides | Choose another question |
| 6 | Forecast, main forecast | Number and range | What happens if nothing new comes along | Open Track record |
| 7 | Forecast, what-ifs | One chart of every what-if | What a major event could do, and its chance | Pick a what-if, change its strength |
| 8 | Forecast, Your own numbers | Upload box | A forecast of your own figures | Try the made-up example |
| 9 | How it works | Under the hood | The weekly load, database and tests | Follow the links to the technical docs |

**Nothing in the tour saves anything.** Anyone can approve on the live app and approvals are kept for
good, so no stop asks a visitor, or an agent, to approve, plan or review. No stop asks Claude either,
which costs money.

### The ending

**How it works** explains forecasting to non-technical readers and said little about the engineering. It
now ends with **Under the hood**: a diagram from public sources to the app, counts read from the code
and the database, and links to [architecture](architecture.md), [data sources](data-sources.md),
[decisions](decisions/README.md), [operations](operations.md) and the tests. Chris chose this over
only adding links.

![The Under the hood section](images/tour/under-the-hood.png)

## How people and agents take it

| Who | How |
| --- | --- |
| A person | The button, or a link to any stop |
| An agent with a browser | The same. The card is ordinary text and buttons on the page |
| An agent or person without a browser | [`docs/tour.md`](tour.md), linked from the README and the [agent context](agents/context.md): each stop's page, what to look at, what to try and which code draws it |

The app needs a browser to run its pages, so the text version is what an agent reads without one.
`docs/tour.md` is written from the same list as the in-app tour (`python app/export_tour.py`), so there
is one thing to edit.

## Keeping it current

All stops live in one list in `app/tour.py`. Each names its page, the `key` of what it outlines, any
control it asks the visitor to use, and its words.

Tests, run on every pull request as the others are:

1. Every stop's page opens, and still draws the outlined `key` and the named control. We checked that
   Streamlit's test tool can see keys.
2. Every page in the menu is either a stop or listed as left out, with a reason. A new page cannot be
   added without deciding.
3. `docs/tour.md` matches the list.

Tests cannot tell that words have gone stale or that an outline looks wrong. For that, `CLAUDE.md`, the
`develop` skill and the pull request template each say: when you change a page the tour stops on,
reread its stop and look at it.

## Limits

- The outline and the card rest on styles that name Streamlit's `key` classes, and scrolling uses a few
  lines of JavaScript. Look at the tour after upgrading Streamlit.
- On a phone the card covers the lower part of the screen. The page scrolls under it.
- The tests run on synthetic figures. They do not show that a stop has figures on the live app.
- The tour was tried on a local copy, not yet on the hosted app.
