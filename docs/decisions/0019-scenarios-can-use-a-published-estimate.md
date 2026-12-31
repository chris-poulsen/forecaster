# 19. A scenario can use a published estimate

**Status:** Accepted, December 2026. Adds to [0008](0008-past-figures-size-scenarios.md).

## Context

Scenarios took their size only from past cases. In November 2026 USDA proposed ending a policy that lets states raise SNAP's income and savings limits. It has never been ended before, so there is no past case, and it is not final, so it cannot be an approved assumption in the base. USDA puts the loss at 16.9% of households. In our test of nine past events, published estimates cut the average miss from 19.5% to 12.9%.

## Decision

- A scenario has either past cases or one published estimate, never both.
- The estimate holds the exact quote, which must contain the figure. The source check looks for it.
- The range is half to one and a half times the size, the same assumption as for a single past case.
- States the event would not reach do not change. The others carry the whole effect.

## Consequences

- Proposed laws and rules can be shown beside a forecast before they are final.
- The size cannot be checked against past figures, and the app says so.
- One estimate can be badly wrong. All three SNAP cuts in our test were at least twice as large as estimated, which is outside this range.
- If the rule becomes final with a start date, it should move to an assumption, linked with `overlaps`.
