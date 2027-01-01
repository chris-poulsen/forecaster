"""Check that the words quoted in each source are really there. Uses no AI.

Run ``python -m forecaster.assumptions.check_sources``. GitHub runs it on every pull request that
changes an assumption or its research. It needs the network, so the tests use made-up pages.

A quote that is not on its page fails the check. A page that will not open is only reported, because
many sites turn robots away. So is a scanned document, which is only a picture of its words. A
person should look at those.
"""

import gzip
import io
import re
import sys
import unicodedata
import urllib.request
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from html.parser import HTMLParser

from forecaster.assumptions.accuracy.score import Cited, Quote, cited, cited_before
from forecaster.assumptions.assumption import MONTHS, NUMBER, PERCENT, QUESTIONS, Answer, load_all

FOUND, MISSING, CLOSED = "found", "NOT ON THE PAGE", "could not open"
SECONDS = 60
MOST_BYTES = 60_000_000
SHORTEST = 15
"""Letters and digits in a quote. A shorter one could be on any page."""


@dataclass(frozen=True)
class Result:
    where: str
    publisher: str
    url: str
    status: str
    detail: str = ""


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs) -> None:
        self.hidden += tag in ("script", "style")

    def handle_endtag(self, tag) -> None:
        self.hidden -= tag in ("script", "style") and self.hidden > 0

    def handle_data(self, data) -> None:
        if not self.hidden:
            self.parts.append(data)


def page_text(content: bytes, kind: str) -> str:
    """Return the words of a web page or a PDF."""
    # Some sites compress a file without being asked to.
    if content.startswith(b"\x1f\x8b"):
        with gzip.GzipFile(fileobj=io.BytesIO(content)) as packed:
            content = packed.read(MOST_BYTES)
    if content.startswith(b"%PDF"):
        from pypdf import PdfReader

        text = " ".join(page.extract_text() for page in PdfReader(io.BytesIO(content)).pages)
        if len(plain(text)) < SHORTEST:
            raise ValueError("a scanned document with no words in it that a program can read")
        return text
    text = content.decode("utf-8", errors="replace")
    if "html" in kind or "<html" in text[:2000].lower():
        parser = _Text()
        parser.feed(text)
        # Joined with nothing, so that a link inside a word does not split it.
        return "".join(parser.parts)
    return text


def plain(text: str) -> str:
    """Return only letters, digits, points inside numbers and percent signs.

    Line breaks, hyphens and curly quotes differ between a page and a copy of its words.
    """
    text = unicodedata.normalize("NFKC", text).lower()
    text = re.sub(r"(?<!\d)\.|\.(?!\d)", "", text)
    return re.sub(r"[^a-z0-9.%]", "", text)


def quoted(passage: str, text: str) -> bool:
    """Say whether every part of a quote is on the page. An ellipsis splits it into parts."""
    parts = [plain(part) for part in re.split(r"\.\.\.|…", passage)]
    parts = [part for part in parts if part]
    page = plain(text)
    return bool(parts) and min(map(len, parts)) >= SHORTEST and all(p in page for p in parts)


def nearest(passage: str, text: str) -> str:
    """Return what the page says around the longest stretch it shares with a quote."""
    quote, page = plain(passage), plain(text)
    for size in range(len(quote), 0, -1):
        for start in range(len(quote) - size + 1):
            if (at := page.find(quote[start : start + size])) >= 0:
                return page[max(0, at - 40) : at + size + 40]
    return ""


def fetch(url: str) -> str:
    if not url.startswith("https://"):
        raise ValueError("only https links are opened")
    asked = urllib.request.Request(url, headers={"User-Agent": "forecaster-source-check"})
    with urllib.request.urlopen(asked, timeout=SECONDS) as response:
        content = response.read(MOST_BYTES + 1)
        kind = response.headers.get("Content-Type", "")
    if len(content) > MOST_BYTES:
        raise ValueError("the file is too large")
    return page_text(content, kind)


def unquoted(answer: Answer) -> list[str]:
    """Return the figures of an answer that are in none of its quotes, such as a worked-out one."""
    if QUESTIONS[answer.question].kind not in (NUMBER, PERCENT, MONTHS):
        return []
    words = " ".join(source.passage for source in answer.sources).replace(",", "")
    shown = {float(number) for number in re.findall(r"\d+(?:\.\d+)?", words)}
    shown |= {number * 1e6 for number in shown}
    figures = {"low": answer.low, "middle": answer.mid, "high": answer.high}
    return [name for name, value in figures.items() if value is not None and value not in shown]


def check(
    answers: Iterable[tuple[str, Answer | Cited]], read: Callable[[str], str]
) -> list[Result]:
    """Check every source of the answers, each given with where it is used."""
    pages: dict[str, str | Exception] = {}
    results = []
    for where, answer in answers:
        for source in answer.sources:
            if source.url not in pages:
                try:
                    pages[source.url] = read(source.url)
                except Exception as error:
                    pages[source.url] = error
            page = pages[source.url]
            if isinstance(page, Exception):
                status, detail = CLOSED, f"{type(page).__name__}: {page}"[:120]
            else:
                status = FOUND if quoted(source.passage, page) else MISSING
                detail = ""
                if status == MISSING:
                    near = nearest(source.passage, page)
                    detail = f"{source.passage} [closest: {near}]"
            results.append(Result(where, source.publisher, source.url, status, detail))
    return results


def everything() -> list[tuple[str, Answer]]:
    """Return every sourced answer in the repository, with where it is used."""
    found = []
    for assumption in load_all():
        found += [(f"{assumption.id}, {one.question}", one) for one in assumption.proposed]
        found += [
            (f"{assumption.id}, {one.answer.question} (research)", one.answer)
            for one in assumption.findings
        ]
    return found


def cited_by_scenarios() -> list[tuple[str, Cited]]:
    """Return the quote behind every scenario sized by a published estimate."""
    from forecaster.scenarios import load_all as load_scenarios

    return [
        (f"scenario, {one.id}", Cited((Quote(size.publisher, size.url, size.passage),)))
        for one in load_scenarios()
        if (size := one.estimate)
    ]


def cited_by_likelihoods() -> list[tuple[str, Cited]]:
    """Return the quotes behind how likely each what-if is."""
    from forecaster.scenarios import load_likelihoods

    return [
        (
            f"likelihood, {one.id}",
            Cited(tuple(Quote(s.publisher, s.url, s.passage) for s in one.sources)),
        )
        for one in dict.fromkeys(load_likelihoods().values())
    ]


def main() -> None:
    answers = everything()
    what_ifs = [*cited_by_scenarios(), *cited_by_likelihoods()]
    results = check([*answers, *cited(), *cited_before(), *what_ifs], fetch)
    for one in results:
        print(f"{one.status}: {one.where}: {one.publisher} {one.url} {one.detail}".rstrip())
    for where, answer in answers:
        if answer.sources and (names := unquoted(answer)):
            print(f"note: {where}: worked out, not quoted: {', '.join(names)}")
    counts = {
        status: sum(r.status == status for r in results) for status in (FOUND, MISSING, CLOSED)
    }
    print(", ".join(f"{count} {status}" for status, count in counts.items()))
    sys.exit(1 if counts[MISSING] else 0)


if __name__ == "__main__":
    main()
