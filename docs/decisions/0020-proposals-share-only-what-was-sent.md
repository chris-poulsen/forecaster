# 20. A proposal shares only what its sender chose to send

**Status:** Accepted, January 2027. Adds to [0011](0011-uploads-are-not-stored.md).

## Context

People can change their own copy of a forecast, and nothing of it is stored. Some of those changes would help everyone. The app is public and has no sign-in, so anyone can send one, and everyone can read what was sent.

## Decision

- One change at a time is sent, after the page shows what will be shared: its name, size, range, dates, the reasons for and against, and the sender's name or initials. Uploaded figures and the rest of the copy are never sent.
- It becomes an ordinary assumption. It is marked as judgment, says that nobody checked its size, and changes no shared forecast until a person approves it.
- Words with links, code or formatting are refused, because everyone sees them.
- The same change is listed once, and at most 20 can wait for a decision.
- Only counts and amounts by state can be proposed, as for other assumptions.

## Consequences

- The app now stores words that a visitor typed. The page asks them not to name other people, but nothing checks that.
- Names are not checked, and the sender can approve their own proposal. Sign-in is needed before the app is shared widely.
- The app cannot delete a proposal. Declining keeps it on the list, so removing one means deleting its row in `assumption_proposals`.
- An own change is a share of the forecast, while an assumption is a share of the last figure before it starts. The two can differ slightly.
