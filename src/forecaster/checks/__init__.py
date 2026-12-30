"""Checks that decide whether a kind of event that repeats has a real effect on a series.

The full rules are in ``docs/forecast-ecosystem.md``. The reasons in ``library`` were written before
any result was seen.
"""

from forecaster.checks.cases import Case, find
from forecaster.checks.link import Link, load_all
from forecaster.checks.score import CHECKS, Check, Scorecard, run

__all__ = ["CHECKS", "Case", "Check", "Link", "Scorecard", "find", "load_all", "run"]
