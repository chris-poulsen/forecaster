# 12. Many series and your own data

## What

Make the app work with dozens of public series, then let an organization upload its own numbers and
plans and forecast them with the same method.

## Why

Two series fit as buttons on each page. Forty would not, and there is no place for a series that
belongs to one user. The aim is a general tool: a food bank, for example, could forecast its meal
sign-ups using its campaign dates and the public series here.

## What happened

**29 December 2026, library and compare ([#58](https://github.com/chris-poulsen/forecaster/issues/58)).**
The Data page became a searchable Series library, and a Compare page shows up to six series. Both
read the catalogue, so a new series needs no app change. Colors belong to a place in the comparison,
not to a series, because no palette has dozens of colors that stay distinct. Lines also differ by
dash.

National prices are a plain average of the four census regions and are labelled that way.

**29 December 2026, a page per forecast ([#60](https://github.com/chris-poulsen/forecaster/issues/60)).**
Forecasts, Scenarios, Versions and Track record were four pages that each asked which series to
show. Now a searchable list opens one page per forecast that holds all four. The series buttons are
gone, and Compare replaces the chart that put forecasts together. Compare does not take out the
usual time-of-year swing, which that chart did.

**29 December 2026, one method for any series ([#62](https://github.com/chris-poulsen/forecaster/issues/62)).**
The same steps now test four simple methods on any series, pick one and give a range
([decision 10](../decisions/0010-one-method-for-any-series.md)). For SNAP and unemployment they pick
the methods chosen by hand before. Tried on seven loaded series, the pick beat "no change" clearly
on three, was about equal on three and did worse on Medicaid enrollment
([results](../forecasts.md#the-base-case)). Ranges held 7 to 9 in 10 outcomes, and fewer in 2020.

**29 December 2026, your own numbers ([#66](https://github.com/chris-poulsen/forecaster/issues/66)).**
A page forecasts an uploaded spreadsheet of totals with the same method, and stores nothing
([decision 11](../decisions/0011-uploads-are-not-stored.md)). The method first needed five years of
figures, which few organizations have, so shorter histories are now tested with fewer methods. It has
been tried only on made-up figures.

**29 December 2026, your own plans ([#69](https://github.com/chris-poulsen/forecaster/issues/69)).**
A person lists past and coming plans, and the page measures each kind from its past dates
([how](../forecasts.md#a-persons-own-plans)). The first test of whether a kind counts compared whole
forecasts, and their usual miss hid real effects: it dropped a made-up campaign that added 20% each
time. The test now looks only at the plans' own sizes.

**29 December 2026, public data against your own numbers ([#79](https://github.com/chris-poulsen/forecaster/issues/79)).**
A person picks a state and public series, and each is tested on their past
([how](../forecasts.md#public-series-against-a-persons-own-figures)). Comparing the public series with
a year earlier found few of the made-up links. Its recent change in growth found more. The test is
strict on purpose: it seldom uses a series that does not matter, and it misses most real links.

**29 December 2026, Claude's assessment ([#81](https://github.com/chris-poulsen/forecaster/issues/81)).**
A person can ask Claude to look over their figures, read plans from a flyer and suggest public series
to test ([decision 14](../decisions/0014-claude-suggests-tests-decide.md)). It has been tested only
with a stand-in, because no API key was available.

The first weekly load after the library change failed: the series catalogue had gained two fields
that its stored table lacked ([#64](https://github.com/chris-poulsen/forecaster/issues/64)). Each
file's header is now checked before anything is replaced.

**1 January 2027, a fault in two-year forecasts** ([#124](https://github.com/chris-poulsen/forecaster/issues/124)).
The owner asked why rent fell 2% in December 2027. The "repeat of last year" method applied growth
once, so its second year restarted at the first year's level. It now grows in each year
([results](../forecasts.md)). Learned: an average error can look good while the line has an obvious
break, so a test now checks that steady growth stays steady.

## Where it stands

| Step | State |
| --- | --- |
| Library and compare | Built |
| One page per forecast, replacing the series buttons | Built |
| One method that suits any series | Running on Databricks |
| Upload your numbers, without accounts | Built, tried only on made-up figures |
| List your plans, measured from past ones | Built, tried only on made-up figures |
| Test public series against your numbers | Built, tried on made-up figures and state SNAP figures |
| Claude looks over the figures, reads plans and suggests causes to test | Built, not yet tried with the real service |
| Claude asks about gaps and explains the forecast | Not started |
| News events | Not started |
