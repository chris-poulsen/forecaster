from datetime import date

from forecaster.events import find_similar
from forecaster.types import Event


def event(id: str, category: str = "storm", region: str = "North", severity: float = 0.5) -> Event:
    return Event(id, category, region, date(2020, 1, 1), severity)


def test_find_similar_prefers_same_place_and_size():
    target = event("target")
    candidates = [
        target,
        event("far", region="South"),
        event("bigger", severity=0.7),
        event("same"),
        event("other-kind", category="festival"),
    ]

    matches = find_similar(target, candidates, limit=10)

    assert [m.event.id for m in matches] == ["same", "far", "bigger"]
    assert matches[0].similarity == 1.0


def test_find_similar_respects_limit():
    candidates = [event(str(n)) for n in range(5)]

    assert len(find_similar(event("target"), candidates, limit=2)) == 2
