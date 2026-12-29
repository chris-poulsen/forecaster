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

The first weekly load after the library change failed: the series catalogue had gained two fields
that its stored table lacked ([#64](https://github.com/chris-poulsen/forecaster/issues/64)). Each
file's header is now checked before anything is replaced.

## Where it stands

| Step | State |
| --- | --- |
| Library and compare | Built |
| One page per forecast, replacing the series buttons | Built |
| One method that suits any series | Running on Databricks |
| Upload your numbers, without accounts | Built, tried only on made-up figures |
| List your plans, measured from past ones | Built, tried only on made-up figures |
| Read plans from flyers and documents | Not started |
| AI suggests causes to test | Public sources to add are [suggested for approval](13-suggested-sources.md). Testing them is not started |
| News events | Not started |
