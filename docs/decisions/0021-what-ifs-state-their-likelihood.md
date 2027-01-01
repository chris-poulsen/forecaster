# 21. Each what-if states how likely it is

**Status:** Accepted, January 2027. Adds to [0008](0008-past-figures-size-scenarios.md) and [0018](0018-research-runs-in-the-owners-project.md).

## Context

A what-if line shows what an event could do, but not how likely the event is. The page asked a person to plan for each one or put it away, which few people are equipped to judge.

## Decision

- Every what-if has a researched likelihood: a low, middle and high percentage, a date it must happen by, and what exactly counts.
- It says how the number was reached, including which parts are only judgment. A guess is allowed if it is labelled as one. Each source is quoted, and the source check looks for the words.
- One likelihood covers an event, so two series cannot give the same recession different chances.
- Every line that is not the main forecast shows it. One without research says so.
- It is the chance that the event happens, not that the figures follow the line. It never changes a forecast, a size or a range.
- Nobody has to answer a what-if. Answering is optional, and Home no longer lists them as waiting.
- Claude researches them in the owner's project when asked, as in decision 18. Each has a date after which the page asks for a new look.

## Consequences

- The numbers can look more exact than they are. The page gives one number in a full sentence, then says how confident we are and why. The range is in the details, because two sets of percentages side by side confused the owner.
- They are not scored yet. Scoring them once their dates pass would show whether "40% likely" happens about 40% of the time.
- A saved what-if shows today's likelihood, not the one from the day it was saved.
- A what-if keeps only its title when saved, so renaming a suggestion loses its likelihood on older versions.
