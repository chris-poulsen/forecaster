"""Find past events that resemble a target event."""

import math
from collections.abc import Iterable
from dataclasses import dataclass

from forecaster.types import Event

SEVERITY_SCALE = 0.25
"""Severity gap at which similarity falls to about 37%."""

OTHER_REGION_WEIGHT = 0.5
"""Similarity multiplier for events that happened in a different region."""


@dataclass(frozen=True)
class SimilarEvent:
    event: Event
    similarity: float


def similarity(target: Event, other: Event) -> float:
    """Score how alike two events are, from 0 (unrelated) to 1 (same kind, size and place)."""
    if target.category != other.category:
        return 0.0
    score = math.exp(-abs(target.severity - other.severity) / SEVERITY_SCALE)
    return score if target.region == other.region else score * OTHER_REGION_WEIGHT


def find_similar(target: Event, candidates: Iterable[Event], limit: int) -> list[SimilarEvent]:
    """Return up to ``limit`` events of the target's category, most similar first."""
    scored = [
        SimilarEvent(event, similarity(target, event))
        for event in candidates
        if event.id != target.id and event.category == target.category
    ]
    return sorted(scored, key=lambda s: (-s.similarity, s.event.id))[:limit]
