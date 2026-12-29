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

## Where it stands

| Step | State |
| --- | --- |
| Library and compare | Built, not yet seen on Databricks |
| One page per forecast, replacing the series buttons | Not started |
| One method that suits any series | Not started |
| Upload your numbers, without accounts | Not started |
| Upload your plans, read into dated events | Not started |
| AI suggests causes to test | Not started |
| News events | Not started |
