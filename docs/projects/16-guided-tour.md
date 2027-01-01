# 16. Guided tour

## What

A **Take a tour** button, for people and agents, that walks through the app and ends on how it works
underneath. The [design](../guided-tour.md) has the stops, the choice of tool and the tests that keep
it current.

## Why

The app is a demonstration. Since the [redesign](15-redesign.md) it is organized around what a person
comes to do, and a new visitor should see that, and the work behind it, without being shown around.

The brief, from Chris on 1 January 2027: a tour that any user or agent can take, focused on the most
impressive and visual parts, ending on the technical documentation, and kept up to date as the app
changes.

## What happened

**1 January 2027, design.** Streamlit 1.69 has no built-in tour that we found. A third-party component
cannot move between pages. A trial of our own card worked on desktop and phone.

**1 January 2027, built.** Nine stops, the **Take a tour** button, [a text version](../tour.md), an
**Under the hood** section on How it works, and tests that fail when a stop loses what it points at or a
new page has no decision. All stops were walked through in a browser on desktop, phone and dark mode.

## Where it stands

Built, waiting for review. Next: try it on the hosted app.
