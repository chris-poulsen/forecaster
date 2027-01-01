"""How likely each what-if is: a researched number, with what counts, by when and why.

Each file in ``likelihoods`` is about one event, and covers every scenario of that event, so that
two series cannot give it different chances. Claude researches them when the owner asks. They are
estimates for a person to weigh. They never change a forecast, and stay out of a scenario's
``version``, so a new estimate does not undo an earlier answer.
"""

import tomllib
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from forecaster.assumptions.assumption import SURE, Source
from forecaster.scenarios.scenario import Scenario, load_all

FOLDER = Path(__file__).with_name("likelihoods")
WORDS = ((5, "very unlikely"), (20, "unlikely"), (40, "less likely than not"))
WORDS += ((61, "could go either way"), (80, "likely"), (101, "very likely"))


@dataclass(frozen=True)
class Likelihood:
    id: str
    scenarios: tuple[str, ...]
    event: str
    """What has to happen for it to count, so that it can be checked afterwards."""
    by: date
    low: float
    """The smallest, likeliest and largest chance, in percent."""
    mid: float
    high: float
    sure: str
    how: str
    """How the number was reached, including what is only judgment."""
    would_change: str
    researched: date
    review: date
    sources: tuple[Source, ...]

    def __post_init__(self) -> None:
        if not 0 < self.low <= self.mid <= self.high < 100:
            raise ValueError(f"{self.id}: chances run from low to high, between 0 and 100%")
        if self.sure not in SURE:
            raise ValueError(f"{self.id}: say low, medium or high")
        if not self.sources or not self.scenarios:
            raise ValueError(f"{self.id}: needs a source and a scenario")
        if any(source.published > self.researched for source in self.sources):
            raise ValueError(f"{self.id}: a source is newer than the research")
        if not self.researched < self.review <= self.by:
            raise ValueError(f"{self.id}: review it after the research and before it ends")

    @property
    def short(self) -> str:
        return f"about {self.mid:g}% likely"

    @property
    def words(self) -> str:
        return next(words for below, words in WORDS if self.mid < below)

    def is_old(self, today: date) -> bool:
        return today >= self.review


def load(path: Path) -> Likelihood:
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    sources = tuple(Source(**source) for source in raw.pop("sources"))
    return Likelihood(id=path.stem, scenarios=tuple(raw.pop("scenarios")), sources=sources, **raw)


def load_likelihoods(folder: Path = FOLDER) -> dict[str, Likelihood]:
    """Return the likelihood of each scenario that has one, by the scenario's ID."""
    found: dict[str, Likelihood] = {}
    for path in sorted(folder.glob("*.toml")):
        one = load(path)
        for scenario in one.scenarios:
            if scenario in found:
                raise ValueError(f"{scenario} has two likelihoods")
            found[scenario] = one
    return found


def of_saved(series: str, title: str, scenarios: list[Scenario] | None = None) -> Likelihood | None:
    """Return the likelihood now of a what-if saved with a forecast, which keeps only its title."""
    known = load_likelihoods()
    for scenario in scenarios or load_all():
        if scenario.series == series and scenario.title == title:
            return known.get(scenario.id)
    return None
