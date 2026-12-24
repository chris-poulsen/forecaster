from datetime import UTC, datetime

import pytest

from forecaster.markets import InMemoryMarket
from forecaster.types import MarketQuote


def quote(day: int, probability: float) -> MarketQuote:
    return MarketQuote("test", "m1", "Will it?", probability, datetime(2024, 1, day, tzinfo=UTC))


def test_quote_never_comes_from_the_future():
    market = InMemoryMarket([quote(10, 0.6), quote(1, 0.2)])

    assert market.quote("m1", datetime(2024, 1, 5, tzinfo=UTC)).probability == 0.2
    assert market.quote("m1", datetime(2024, 1, 10, tzinfo=UTC)).probability == 0.6
    assert market.quote("m1", datetime(2023, 12, 31, tzinfo=UTC)) is None


def test_quote_rejects_impossible_probability_and_missing_time_zone():
    with pytest.raises(ValueError, match="probability"):
        quote(1, 1.2)
    with pytest.raises(ValueError, match="time zone"):
        MarketQuote("test", "m1", "Will it?", 0.5, datetime(2024, 1, 1))
