# Projects

What has been done, why, what happened and where each effort stands. For individual tasks, see
[Issues](https://github.com/chris-poulsen/forecaster/issues) and
[Milestones](https://github.com/chris-poulsen/forecaster/milestones).

## Status

Last updated 1 January 2027.

| Project | Status | Next step |
| --- | --- | --- |
| [1. Foundation](01-foundation.md) | Done | None |
| [2. Public data pipeline](02-public-data.md) | Built. Loads from `main` run by hand | Confirm the first scheduled load |
| [3. Data explorer app](03-explorer-app.md) | Built and deployed | None recorded |
| [4. Test the idea on real events](04-test-on-real-events.md) | In progress: data loaded, test not run | [#5](https://github.com/chris-poulsen/forecaster/issues/5) |
| [5. Markets and scenario app](05-markets-and-scenarios.md) | Not started, apart from groundwork | Depends on project 4 |
| [6. Broaden the data](06-broaden-the-data.md) | In progress | Add related programs and older state rules |
| [7. Forecast SNAP](07-forecast-snap.md) | First backtest run; no model is good enough yet | Measure how many people each rule change reaches |
| [8. Events and stories](08-events-and-stories.md) | In progress. Four stories approved, and a first test found they do not improve the forecast. The ledger now lists every kind of event | Check the news trial's labels, then decide on a weekly feed |
| [9. Forecast IDs](09-forecast-ids.md) | Built. F-0001 saved 28 December | Score forecasts against real figures |
| [10. Scenarios](10-scenarios.md) | Six suggestions built, each with a likelihood | Suggest them on a schedule |
| [11. More than one forecast series](11-more-series.md) | Built: unemployment rate saved on Databricks, claims and personal income added | Run the weekly load to save the new two |
| [12. Many series and your own data](12-many-series.md) | In progress: library, compare, a page per forecast, one method, uploads, plans, tests of public data and Claude's assessment built | Try Claude's assessment with a real key |
| [13. Suggested data sources](13-suggested-sources.md) | Built: three suggestions wait for approval | Run the weekly load, approve, and run it again |
| [14. Base forecasts, events and assumptions](14-forecast-ecosystem.md) | In progress. Every suitable series has a base forecast, approved assumptions can change it, and events that repeat and links between series are tested. People can change their own copy and propose a change for everyone | Score assumptions on their review date |
| [15. Redesign](15-redesign.md) | Built and merged | Use it, then design around the first people who are not the owner |
| [16. Guided tour](16-guided-tour.md) | Built, waiting for review | Try it on the hosted app |
| [17. Plain language and explained forecasts](17-plain-language.md) | Built, waiting for review | Read the hosted app as a first-time visitor |
| [18. Expand data in the tool](18-expand-data.md) | Started: planned, nothing built | Ask organizations what they need, and keep figures by county |

```mermaid
flowchart LR
    A[1. Foundation] --> B[2. Public data]
    B --> C[3. Explorer app]
    B --> D[4. Test on real events]:::current
    D --> E[5. Markets and scenarios]
    C --> E
    B --> F[6. Broaden the data]:::current
    F --> G[7. Forecast SNAP]:::current
    G --> H[8. Events and stories]:::current
    G --> I[9. Forecast IDs]:::current
    I --> J[10. Scenarios]:::current
    J --> K[11. More series]:::current
    K --> L[12. Many series, own data]:::current
    B --> M[13. Suggested sources]:::current
    K --> N[14. Base forecasts and assumptions]:::current
    H --> N
    N --> O[15. Redesign]:::current
    O --> P[16. Guided tour]
    O --> Q[17. Plain language]
    M --> R[18. Expand data]:::current
    L --> R
    classDef current stroke-width:3px
```

## Updating these pages

Update a page when a milestone or major feature lands, not for every commit. Do it in the same
pull request as the work.

- Keep the four headings: **What**, **Why**, **What happened** and **Where it stands**.
- Add to **What happened** with the date and a link to the pull request. Include what went wrong
  and what was learned.
- Update the status table above.
