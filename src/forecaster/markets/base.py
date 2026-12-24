"""The interface every prediction-market connector implements."""

from collections.abc import Iterable
from datetime import datetime
from typing import Protocol

from forecaster.types import MarketQuote


class MarketSource(Protocol):
    """A provider of market probabilities.

    Check a provider's data terms before adding a connector for it. Some prohibit
    machine-learning use without written permission.
    """

    def quote(self, market_id: str, as_of: datetime) -> MarketQuote | None:
        """Return the latest quote at or before ``as_of``, or None if there is none."""
        ...


class InMemoryMarket:
    """A market source backed by a list of quotes, for tests and examples."""

    def __init__(self, quotes: Iterable[MarketQuote]) -> None:
        self._quotes = sorted(quotes, key=lambda q: q.as_of)

    def quote(self, market_id: str, as_of: datetime) -> MarketQuote | None:
        known = [q for q in self._quotes if q.market_id == market_id and q.as_of <= as_of]
        return known[-1] if known else None
