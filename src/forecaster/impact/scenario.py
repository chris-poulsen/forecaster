"""Combine how likely an event is with what it would do."""

from dataclasses import dataclass

from forecaster.types import Impact, MarketQuote


@dataclass(frozen=True)
class Scenario:
    """An upcoming event, its market probability and its estimated impact."""

    quote: MarketQuote
    impact: Impact
    weeks: int

    @property
    def expected_lift(self) -> float:
        """Average change across both outcomes, assuming no change if it does not happen."""
        return self.quote.probability * self.impact.mean

    def describe(self) -> str:
        """Explain the scenario in plain English."""
        return (
            f"{self.quote.question} The market says {self.quote.probability:.0%}. "
            f"If it happens, demand would be about {self.impact.mean:+.0%} against normal "
            f"for {self.weeks} weeks (range {self.impact.low:+.0%} to {self.impact.high:+.0%}, "
            f"from {len(self.impact.similar_event_ids)} similar past events)."
        )
