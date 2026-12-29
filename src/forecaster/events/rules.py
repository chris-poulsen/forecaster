"""Turn federal nutrition rules into events, from the Federal Register.

Source: the Federal Register API, which needs no key. It covers rules and proposed rules from
the Food and Nutrition Service, which runs SNAP, WIC and school meals. Guidance, memos, laws and
court orders are not in it, and many recent SNAP changes came that way.
"""

import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import urlencode

from forecaster.download import download

FIELDS = ("document_number", "publication_date", "effective_on", "type", "action", "title")
PER_PAGE = 1000
"""The most the API returns at once. It has well under this many since 1994."""

URL = "https://www.federalregister.gov/api/v1/documents.json?" + urlencode(
    [
        ("conditions[agencies][]", "food-and-nutrition-service"),
        ("conditions[type][]", "RULE"),
        ("conditions[type][]", "PRORULE"),
        ("order", "oldest"),
        ("per_page", PER_PAGE),
        *(("fields[]", field) for field in FIELDS),
    ]
)

HOUSEKEEPING = re.compile(
    r"correction|correcting|technical amendment|comment period|approval of information collection"
    r"|notification of approval|public meeting|confirmation of effective date",
    re.IGNORECASE,
)
"""Notices about a rule that change nothing in it. An interim rule "with comment period" or a
"request for comments" is a real rule, so those words are removed before looking."""

DELAY = re.compile(r"delay of (effective|implementation)", re.IGNORECASE)
REAL_DESPITE = re.compile(r"\bwith (?:a )?comment period", re.IGNORECASE)
PROGRAMS = (
    (re.compile(r"Supplemental Nutrition Assistance Program(?: \(SNAP\))?", re.IGNORECASE), "SNAP"),
    (
        re.compile(
            r"Special Supplemental Nutrition Program for "
            r"Women, Infants,? and Children(?: \(WIC\))?",
            re.IGNORECASE,
        ),
        "WIC",
    ),
)


@dataclass(frozen=True)
class Rule:
    id: str
    """The Federal Register's document number."""
    published: date
    starts: date
    """The day it takes effect, as first published. A court or a later rule can change that. For
    a proposal, which has no such day, it is the day of publication."""
    kind: str
    """``final``, ``proposed``, ``withdrawn`` or ``delayed``."""
    title: str

    @property
    def link(self) -> str:
        return f"https://www.federalregister.gov/d/{self.id}"


def fetch(path: Path) -> Path:
    return download(URL, path)


def _kind(row: dict) -> str | None:
    """Say what a document does, or None if it is housekeeping."""
    words = f"{row['action'] or ''} {row['title']}"
    if DELAY.search(words):
        return "delayed"
    if HOUSEKEEPING.search(REAL_DESPITE.sub("", words)):
        return None
    if "withdraw" in words.lower():
        return "withdrawn"
    return "proposed" if row["type"] == "Proposed Rule" else "final"


def _title(title: str) -> str:
    for pattern, short in PROGRAMS:
        title = pattern.sub(short, title)
    return " ".join(title.split())


def parse(document: dict, as_of: date | None = None) -> list[Rule]:
    """Return the rules in order of publication, without corrections and other housekeeping.

    With ``as_of``, only rules published by that date are used.
    """
    rows = document["results"]
    if len(rows) != document["count"]:
        raise ValueError(f"only {len(rows)} of {document['count']} rules were returned")
    rules = {}
    for row in rows:
        missing = [field for field in FIELDS if field not in row]
        if missing or not row["title"] or not row["publication_date"]:
            raise ValueError(f"a rule is missing {missing or 'its title or date'}")
        published, kind = date.fromisoformat(row["publication_date"]), _kind(row)
        if kind is None or (as_of is not None and published > as_of):
            continue
        starts = published
        if kind == "final" and row["effective_on"]:
            starts = date.fromisoformat(row["effective_on"])
        rules[row["document_number"]] = Rule(
            row["document_number"], published, starts, kind, _title(row["title"])
        )
    return sorted(rules.values(), key=lambda rule: (rule.published, rule.id))


def load(path: Path, as_of: date | None = None) -> list[Rule]:
    return parse(json.loads(path.read_text(encoding="utf-8")), as_of)
