"""The source check, on made-up pages. Nothing here calls the network."""

from dataclasses import replace
from datetime import UTC, date, datetime

import pytest

from forecaster.assumptions import Answer, Source, check_sources
from forecaster.assumptions.check_sources import CLOSED, FOUND, MISSING, check, page_text, quoted

PAGE = b"""<html><style>p {margin: 3.0}</style><body><p>We project coverage los&shy;ses of between
<b>3.0</b> and 7.0&nbsp;million \xe2\x80\x9cexpansion\xe2\x80\x9d enrollees.</p>
<script>var hidden = "about 9 million more people";</script></body></html>"""
SOURCE = Source("P", "https://example.org/a", date(2026, 3, 1), "between 3.0 and 7.0 million")
ANSWER = Answer(
    "share", "x", "researched", date(2026, 3, 1), "x", datetime(2026, 3, 2, tzinfo=UTC),
    mid=5, low=3, high=7, sources=(SOURCE,),
)  # fmt: skip


@pytest.mark.parametrize(
    ("passage", "there"),
    [
        ('coverage losses of between 3.0 and 7.0 million "expansion" enrollees', True),
        ("We project coverage losses ... 7.0 million “expansion” enrollees", True),
        ("coverage losses of between 30 and 70 million", False),
        ("coverage losses of between 3.0 and 8.0 million", False),
        ("about 9 million more people", False),
        ("7.0 million", False),
        ("", False),
    ],
)
def test_only_words_on_the_page_count(passage, there):
    assert quoted(passage, page_text(PAGE, "text/html")) == there


def test_a_wrong_quote_fails_and_a_closed_page_is_reported():
    wrong = replace(SOURCE, passage="about 12 million will lose coverage")
    closed = replace(SOURCE, url="https://example.org/closed")
    opened = []

    def read(url):
        opened.append(url)
        if url == closed.url:
            raise OSError("403")
        return page_text(PAGE, "text/html")

    answer = replace(ANSWER, sources=(SOURCE, wrong, closed))
    results = check([("here", answer)], read)

    assert [one.status for one in results] == [FOUND, MISSING, CLOSED]
    assert len(opened) == 2


def test_a_worked_out_figure_is_named():
    assert check_sources.unquoted(ANSWER) == ["middle"]


def test_only_https_is_opened():
    with pytest.raises(ValueError, match="https"):
        check_sources.fetch("file:///etc/passwd")


def test_a_missing_quote_shows_the_closest_words_on_the_page():
    from forecaster.assumptions import check_sources

    page = "Before that, about 53,200 people would be eligible in 2024."
    near = check_sources.nearest("52,300 people would be eligible", page)
    assert "53200peoplewouldbeeligible" in near


def test_a_pdf_sent_as_text_is_decoded():
    import base64
    import io

    from pypdf import PdfWriter

    from forecaster.assumptions import check_sources

    writer, file = PdfWriter(), io.BytesIO()
    writer.add_blank_page(200, 200)
    writer.write(file)
    sent = b'{"file": "' + base64.b64encode(file.getvalue()) + b'"}'
    with pytest.raises(ValueError, match="scanned document"):
        check_sources.page_text(sent, "application/json")
