"""The two approvals a story needs before a forecast may use it.

A reviewer approves that the story is logical. Separately, whoever asks for a forecast approves
its use in that forecast. Approvals are only ever added, never changed, so undoing one adds
another that says no. ``store`` keeps them.
"""

import hashlib
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from forecaster.stories.phases import phases
from forecaster.stories.story import Story


@dataclass(frozen=True)
class Approval:
    story: str
    version: str
    """What was approved. A change of phase or channel makes a new version."""
    reviewer: str
    decided: datetime
    approved: bool
    forecast: str | None = None
    """The forecast it applies to, or None for the approval of the story itself."""
    comment: str = ""

    def __post_init__(self) -> None:
        if not self.reviewer.strip():
            raise ValueError("an approval needs a reviewer")
        if self.decided.tzinfo is None:
            raise ValueError("an approval needs a time zone")


def version(story: Story, as_of: datetime) -> str:
    """Identify what a reviewer is asked to judge: the title, the phases and the channels.

    Routine events do not change it, so they join an approved story without a new review.
    """
    found = [(phase.name, phase.starts) for phase in phases(story, as_of.date())]
    text = repr((story.title, found, story.channels))
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def latest(
    approvals: Iterable[Approval], story: Story, as_of: datetime, forecast: str | None = None
) -> Approval | None:
    """Return the last decision about the story by ``as_of``, whichever version it was about."""
    made = [
        approval
        for approval in approvals
        if approval.story == story.id
        and approval.forecast == forecast
        and approval.decided <= as_of
    ]
    return max(made, key=lambda approval: approval.decided, default=None)


def is_approved(
    approvals: Iterable[Approval], story: Story, as_of: datetime, forecast: str | None = None
) -> bool:
    """Say whether the story was approved on ``as_of``, and for ``forecast`` if one is given.

    A forecast needs both approvals.
    """
    current = version(story, as_of)
    approvals = list(approvals)
    decisions = [latest(approvals, story, as_of, needed) for needed in {None, forecast}]
    return all(
        decision is not None and decision.approved and decision.version == current
        for decision in decisions
    )
