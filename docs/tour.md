# The tour

<!-- Written by app/export_tour.py from app/tour.py. Do not edit by hand. -->

The app's **Take a tour** button walks through these stops. To open one, add its address to the app's address. This page says the same for anyone, such as an agent, who cannot open the app. To run it, see the [user guide](user-guide.md).

## 1. Where things stand today

This page shows the latest figures, the decisions waiting for a person and the events coming up. The menu follows the work. **Learn** covers the past, **Research** covers open questions and **Forecast** looks ahead.

**Try it:** Choose a state at the top to see its figures.

Address: `home?tour=home`. Drawn by [`app/home_view.py`](../app/home_view.py).

## 2. Major events beside SNAP households

The line shows households receiving SNAP, a food assistance program. Each bar is a major event, such as COVID-19, and is darker when more serious. AI drafted these timelines. No forecast uses them, because a first test found they did not help.

**Try it:** Pick an event in **Read about one event**, below the chart.

Address: `stories?tour=stories`. Drawn by [`app/stories_view.py`](../app/stories_view.py).

## 3. Compare public figures

These charts show figures from different public sources over the same dates. Lines that move together do not prove that one causes the other.

**Try it:** Choose **Together, as % change** to see the figures on one chart.

Address: `compare?tour=compare`. Drawn by [`app/compare_view.py`](../app/compare_view.py).

## 4. Does an event really change the figures?

We test whether each kind of event really moves each figure. A pairing of the two must pass every check to count. Most tested pairings fail, and the grid shows those too.

**Try it:** Choose a cell in the grid to see the test results.

Address: `event-checks?tour=checks`. Drawn by [`app/checks_view.py`](../app/checks_view.py).

## 5. AI researches, and a person decides

This page lists open questions behind the forecasts, with the least certain first. Each answer shows and quotes its sources. The research changes no forecast until a person approves it.

**Try it:** Choose another question from the list.

Address: `assumptions?tour=research`. Drawn by [`app/assumptions_view.py`](../app/assumptions_view.py).

## 6. The main forecast and its range

The chart shows where SNAP households are heading if nothing new happens. The shaded area shows how far the real figure could differ. The app keeps every saved version of a forecast.

**Try it:** Open **Track record**, above the chart, to see how far off past forecasts were.

Address: `forecast?series=snap_households&tour=forecast`. Drawn by [`app/workflow_view.py`](../app/workflow_view.py).

## 7. What if something big happens?

Each dashed or dotted line shows the forecast if one major event happens. The label on the line gives the chance of that event. AI suggested the events. Past figures or a published estimate set the size of each effect.

**Try it:** Pick another what-if from the list, or change its **Strength**.

Address: `forecast?series=snap_households&step=what-ifs&tour=what-ifs`. Drawn by [`app/scenarios_view.py`](../app/scenarios_view.py).

## 8. Forecast your own numbers

An organization can forecast something it counts, such as meals served. The app does not store the uploaded file.

**Try it:** Press **Try a made-up example**. The example figures are invented.

Address: `own-numbers?tour=own-numbers`. Drawn by [`app/upload_view.py`](../app/upload_view.py).

## 9. Under the hood

A weekly job downloads public figures and stores them in a database. Tested methods then make the forecasts. Automated tests check every change to the code.

**Try it:** Open the technical documentation from the links below the diagram.

Address: `how-it-works?tour=under-the-hood`. Drawn by [`app/how_it_works.py`](../app/how_it_works.py).
