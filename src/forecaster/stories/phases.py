"""Work out a story's phases from its events, by fixed rules.

The rules never look ahead: the phase on any day depends only on events that had happened and
were public by that day. So a phase worked out today for a past date is the one these rules
would have given at the time. The choice of story and events still has hindsight, because they
were picked later (see ``Story.drafted``).

- The first event starts the ``emerging`` phase.
- One binding decision, or two events in a row that point the same way within
  ``CONFIRM_DAYS``, makes a story ``escalating`` or ``easing``.
- ``escalating`` becomes ``sustained`` after ``SETTLE_DAYS`` without a new sign either way.
- A story is ``dormant`` once it is declared over, or after ``FADE_DAYS`` without a new sign.
  A later bad sign starts it again.
"""

from dataclasses import dataclass
from datetime import date, timedelta

from forecaster.stories.story import NATIONAL, Story, StoryEvent

CONFIRM_DAYS = 60
SETTLE_DAYS = 60
FADE_DAYS = 365
"""First guesses, set while drafting the COVID-19 story. Check them on others before trusting
them, and change them for every story at once, never to improve one."""

LEADS_TO = {"worse": "escalating", "better": "easing", "over": "dormant"}


@dataclass(frozen=True)
class Phase:
    name: str
    starts: date
    because: tuple[str, ...]
    """The ids of the events that caused it. Empty when it followed from a lack of events."""


def _after_quiet(current: str, since: date, until: date) -> list[Phase]:
    """Return the changes caused by having no new sign from ``since`` to ``until``."""
    changes = []
    settles, fades = (since + timedelta(days=days) for days in (SETTLE_DAYS, FADE_DAYS))
    if current == "escalating" and settles <= until:
        changes.append(Phase("sustained", settles, ()))
    if current != "dormant" and fades <= until:
        changes.append(Phase("dormant", fades, ()))
    return changes


def _next_phase(current: str, event: StoryEvent, previous: StoryEvent) -> Phase | None:
    """Return the phase that ``event`` leads to, or None if it changes nothing."""
    target = LEADS_TO[event.signal]
    if target == current or (current == "dormant" and event.signal != "worse"):
        return None
    if event.binding or event.signal == "over":
        return Phase(target, event.counts_from, (event.id,))
    gap = event.counts_from - previous.counts_from
    if previous.signal == event.signal and gap <= timedelta(days=CONFIRM_DAYS):
        return Phase(target, event.counts_from, (previous.id, event.id))
    if current == "dormant":
        return Phase("emerging", event.counts_from, (event.id,))
    return None


def phases(story: Story, as_of: date, region: str = NATIONAL) -> list[Phase]:
    """Return the phases in ``region`` as they were known on ``as_of``, oldest first.

    A phase that starts after ``as_of`` had already been announced, such as an emergency with a
    set end date. National events count everywhere, and a state's own events only there.
    """
    signs = sorted(
        (
            event
            for event in story.known_as_of(as_of)
            if event.signal != "none" and event.region in (NATIONAL, region)
        ),
        key=lambda event: (event.counts_from, event.id),
    )
    if not signs:
        return []
    first = signs[0]
    found = [Phase("emerging", first.counts_from, (first.id,))]
    if first.binding and first.signal == "worse":
        found = [Phase("escalating", first.counts_from, (first.id,))]
    for previous, event in zip(signs, signs[1:], strict=False):
        # Quiet that has not happened yet cannot be known.
        until = min(event.counts_from - timedelta(days=1), as_of)
        found += _after_quiet(found[-1].name, previous.counts_from, until)
        change = _next_phase(found[-1].name, event, previous)
        if change:
            found.append(change)
    return found + _after_quiet(found[-1].name, signs[-1].counts_from, as_of)
