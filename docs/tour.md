# The tour

<!-- Written by app/export_tour.py from app/tour.py. Do not edit by hand. -->

The app's **Take a tour** button walks through these stops. To open one, add its address to the app's address. This page says the same for anyone, such as an agent, who cannot open the app. To run it, see the [user guide](user-guide.md).

## 1. Where things stand

The main figures, what is waiting for a person and what is coming up. The menu follows the work: **Learn** about the past, **Research** what is unsure, then **Forecast**.

**Try it:** Choose a state at the top. The figures follow it.

Address: `home?tour=home`. Drawn by [`app/home_view.py`](../app/home_view.py).

## 2. Events beside the figures

Each bar is a major event, such as COVID-19, with a timeline that AI drafted from related events. Darker means more serious. No forecast uses them, because a first test found that they did not help.

**Try it:** Pick one in **Read about one event**, below the chart.

Address: `stories?tour=stories`. Drawn by [`app/stories_view.py`](../app/stories_view.py).

## 3. What moves together

Need beside what may drive it, from different public sources on the same dates. Moving together does not show that one causes the other.

**Try it:** Switch to **Together, as % change**.

Address: `compare?tour=compare`. Drawn by [`app/compare_view.py`](../app/compare_view.py).

## 4. Does an event really matter?

Each kind of event is tested against each figure. A pairing must pass every check before it counts, and most do not. We show those too.

**Try it:** Choose a cell to open its scorecard.

Address: `event-checks?tour=checks`. Drawn by [`app/checks_view.py`](../app/checks_view.py).

## 5. AI researches, a person decides

Where a forecast rests on something unsure, the least certain comes first. Each answer shows its sources and their words. It changes no forecast until a person approves it.

**Try it:** Open another question from the list.

Address: `assumptions?tour=research`. Drawn by [`app/assumptions_view.py`](../app/assumptions_view.py).

## 6. A forecast with its range

Where households receiving SNAP head if nothing new happens, and how wide the range of outcomes is. Where the line rises or falls, numbers say why. Every version is kept.

**Try it:** Open **Track record** to see how far off past forecasts were.

Address: `forecast?series=snap_households&tour=forecast`. Drawn by [`app/workflow_view.py`](../app/workflow_view.py).

## 7. What if something big happens?

The dashed line adds a big event to the forecast. AI suggested the events, and past figures or a published estimate set their size. Each one says how likely it is. Numbers on the chart mark what moves it.

**Try it:** Pick another what-if, or change its **Strength**.

Address: `forecast?series=snap_households&step=what-ifs&tour=what-ifs`. Drawn by [`app/scenarios_view.py`](../app/scenarios_view.py).

## 8. Your own numbers

An organization can forecast what it counts, such as meals served, with the same kind of method. The file is never stored.

**Try it:** Press **Try a made-up example**. Its figures are invented.

Address: `own-numbers?tour=own-numbers`. Drawn by [`app/upload_view.py`](../app/upload_view.py).

## 9. Under the hood

What runs behind the pages: public sources, a weekly load, a database that keeps every version, and tests on every change.

**Try it:** Follow the links to the technical documentation.

Address: `how-it-works?tour=under-the-hood`. Drawn by [`app/how_it_works.py`](../app/how_it_works.py).
