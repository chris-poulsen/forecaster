# Data sources

Terms were last checked on 24 December 2026, unless a section gives a later date. Check them again before building on a source.

## Area codes

County and city names and codes in `src/forecaster/areas_lists/` are from the U.S. Census Bureau's
[2020 code lists](https://www.census.gov/library/reference/code-lists/ansi.html), with
Connecticut's planning regions from the 2024 Gazetteer. They are U.S. government works, downloaded
on 1 January 2027. Cities are incorporated places only.

## Map outlines

The shapes on the Map page come from the Census Bureau's
[cartographic boundary files](https://www.census.gov/geographies/mapping-files/time-series/geo/cartographic-boundary.html)
for 2024 at 1:20,000,000, which are public domain. They are stored in `app/static/`, with
coordinates rounded to three decimals and Alaska's islands kept on one side of the date line.
Connecticut appears as planning regions, so county figures under its old county codes do not show.

## County figures

Loaded weekly into `local_observations`, apart from the state figures
([decision 22](decisions/0022-local-figures-are-kept-apart.md)). The terms are those of the same
publisher's state figures. Code is in `series/local.py`.

| Figure | From | How often | Checked on 1 January 2027 |
| --- | --- | --- | --- |
| Unemployment rate and employed people | BLS LAUS, from 2008 | Monthly | Loaded on 1 January 2027 |
| Personal income and population | BEA table CAINC1, from 1969 | Yearly | 3,099 counties, to 2025 |
| SNAP households | USDA county file, from 2008 | January and July | 2,275 counties in July 2025 |

- **SNAP is not available everywhere.** The file lists offices. States that report as one office or
  by region give no counties. In July 2025, counties in 31 states could be checked against the state
  figure, and the middle state matched to within 0.1%. Florida (77%) and Colorado (78%) fall short
  because some office names do not match their county. Shortened names, such as SAN BRNDINO, are accepted.
- **A January or July can lack whole states.** The January 2025 file has nothing for seven
  southeastern states, including Georgia and North Carolina.
- **A county office may serve its neighbors**, so a county's households can include theirs.
- **BEA joins some small Virginia cities to a county.** Those joined areas are left out.
- **Disasters by county** are in `fema_county_events`, from the declarations already loaded.
  Declarations for a whole state name no county and stay in `fema_events` only.

## Prediction markets

| Source | Status | What the terms mean for us |
| --- | --- | --- |
| Manifold | Planned first | [Terms](https://docs.manifold.markets/terms) allow personal, non-commercial AI projects through the API. Commercial use needs a license. Uses play money, so prices may be less reliable. |
| Kalshi | Blocked until permission | [Data terms](https://kalshi-public-docs.s3.amazonaws.com/kalshi-data-terms-of-service.pdf) prohibit any machine-learning or AI use without written permission. |
| Polymarket | Blocked until permission | [Terms](https://polymarket.com/tos) restrict scraping and some data use through the API. It is unclear whether they cover this project. |

Do not add a Kalshi or Polymarket connector, or commit their data, until written permission is recorded here.

## Events and outcomes

| Source | Used as | Coverage | Status |
| --- | --- | --- | --- |
| [FEMA disaster declarations](https://www.fema.gov/about/openfema/disaster-declarations-summaries) | Past events | Since 1953, by county since 1964 | Loader in `events/fema.py` |
| [Unemployment claims](https://catalog.data.gov/dataset/unemployment-insurance-weekly-claims-extended-benefits-trigger-data-eta-539) | Outcome | Weekly, by state since 1984 | Loader in `outcomes/claims.py` |
| [SNAP households](https://www.fna.usda.gov/pd/supplemental-nutrition-assistance-program-snap) | Outcome to forecast | Monthly, by state since October 1988, about 3 months behind | Loader in `outcomes/snap.py` |
| [State unemployment and employment](https://www.bls.gov/lau/) | Forecast target (rate) | Monthly, by state and Puerto Rico; requested from 1976 | Loader in `series/bls.py` |
| [Consumer prices](https://www.bls.gov/cpi/) | Possible driver | Monthly, by census region; food at home, rent and energy, requested from 1976 | Loader in `series/bls.py` |
| [Personal income and benefits](https://www.bea.gov/data/income-saving/personal-income-by-state) | Possible driver | Quarterly, by state since 1948, about 3 months behind | Loader in `series/bea.py` |
| [Population](https://www.bea.gov/data/income-saving/personal-income-by-state) | To turn counts into rates | Yearly, by state since 1929 | Loader in `series/bea.py` |
| [Medicaid and CHIP enrollment](https://data.medicaid.gov/dataset/6165f45b-ca93-5bb5-9d06-db29c692a360) | Possible driver | Monthly, by state since June 2017, about 3 months behind | Loader in `series/medicaid.py` |
| [SNAP time limit waivers](https://www.fna.usda.gov/snap/waivers/timelimit/2025-2029) | Possible driver | Quarterly, by state since January 2019, with gaps | Loader in `series/waivers.py` |
| National SNAP rule changes | Possible driver | 15 changes since 2020, kept by hand | List in `events/snap_policy.csv` |
| Federal government shutdowns | Event checks | 5 since 1995 that lasted five days or more and closed several departments, kept by hand | List in `events/shutdowns.csv`, from [Congressional Research Service R41759](https://www.congress.gov/crs-product/R41759) |
| [211 help requests](https://data.wprdc.org/dataset/211-requests) | Outcome | Western Pennsylvania, January 2020 to August 2025, no longer updated | To be assessed |

## News

Checked on 26 December 2026. Only the Federal Register is loaded weekly. See [project 8](projects/08-events-and-stories.md).

| Source | Status | What we found |
| --- | --- | --- |
| [GDELT](https://gdeltproject.org/about) | Tried on [one week](projects/08-events-and-stories.md), not loaded | Free for any use, including redistribution, with a citation and a link to the project. Events since 1979. Headlines only since late September 2019, and no excerpts. |
| [Federal Register](https://www.federalregister.gov/reader-aids/developer-resources/rest-api) | Loaded, [details below](#federal-nutrition-rules) | No key. Do not use its logos or seals. |
| [Geopolitical Risk Index](https://www.matteoiacoviello.com/gpr.htm) | Planned, to check war phases | CC BY. Monthly since 1985, with 44 countries. Recent figures are revised. |
| [UCDP](https://ucdp.uu.se/apidocs/) | License to confirm | Conflict events, updated monthly. Free, but needs a token on request. |
| [NewsAPI.ai](https://newsapi.ai/plans) | Fallback, terms not read | Groups articles into events. Archive since 2014 from $90 a month. |
| [NewsAPI.org](https://newsapi.org/pricing) | Not planned | The free plan is for development only. The paid plan is $449 a month. |
| Guardian | Blocked until permission | We could not open its terms. A developer [quotes them](https://groups.google.com/g/guardian-api-talk/c/23KRpGToOBk) as barring machine learning, text mining and data analysis. |
| [ACLED](https://acleddata.com/eula) | Blocked until permission | Non-commercial use only, and no use as training data, embeddings or a knowledge base for a model without written consent. |
| New York Times | Not available | [Closing its APIs](https://thenextweb.com/news/new-york-times-shuts-apis-unauthorised-use). Existing keys are deleted from 4 January 2027. |

Store a headline, publisher and link. Do not copy article text.

## Data from organizations

Accept weekly totals only, never records about individual people. Keep the data out of this public repository, along with anything that identifies the organization without its written permission.

Run `python -m forecaster.pull` to download the loaded sources into `data/`, which Git ignores.

## Unemployment claims in December 2026

Cyberattacks on state unemployment systems, [reported from 9 December
2026](https://www.pbs.org/newshour/nation/cyberattacks-hit-unemployment-claims-and-government-payroll-systems-in-multiple-states),
stopped new claims in some states. In the file downloaded on 27 December, Maryland shows 2,194 for
four weeks in a row, and Kansas and Maine repeat a week and have nothing later. Do not read a fall in claims that month as
fewer people losing work, and expect a jump when systems reopen.

## Federal nutrition rules

Rules and proposed rules from the Food and Nutrition Service, from the
[Federal Register API](https://www.federalregister.gov/developers/documentation/api/v1). Loaded
weekly into `federal_rules`. Its documents are federal government works, and no key is needed.

- **Coverage:** 1998 on, 354 documents by December 2026 and 68 since 2019. Corrections, comment
  period extensions and other housekeeping are left out.
- **Dates:** `published` is when the public could know. `starts` is the date first given. It is not
  proof that a rule took effect. The work rule published in December 2019 was due on 1 April
  2020, but a court struck it down, which appears only as a separate entry in June 2021.
- **What it misses:** laws, agency memos, waivers and court orders. Most recent SNAP changes came
  that way, so the hand-kept rule list and the stories are still needed.
- Many rules cover school meals or paperwork, and would not move SNAP.

## Suggested sources

An agent can suggest a source, and nothing is downloaded from it until a person approves it on the
app's **Data sources** page, in Research ([decision 13](decisions/0013-a-person-approves-suggested-sources.md)).
Each suggestion is one file in `src/forecaster/suggestions/library/`, which records the four checks.
Its status is kept in the app, not here.

| Suggestion | From | Notes on the file |
| --- | --- | --- |
| People still claiming unemployment benefits | ETA 539, column `c8` | Weekly since 1984. Dated by `c2`, the week it reflects, which is a week before the report's `rptdate` |
| People who used up unemployment benefits | ETA 5159, column `c56` | Monthly since 1971. State programs only |
| First unemployment benefit payments | ETA 5159, column `c51` | Monthly since 1971. State programs only |

All three are U.S. Department of Labor files under the terms given for unemployment claims above,
last checked on 24 December 2026. Columns are defined in the
[data maps](https://oui.doleta.gov/dmstree/handbooks/402/402_4/4024c6/4024c6.pdf). Zeros and empty
figures are left out, because both appear where a report is missing. ETA 5159 is monthly, and its
newest month on 29 December 2026 was November. The 60 day delay is a cautious allowance, not a
published schedule.

## FEMA disaster declarations

[Terms](https://www.fema.gov/about/openfema/terms-conditions): no key needed. Anything built on the data must say "This product uses the Federal Emergency Management Agency's OpenFEMA API, but is not endorsed by FEMA", and cite the endpoint and the date retrieved. FEMA does not vouch for analyses made from it.

- **Events.** One per incident (`incidentId`) and state. FEMA often declares the same incident twice, first as an emergency and then as a major disaster, so those are merged.
- **Category.** The incident type of the major disaster declaration if there is one, otherwise of the emergency, then the fire declaration.
- **Start.** The earliest incident begin date.
- **Severity.** `log(1 + areas) / log(1 + 100)`, at most 1, where `areas` is the number of counties or similar areas designated. A statewide emergency or major disaster is 1; a fire declaration marked statewide counts as one area. Declarations before 1964 name no counties and are left out. This measures how wide the event was, not how damaging.
- **Timing.** Declarations come after the incident starts, sometimes months later. Pass `as_of` to use only declarations made by then.
- **Limits.** `as_of` filters whole rows by declaration date, but the file does not say when a county was added to a declaration, so severity for an older `as_of` can include later additions. The pandemic appears as `biological` events in 2020.

## Unemployment claims (ETA 539)

[Terms](https://www.dol.gov/general/aboutdol/copyright): U.S. government material is generally public domain. Do not imply that the Department of Labor endorses the project.

- **Value.** Initial claims (column `c3`), not seasonally adjusted, for 53 states and territories.
- **Week.** Source weeks run Sunday to Saturday and are labelled with the Monday inside them.
- **Delay.** Use `lag_days=claims.LAG_DAYS` (10). This is a cautious reading of one observation on 24 December 2026, not a published schedule.
- **Revisions.** States revise recent weeks, and the file holds only the latest figures, so a backtest on it will look somewhat better than a live forecast would have. Versions seen since December 2026 are kept in `unemployment_claims_history`.
- **Gaps.** Weeks reporting zero claims are dropped. An estimate that needs a missing week raises `NotEnoughHistory`.
- **Pandemic.** Claims in 2020 and 2021 are far outside the normal range and will distort baselines and estimates that touch them.

## SNAP households

[Terms](https://www.usda.gov/policies-and-links): most information on USDA sites is public domain and may be copied, with credit to the U.S. Department of Agriculture.

- **Value.** Households participating in the month, without disaster supplements and replacements.
- **Format.** `region`, `month`, `value`. It is monthly, so it has its own backtest, `backtest/snap.py`.
- **Delay.** In December 2026 the newest month was September, so allow about three months.
- **Revisions.** All figures can be revised, and the two newest months are marked preliminary or initial. Versions seen since December 2026 are kept in `snap_households_history`.
- **Breaks.** February 2019 is left out: a government shutdown moved its benefits into January. Changes in program rules also move the counts, apart from any event.
- **File.** The download's name changes with each release, so the loader finds it on the data page.

## State unemployment and employment (BLS LAUS)

[Terms](https://www.bls.gov/developers/termsOfService.htm): cite the date the data were retrieved, and state "BLS.gov cannot vouch for the data or analyses derived from these data after the data have been retrieved from BLS.gov." Do not use the BLS logo. Checked on 25 December 2026.

- **Values.** Unemployment rate and number of employed people, for 50 states, the District of Columbia and Puerto Rico.
- **Not seasonally adjusted.** Adjusted figures are recalculated using later months, so a backtest on them would see the future.
- **Access.** Needs a free key. It allows 500 requests a day, and a full load, with prices, takes 9.
- **Delay.** 45 days after the month ends. The [2027 schedule](https://www.bls.gov/schedule/news_release/laus.htm) is usually 17 to 26 days, but January's figures come out on 15 March.
- **Revisions.** Recent months are preliminary and earlier ones can be revised. Versions seen by the load are kept in `observations_history`.
- **Gaps.** Months marked "-" are left out.
- **Saved test results** in `app/backtest/unemployment_rate/` use figures retrieved 29 December 2026.

## Consumer prices (BLS CPI)

Same terms and key as state unemployment.

- **Values.** Price indexes for food at home, rent and energy, not seasonally adjusted, where 1982-84 is 100.
- **Area.** BLS publishes no index by state. We use the four census regions, so every state in a region has the same figure and prices cannot explain differences between them. BLS also publishes nine smaller divisions, but we have not confirmed which items they cover or how far back they go.
- **Delay.** 20 days after the month ends. The [2027 schedule](https://www.bls.gov/schedule/2027/home.htm) is 10 to 14 days.
- **Gaps.** [October 2025](https://www.bls.gov/cpi/additional-resources/2025-federal-government-shutdown-impact-cpi-faq.htm) is missing because a government shutdown stopped collection. It is left out, not filled in.

## Income, benefits and population (BEA)

[Terms](https://apps.bea.gov/API/_pdf/bea_api_tos.pdf), written for its API: say "This product uses the Bureau of Economic Analysis (BEA) Data API but is not endorsed or certified by BEA." We use its zip files, which need no key. Checked on 25 December 2026.

- **Values.** Personal income, all government benefits paid to people, and Medicaid benefits, in thousands of dollars at annual rates and not adjusted for inflation. Population is the Census Bureau's midyear estimate, taken from BEA's file because it covers every year since 1929 in one place.
- **Coverage.** 50 states and the District of Columbia, not Puerto Rico. Alaska and Hawaii start in 1950.
- **Benefits include SNAP.** Do not use `transfer_receipts` to explain SNAP: part of it is SNAP itself.
- **Seasonally adjusted.** BEA has no unadjusted quarterly figures by state in this file. A revised quarter can reflect later ones, so a backtest will look somewhat better than a live forecast.
- **Delay.** 100 days after the quarter ends: the third quarter of 2026 came out on 23 December and the fourth is due on 31 March. For population, 120 days after the year ends is an estimate; on 25 December 2026 the newest year was 2025.

## Poverty estimates (Census SAIPE)

[Small Area Income and Poverty Estimates](https://www.census.gov/programs-surveys/saipe.html),
public domain ([open data](https://www.census.gov/about/policies/open-gov/open-data.html)). One
spreadsheet a year from `www2.census.gov`, no key. Checked on 1 January 2027.

- **Values.** People in poverty and the poverty rate, yearly from 2010, as `people_in_poverty` and
  `poverty_rate`. State totals go to `observations` and counties to `local_observations`.
- **Coverage.** 50 states and DC, and 3,151 counties over the years. Puerto Rico is published
  separately and not loaded. Connecticut changes from counties to planning regions.
- **Estimates, not counts.** A small county's figure can be off by a fifth or more. The file gives a
  range, which we do not load.
- **Delay.** About a year. The 2025 file was out on 1 January 2027; 380 days is the assumed delay.
- **All states together** shows the plain average of the state rates, which is not the national rate.
- **Who it serves.** Legal aid, food banks and others sizing local need. Not forecast.

## Emergency calls and weather

Used only by the test in `python -m forecaster.backtest.calls`. Nothing is loaded weekly yet.
Checked on 1 January 2027.

| Source | Terms | What we ask for |
| --- | --- | --- |
| [Seattle Real Time Fire 911 Calls](https://data.seattle.gov/d/kzjm-xkqj) | Public domain | Calls per day |
| [San Francisco fire and medical calls](https://data.sf.gov/d/nuek-vuh3) | [PDDL](https://opendatacommons.org/licenses/pddl/1-0/), public domain | Calls per day |
| [NOAA GHCN-Daily](https://registry.opendata.aws/noaa-ghcn/) | Open, cite NOAA | Daily high, low and rain at one station per city |

- **Totals only.** The city files hold an address for each call. We never download those rows.
- **Late days.** The latest two days are left out, because they are still filling in.
- **Weather is what happened**, not what was forecast at the time.

## Medicaid and CHIP enrollment

[Terms](https://www.usa.gov/government-works): listed by the source as a U.S. government work. Checked on 25 December 2026.

- **Value.** People enrolled in Medicaid or the Children's Health Insurance Program, for 50 states and the District of Columbia.
- **Different from `medicaid_benefits`.** That series is quarterly spending, from BEA.
- **Delay.** 100 days after the month ends. August 2026 came out on 30 November.
- **Revisions.** Each month is published as preliminary, then updated a month later. We use the updated count where there is one, so a backtest will look slightly better than a live forecast.
- **Gaps.** Rhode Island reported zero for December 2024, so that month is left out. The source also has September 2013, which is left out because nothing follows it until 2017.
- **Not strictly comparable between states.** Footnotes say that some count anyone enrolled during the month or include people with limited benefits. Compare changes within a state.
- **Applications.** The same file counts new applications. They are not loaded, because many states report zeros or change what they count.
- **Pandemic.** States could not remove most people from Medicaid from March 2020 to March 2023, so enrollment rose and then fell for reasons unrelated to need.

## SNAP time limit waivers

Same terms as SNAP households. Checked on 25 December 2026.

- **What it is.** Adults without dependents can lose SNAP after three months unless they work. A state can have that limit waived everywhere or in some areas.
- **Value.** 1 for the whole state, 0.5 for part of it, 0 for none. The reports do not say how large a part is.
- **Format.** One PDF each fiscal quarter. The loader checks the states it reads against the counts printed in the report. File names vary, so known ones are listed in the code. Later ones are tried under the usual name, and the load reports a failure if a past quarter cannot be found.
- **Gaps.** 27 reports were found. None was found for April and July 2019, July 2020, April 2022 or April 2025. Montana has no value for October 2022, nor Montana and Alaska for January 2023, because the reports leave them out or list them twice.
- **Delay.** Treated as known once its quarter ends. Reports describe the start of the quarter but do not say when they were published, and some were corrected later.
- **Suspension.** From April 2020 to June 2023 the limit was suspended nationwide, so a waiver changed little.

## National SNAP rule changes

Kept by hand in `src/forecaster/events/snap_policy.csv` and loaded into `snap_policy_changes`. Each entry has the date it was announced, the date it started, and a link to the USDA or Federal Register document, except the 2020 suspension, which links to a copy of the USDA memo. `replaces` names an earlier change that was moved or cancelled before it began.

- Forecasts may use a change only from its announcement. Where that date is not confirmed, the start date is used, which is later.
- Proposed rules are left out until they are final.
- Many rules reach a household only when its benefits are next renewed, so the effect spreads over months after the start date.
- The list is not complete. It leaves out the reduced payments of early November 2025, which were reversed on 13 November.

## Not usable

**FRED.** Its [terms](https://fred.stlouisfed.org/legal/) prohibit storing its content in a database without written consent, and using it to develop AI or other software. Get the same series from the agency that publishes them.

## Sites that republish agency data

Checked on 25 December 2026. Use them to find out what exists, then load it from the agency.

- **[USAFacts](https://usafacts.org/terms-and-conditions).** Its own content is CC BY-SA 4.0, and it says the government figures it quotes are not under copyright.
- **[Our World in Data](https://ourworldindata.org/faqs).** Its own data is CC BY, but most of what it shows belongs to other providers with their own terms. It is mainly by country.
- **[Google Trends](https://developers.google.com/search/apis/trends).** The official API is open only to approved testers and covers the last five years. Do not scrape the website instead.

## Waiting for a way to get it

**Social Security disability workload.** Applications and decisions by state, monthly, at
[SSA](https://www.ssa.gov/disability/data/ssa-sa-mowl.htm), for legal aid groups. On 1 January 2027
the site refused automated requests ("Access Denied"), so a weekly load cannot fetch it. The files
would have to be downloaded by hand, or SSA asked for a way to fetch them.

**SNAP household sample.** USDA's [public use files](https://snapqcdata.net/datafiles) describe a sample of SNAP households each year since 1996, by state, including adults who could face the work time limit. The site refuses automated downloads, so the files have to be downloaded by hand. Commit only totals by state, never household rows.
