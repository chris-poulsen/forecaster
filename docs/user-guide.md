# User guide

## What this is

forecaster aims to answer one question: if an upcoming public event happens, such as a storm, a
shutdown or a policy change, what would it do to demand for an organization's services?

It treats that as two separate questions. A prediction market says how likely the event is. The
record of similar past events says what it would do.

## What works today

| You can | State |
| --- | --- |
| Download the public data, such as FEMA disasters, unemployment and SNAP households | Works |
| Explore that data in the app | Works |
| See how past SNAP and unemployment forecasts did, in the app | Works, not accurate enough to plan with |
| Run a forecast and backtest on made-up data | Works, as a demonstration only |
| See saved forecasts of SNAP, the unemployment rate, unemployment claims and personal income, and their IDs, in the app | Works, for main forecasts from simple methods, with a range |
| Forecast your own numbers from a spreadsheet, in the app | Works, from past figures and your plans |
| Forecast a real upcoming event | Not built yet |
| Get live probabilities from a prediction market | Not built yet |

Nothing so far shows that the method works on real events. Testing that is the
[current project](projects/04-test-on-real-events.md).

## Set up

You need Python 3.11 or later.

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

## See an example forecast

```bash
python -m forecaster.demo
```

This prints one scenario and a backtest. All of it is synthetic: the effect of each event was
built into the data, so good results only show that the code works.

## Explore the real data

```bash
python -m forecaster.pull            # saves the public files to data/
pip install -r app/requirements.txt
streamlit run app/streamlit_app.py
```

Without Databricks credentials the app reads the files in `data/`. With them it reads the stored
tables (see [Operations](operations.md)).

New to the app? Press **Take a tour** for nine stops across it. [The tour](tour.md) can also be
read on its own.

The menu on the left has four places, which follow the work: **Home**, **Learn**, **Research** and
**Forecast**. On a phone it is along the bottom. The bar at the top stays in view and holds the state,
and the dates where a page has them. Both choices are kept from page to page. The state is also in the
address, so a link opens on the same one.

**Home** shows the four main figures, every decision that waits for a person, and dated events still to
come. Choose any of them to go straight to where it is dealt with.

**Learn** is about what happened, and why.

| Page | What you can do there |
| --- | --- |
| Trends | Chart SNAP households, the unemployment rate or unemployment claims, change the dates and smooth the line. Choose a major event to shade when it was under way, or turn on **Disasters** to mark when they began. With a state chosen, pick a county to see its own figures, where there are any |
| Compare | Starts with a suggested set of series, with three more sets to try, or choose your own. See up to six series for a state or all states together, each on its own scale or all as % change from the first date they share. Saved forecasts appear for figures that have one |
| Map | Color the states by how much a figure changed in a year, or by its latest value. Choose a state at the top to see its counties, where the figure has county values. Empty areas have no figure |
| Event timelines | See how serious each major event was, beside SNAP households, then read one: what caused each phase, how it could affect SNAP, and what the AI was unsure about. There are four, all drafted by AI. No forecast uses them, because a first test found that they did not help |
| All events | Filter and search every event the project holds: disasters, federal nutrition rules, SNAP rule changes and the events behind each timeline. Dates still to come are at the top. **Status** says when a date was replaced, and by which |
| What affects what: Events | See whether a kind of event, such as a hurricane, really moves a series. Choose a cell for its scorecard of eight checks, with who decided each one. Rare events show what they need before approval |
| What affects what: Other figures | See whether one series helps to forecast another, such as unemployment claims and SNAP, and whether the 2025 SNAP law shows up in other series |
| Data library | Search every series the project loads by name, topic or source, see its last three years and how late it is published, and tick up to six to compare |

**Research** is about making the weak spots stronger.

| Page | What you can do there |
| --- | --- |
| Open questions | See what the forecasts rest on, least certain first. Each question has its answer, sources, where they differ, and words to copy when you want Claude to look again in the project. You can also add or correct an answer |
| Timeline reviews | Approve one or several event timelines, or undo an approval |
| New data sources | Read the public sources an AI suggests, with why each is safe to use and might help, then approve or decline each one. An approved source joins the library and loads with the next weekly load |

**Forecast** is about what could happen next.

| Page | What you can do there |
| --- | --- |
| All forecasts | See the main forecast of every weekly, monthly or quarterly series with its latest figure, find one by name, topic or ID, and open it. With a state chosen, the unemployment rate and employment can also be forecast for one county, with how far off that has been |
| Your own numbers | Upload totals you count, such as meals served, and get a forecast. Nothing is stored ([how](#using-your-own-data)) |

**How it works**, at the top right, explains how a forecast is made, with diagrams. The app follows your
device's light or dark setting.

### Prepare a forecast

A forecast has five steps. The number and its chart stay beside the step you are on, and the address
names both, so you can share a link to a step.

| Step | What you can do there |
| --- | --- |
| 1. Choose | Go back to every forecast |
| 2. Main forecast | See the likeliest path if nothing new happens, its range, and the method behind it. Pick an earlier version by its ID ([IDs explained](forecasts.md)) |
| 3. Known changes | See what a known change, such as a new law, would do to the number, with the case for and against. Approve, decline or withdraw it. Approving makes a new version of the forecast |
| 4. Try what-ifs | See what a big event suggested by AI, such as a recession, could do, and how likely it is. Each is on the chart in its own color, with its chance beside it. Change the start or strength of the one you choose. You can keep one beside the forecast, but you do not have to |
| 5. Use it | Compare up to five what-ifs you planned for, download the figures or copy a link |

Numbers on a forecast line mark its larger rises and falls, and a key under the chart says why: the
usual swing with the time of year, last year's pattern repeated, or something a person added. A flat
forecast says that it is flat.

Three more buttons sit beside the steps.

| Button | What it shows |
| --- | --- |
| Your copy | Change the forecast for yourself: switch shared assumptions on or off, resize them, or add a change of your own. The shared forecast stays as it is. Nothing is stored, so save your copy to a file and open it here next time. You can also propose one of your changes for everyone. The page shows what will be shared, and it then waits under **Known changes** for someone to approve it |
| Track record | For SNAP and the unemployment rate, how forecasts did on past months: errors by period and by year, and forecasts against what happened. For SNAP, the last table shows whether event timelines helped, over all states. It does not predict future months |
| Versions | Every saved version with its description, date and who ran it. Search them, and choose one for details |

To see several forecasts together, use **Compare**.

## Reading the data

- **SNAP households** are monthly and arrive about three months late. Recent months can change.
  February 2019 is missing on purpose.
- **Unemployment claims** are weekly and states revise them. The pandemic years are far outside
  the normal range.
- **Events** come from disaster declarations, the SNAP rule list and the event timelines. A disaster's severity reflects how many counties were
  designated, not how much damage was done.
- A marker shows that an event began then. It does not show that the event caused a change.

[Data sources](data-sources.md) has the full list of limits and terms.

## Reading a forecast

A scenario reports a probability, an expected change in demand and a range.

- A change of +8% means demand 8% above the seasonal baseline, which is what the same weeks a
  year earlier suggest after adjusting for the recent level.
- The range is the 10th to 90th percentile of what followed similar events. It rests on a few
  events, so expect it to be too narrow.
- Events that overlap in one region are not separated.

## Using your own data

Open **Your own numbers** in the app and upload a CSV or Excel file with one column of dates and one
of numbers, by day, week, month or quarter. Upload totals only, never records about people.

1. Check what was found. The page lists gaps, repeats and rows it left out. Daily figures become
   weekly. You can say which state, county or city the figures are from. It is kept in your saved
   file. Public figures are still by state or region, so tests of public data use your state.
2. Choose how far ahead to forecast. The range and test results come from your own history.
3. **Save this forecast** before you leave. Nothing is stored in the app, so this file is the only
   copy.
4. Add your plans, past and coming ([how they count](#your-plans)).
5. Test public data that could drive your figures ([how](#public-data)).
6. Next time, open the saved file and upload your history with the newer figures. That adds a
   version, and earlier versions show how they did.

| History | What you get |
| --- | --- |
| Under 8 periods | No forecast |
| Up to about a year | A level forecast, with a range once 12 past dates can be tested |
| Two years or more (about 2¼ for weekly) | Also tests a forecast that follows last year's pattern |
| Five years or more | Also tests the usual swing through the year |

It uses your past figures, your plans and any [public data that passes a test](#public-data).
Public events come later.

### Your plans

A plan is something you do that changes your numbers, such as a campaign or a closure. Past dates
matter most, because the page measures each plan against the weeks just before and after it.

| Past dates of the same kind | What the forecast does |
| --- | --- |
| Three or more | Uses their average, if the earlier ones would have predicted the later ones |
| One or two | Uses what they show, with a wide range, marked as weak evidence |
| None | Uses your guess, marked as a guess. Without one, the plan is not counted |

A guess you type for a coming plan is used instead of what past dates show. A plan that always falls
at the same time of year cannot be told apart from the season. Effects after a plan ends are not
measured.

### Ask Claude

If the app has it switched on, **Assess with Claude** sends your figures, plans, state and an
optional flyer to Anthropic. Claude points out odd figures, lists the dated plans it found in the
flyer for you to confirm, and suggests up to three public series with its reasons. It never makes
the forecast, and nothing is sent unless you press the button. Do not send a document that names
people you serve.

### Public data

Choose your state and up to five public series, such as unemployment claims. Each is tested on your
past, using only what had been published by then. At most one is used, and only if it would have made
your earlier forecasts clearly more accurate. The page shows the result for each.

This needs about 3½ years of history. Expect most tests to find nothing: with one organization's
history, even a real link is often too faint to prove. Pick series you have a reason to expect,
because each extra one adds a chance of a lucky match.

This repository is public. Never commit an organization's data, records about people or anything
that identifies the organization without its written permission.
