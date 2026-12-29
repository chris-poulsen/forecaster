# 12. A person approves each suggested source before it loads

**Status:** Proposed, December 2026

## Context

An agent can find more public data than anyone wants loaded. Each source brings terms to follow,
a file to keep working and a chance of storing something that should not be stored.

## Decision

- A suggestion is a file in the repository that answers four questions: public, free to reuse, free
  of personal data and likely to help a forecast. It reaches the app only through a merged pull
  request.
- A person approves or turns down each one in the app. The weekly load downloads only those whose
  latest answer is yes, about the version that exists now.
- One shared reader takes only a state, a date and one figure from a `.gov` file, and refuses two
  rows for the same state and period.
- An approved series is not used in a forecast until a test shows that it helps.

## Consequences

- A new source of this shape needs no new code, and cannot bring records about people.
- Other shapes, such as several files or yearly figures, need the reader extended.
- The app has no sign-in, so anyone who can open it can answer. The most they can do is start or
  stop loading a file that was already reviewed and merged.
- Suggestions are written during development. Arriving on a schedule needs a paid Claude API key.
