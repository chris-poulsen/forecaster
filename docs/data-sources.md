# Data sources

Terms were last checked on 24 December 2026. Check them again before building on a source.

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
| [211 help requests](https://data.wprdc.org/dataset/211-requests) | Outcome | Western Pennsylvania, January 2020 to August 2025, no longer updated | To be assessed |

## Data from organizations

Accept weekly totals only, never records about individual people. Keep the data out of this public repository, along with anything that identifies the organization without its written permission.

Run `python -m forecaster.pull` to download the three loaded sources into `data/`, which Git ignores.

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
- **Format.** `region`, `month`, `value`. It is monthly, so the weekly backtest cannot use it yet.
- **Delay.** In December 2026 the newest month was September, so allow about three months.
- **Revisions.** All figures can be revised, and the two newest months are marked preliminary or initial. Versions seen since December 2026 are kept in `snap_households_history`.
- **Breaks.** February 2019 is left out: a government shutdown moved its benefits into January. Changes in program rules also move the counts, apart from any event.
- **File.** The download's name changes with each release, so the loader finds it on the data page.
