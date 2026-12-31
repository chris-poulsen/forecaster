# 15. Redesign

## What

Reorganize the app around what a person comes to do, and give it a fresh look, without changing how any
forecast is made, tested or saved ([#103](https://github.com/chris-poulsen/forecaster/issues/103)).

The brief, from Chris on 31 December 2026: rethink the organization around user stories, in three parts.
**Learn** looks at past trends, events and links. **Research** makes unknown areas stronger, with a
Claude plan or an agent. **Forecast** is a clear, easy workflow for a person or an agent. Add a modern
look with icons, a header that stays in view, shading under the pointer and tooltips. Keep what works.

## Why

The menu had grown to 12 pages, one for each feature. Up to 14 decisions waited in four separate places,
and preparing one forecast meant moving between three pages. A reload lost the chosen state, and a link
could not point to a part of a forecast.

## What happened

**31 December 2026, walkthrough and direction.** Every page was opened in a browser on real public data,
followed by six user journeys and clickable mock-ups. Chris decided to stay on Streamlit, to design for
the owner first until other people use the app, to use the five forecast steps, and to leave approvals
open to every visitor for now.

**31 December 2026, built.**

- Four places replace the 12 menu entries. No page was lost, and old addresses still work. The app now
  opens on Home, which lists every waiting decision. The old first page is Trends, in Learn.
- A forecast is one page with five steps. The number and chart stay in view while the step changes.
- Assumptions were split. The evidence is in Research, least certain first. The decision is in the
  forecast it changes, beside a preview of its effect.
- The state and the step are in the address.
- A rule date that was replaced says so on every page that lists it, and no longer counts as still to
  come. Before, the mark was cut off on Events and missing from Stories.
- The app has a logo: three paths opening from one point, for the futures that could follow today.
- The font is served by the app itself, so a visit tells no other site.

| Before | After |
| --- | --- |
| ![The first page before](../images/redesign/before-overview.png) | ![Home](../images/redesign/after-home.png) |
| ![A forecast before](../images/redesign/before-forecast.png) | ![Weighing a change in a forecast](../images/redesign/after-forecast.png) |
| ![Assumptions before](../images/redesign/before-assumptions.png) | ![Open questions](../images/redesign/after-questions.png) |
| ![Phone before](../images/redesign/before-phone.png) | ![Home on a phone](../images/redesign/after-phone.png) |

Learned: Streamlit has no setting for a header that stays in view, a narrow icon menu or whole rows that
can be chosen. These rest on styles that name parts of Streamlit's page, so an upgrade can break them,
and no automatic test would notice.

**31 December 2026, merged ([PR 106](https://github.com/chris-poulsen/forecaster/pull/106)).** On the
live app, Streamlit's own buttons sat under the new header, and a result kept from the old version could
stop Home and Events after the update. Neither showed on a local copy started afresh. The buttons now
have a strip of their own, and an update clears what was kept.

## Where it stands

Built and merged. Left for later: sign-in or limits on who can approve, a design for people
other than the owner, and a faster separate web app if Streamlit becomes the limit.
