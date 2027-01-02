# 18. Expand data in the tool

**Status:** Started. Nothing is built yet ([milestone 6](https://github.com/chris-poulsen/forecaster/milestone/6))

## What

Collect data that community organizations could use, down to county and city, and have it ready to
work with figures they upload.

## Why

Chris, 1 January 2027: the tool should be useful to someone. SNAP and unemployment were chosen
because the data was there, not because a user asked. A willing organization should not have to wait
while we first learn what data serves it.

The rule that follows: **collect broadly, and use a source in a forecast only when it improves months
it has not seen.**

## Who could use it

These are guesses to check with real organizations
([#128](https://github.com/chris-poulsen/forecaster/issues/128)).

| Organization | What it might need to see ahead | Data to look at |
| --- | --- | --- |
| Food banks | People needing food | SNAP, layoffs, disasters |
| Community health centers | Patients losing coverage | Medicaid enrollment and rules |
| Legal aid | Disability, benefit and eviction cases | Social Security workload, evictions |
| Fire and medical crews | Calls by day | City call records, weather |
| Shelters and homeless services | Beds needed | Shelter counts, evictions, weather |
| Rent and utility help | Requests for aid | Weather, energy prices, layoffs |

## How detailed the data should be

Keep each figure at the finest level its publisher gives, and add it up in the app. There is no need
to pull everything again by county.

| Data we load now | Finest level we know of | Change |
| --- | --- | --- |
| FEMA declarations | County | Already downloaded by county. Keep the county when making events |
| Unemployment rate and employment | County, monthly | Add |
| SNAP households | State monthly. County or local office twice a year, for some states | Add the county file beside the monthly one |
| Personal income and population | County, yearly | Add |
| Unemployment claims, Medicaid | State in the sources we use | Keep |
| Consumer prices | Census region | Keep |

- **Loading.** Weekly stays for the figures we have. Daily sources need a daily workflow.
- **Storage.** About 3,100 counties of monthly figures for 30 years is about 1.1 million rows a series.
  This should fit, but Databricks Free Edition has a daily compute quota, so measure it.
- **App.** Show the state first. Read county figures only when a visitor asks.
- **Forecasts.** Do not forecast every county for every series. Forecast where someone needs it, and
  show the tested miss, which will be larger for small counties.

## Data to add

"Checked" means a page confirming the coverage was read on 1 January 2027. Terms must be recorded in
[data sources](../data-sources.md) before anything loads.

| Source | Serves | Detail | State of check |
| --- | --- | --- | --- |
| [Social Security disability workload](https://www.ssa.gov/disability/data/ssa-sa-mowl.htm) | Legal aid | By state, monthly, since October 2000 | Coverage checked |
| [USDA county SNAP file](https://www.fna.usda.gov/pd/supplemental-nutrition-assistance-program-snap) | Food banks | January and July, to July 2025 | Coverage checked |
| [Daily weather](https://registry.opendata.aws/noaa-ghcn/) (NOAA) | Fire, medical, shelters, utility help | By station, daily, free for any use | Coverage and license checked |
| [Seattle fire calls](https://data.seattle.gov/Public-Safety/Seattle-Real-Time-Fire-911-Calls/kzjm-xkqj/about_data) | Fire and medical | Each call | Found, terms not read |
| [San Francisco fire and medical calls](https://data.sf.gov/Public-Safety/Fire-Department-and-Emergency-Medical-Services-Dis/nuek-vuh3) | Fire and medical | Each call | Found, terms not read |
| [Census poverty estimates](https://www.census.gov/programs-surveys/saipe/data/api.html) | All | By county, yearly | Coverage checked |
| Weather forecasts as issued (NOAA) | Testing the call forecast | Needed so a backtest does not use what later happened | Archive not yet found |
| Eviction filings | Legal aid, shelters | Coverage differs by state and court | Terms unknown |
| Layoff notices | Food banks, rent help | Published state by state, as far as we know | Not checked |
| Storm events (NOAA) | Fire, disaster relief | By county | Not checked |
| Heating fuel prices | Utility help | To be found | Not checked |

Call records describe single incidents, so keep only daily totals. This repository is public, and
records about people never go in it.

## What happened

**1 January 2027, project started.** It came out of asking how to get better forecasts and who they
would help. Nothing was tested yet. Two things the review found:

- The tool has no daily figures, which the emergency call test needs.
- Figures are stored only by state or census region, so a city or county group could not be matched.

**1 January 2027, a format for county and city figures
([#129](https://github.com/chris-poulsen/forecaster/issues/129)).** Counties and cities have Census
codes, and an upload can say which one it covers
([decision 22](../decisions/0022-local-figures-are-kept-apart.md)). No county figures are loaded yet.

**1 January 2027, county loaders
([#130](https://github.com/chris-poulsen/forecaster/issues/130)).** The weekly load now fetches
county unemployment, SNAP, income, population and disasters
([details](../data-sources.md#county-figures)). USDA's county file needed checking office by office,
because several states report the whole state under one county's number. The last load before this
change took about four and a half minutes. Its time and Databricks use with counties are still to be
recorded.

**1 January 2027, map ([#138](https://github.com/chris-poulsen/forecaster/issues/138)).** The
**Map** page under Learn colors states by a figure, and a chosen state's counties once county
figures are loaded. Areas without a figure are left empty, never shown as zero. Forecast pages
still work by state only.

**1 January 2027, first county load.** [The load](https://github.com/chris-poulsen/forecaster/actions/runs/53240937688)
succeeded, including county unemployment from BLS. County figures took 260 seconds and the whole run
about 9 minutes, against about 4 and a half before. It stored 59,929 county disaster rows. The log
showed the state table's row count in place of the county table's, which is now fixed. Databricks use
has not been measured.

**1 January 2027, poverty estimates
([#134](https://github.com/chris-poulsen/forecaster/issues/134)).** Census poverty figures load for
states and counties and show on the Map page. Social Security's disability files could not be
added: its site refuses automated requests. Eviction filings and layoff notices are not yet
checked.

**1 January 2027, daily method
([#132](https://github.com/chris-poulsen/forecaster/issues/132)).** The forecasting method now takes
daily figures. It keeps the usual week and time of year, and its simplest choice is the same day
last week. It has only run on synthetic figures. No daily source, daily load or quota measurement
exists yet, so the issue stays open.


**1 January 2027, emergency call test
([#133](https://github.com/chris-poulsen/forecaster/issues/133)).** Fire department calls per day,
2012 to 30 December 2026. The figure is the average miss looking a week ahead, as a share of the
usual daily calls, over 417 weeks from 2019.

| | Seattle | San Francisco |
| --- | --- | --- |
| Same day last week (baseline) | 9.8% | 8.1% |
| Average of that weekday over four weeks | 7.8% | 6.5% |
| The same, adjusted for the weather that happened | 7.6% | 6.2% |
| Very hot weeks only, without weather | 8.6% | 7.4% |
| Very hot weeks only, with that weather | 7.9% | 6.2% |

- **A better forecast is easy to get.** Averaging four weeks cuts the miss by about a fifth. It is
  still a simple method, and the more elaborate ones here did no better.
- **Weather adds little on most days**, and more in very hot weeks, mostly in San Francisco.
- **These weather results are a ceiling.** They use the weather that happened. Forecasts issued at
  the time would do worse, and are not yet tested, so #133 stays open.
- **The range held.** It covered 85% of outcomes, against 80% intended.

## Where it stands

| Task | State |
| --- | --- |
| [#128](https://github.com/chris-poulsen/forecaster/issues/128) Ask five organizations what they need | Not started |
| [#129](https://github.com/chris-poulsen/forecaster/issues/129) Keep figures by county and city | Done |
| [#130](https://github.com/chris-poulsen/forecaster/issues/130) Load county figures from current sources | Done |
| [#131](https://github.com/chris-poulsen/forecaster/issues/131) Show county figures in the app | Built. Accuracy still to be measured |
| [#138](https://github.com/chris-poulsen/forecaster/issues/138) Add a map to the Learn pages | Done |
| [#132](https://github.com/chris-poulsen/forecaster/issues/132) Handle daily figures | Method built. No daily source or load yet |
| [#133](https://github.com/chris-poulsen/forecaster/issues/133) Test a daily emergency call forecast | First test done. Forecast weather not yet tried |
| [#134](https://github.com/chris-poulsen/forecaster/issues/134) Add sources for legal aid and local need | Poverty built. Disability blocked, evictions and layoffs not checked |

Suggested order: #128 and #129 together, then #130, then #132 and #133. #128 can change the rest.

Scoring saved forecasts ([#135](https://github.com/chris-poulsen/forecaster/issues/135)) is tracked apart, and matters just as much.
