"""The shared format for every data series, whatever its source or frequency."""

from forecaster.series.catalogue import CATALOGUE, Series
from forecaster.series.observations import for_state, from_outcomes, known_as_of, validate

__all__ = ["CATALOGUE", "Series", "for_state", "from_outcomes", "known_as_of", "validate"]
