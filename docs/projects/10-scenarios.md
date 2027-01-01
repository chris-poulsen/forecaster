# 10. Scenarios

## What

AI suggests what-ifs to compare with the base case, past SNAP figures set their size, and a person
answers each one in the app. How it works: [saved forecasts](../forecasts.md#scenarios).

## Why

The [story test](08-events-and-stories.md) wrongly expected another COVID-19 surge whenever that
story was active. What followed COVID-19 is still worth knowing if another pandemic comes. A
scenario keeps it available without putting it in the base case.

## What happened

**28 December 2026, first three suggestions**
([#53](https://github.com/chris-poulsen/forecaster/issues/53)). A recession and another pandemic
are upsides, and a longer fall after the 2025 SNAP law is a downside. Answers, including "I don't
expect this" and the reason, are kept.

**A warning about the base case.** It assumes nothing changes, but SNAP fell 12.6% in the year to
September 2026, and in every month of it. The downside may be likelier than the base case. No tested
method handles this yet.

**1 January 2027, how likely each one is**
([#119](https://github.com/chris-poulsen/forecaster/issues/119)). Every what-if now states a
researched chance: another pandemic about 4%, a recession about 30%, the USDA eligibility rule about
40%, and a further SNAP fall about 50%. The last two are mostly judgment. Answering a what-if is now
optional. The
SNAP figure was first put at 60%, using a 2027 start for new state costs that a December 2026 law had
already moved to 2029 ([decision 21](../decisions/0021-what-ifs-state-their-likelihood.md)).

**1 January 2027, every what-if on one chart** ([#121](https://github.com/chris-poulsen/forecaster/issues/121)).
The step now draws them all at once, up to five, each in its own color and with its chance beside the
line. The one being edited is thicker and keeps its range. Effects are not added together. The axis of
this chart does not start at zero, so that the lines can be told apart.

## Where it stands

| Part | Status |
| --- | --- |
| Six suggestions (four SNAP, two unemployment), answers and saving | Built |
| A researched likelihood on each | Built. Not scored yet |
| Planned scenarios added to each new forecast | Built. The weekly load runs this step |
| Suggestions on a schedule | Not built. Needs a paid Claude API key |
| Scenarios in a person's own words | Not built |
| A base case that follows a clear trend | Not built |
