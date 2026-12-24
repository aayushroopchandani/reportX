"""Finds headings, either from the PDF's outline or from how the text looks."""

import re
from collections import Counter

from reportx.models import Heading, Line

BIG = 1.2               # big text is at least 1.2x the normal size
BOLD_MARGIN = 1         # bold headings can be this many points below the normal size
MAX_LINES = 4           # anything longer is a paragraph in big or bold text...
MAX_CHARS = 350         # ...but some headings are full questions, so allow long ones
LINE_GAP = 1.5          # lines further apart than 1.5x their size are separate headings
MIN_LETTERS = 4
RUNNING_PAGES = 2       # a page header repeats within this many pages...
RUNNING_HEIGHT = 3      # ...at the same height, give or take this many points...
TOP_OF_PAGE = 0.8       # ...and above this share of the page's highest line

# "5.6.1 ", "(a) ", "iv. ", "Table 6.10: "
NUMBERING = re.compile(
    r"^\W*((table|chart|figure|note)\s+)?(\d+(\.\d+)*|[a-z]|[ivx]+)[.):]*\s+", re.IGNORECASE
)
LIST_ITEM = re.compile(r"^\W*(\d+(\.\d+)*|[a-z]|[ivx]+)[.)]", re.IGNORECASE)
# A number like 23,407.56 means the line is a table row
FIGURE = re.compile(r"(^|[\s(])\d[\d,]*\.\d")
# Column names: "Particulars", "Sl. No. Name", "As at March 31, 2026", "FY 2025-26"
COLUMN_NAME = re.compile(
    r"^s[lr]?\.? ?no\b|^(particulars?|total|amount|as at|for the year ended"
    r"|((as (at|on)|for the (year|period|quarter) ended) )?(\d+ )?[a-z]+ (\d+, ?)?\d{4}(-\d+)?)\W*$",
    re.IGNORECASE,
)


def headings_from_outline(lines: list[Line], outline: list[tuple[str, int]]) -> list[Heading]:
    """Turn outline entries into headings by finding each title on its page."""
    positions: dict[int, list[int]] = {}
    for index, line in enumerate(lines):
        positions.setdefault(line.page, []).append(index)

    headings = []
    for title, page in outline:
        on_page = positions.get(page)
        if not on_page:         # the entry points to a page without text
            continue
        wanted = _letters(title)
        match = next((i for i in on_page if _same_start(_letters(lines[i].text), wanted)), None)
        first, after = (on_page[0], on_page[0]) if match is None else (match, match + 1)
        headings.append(Heading(title, page, first, after, "outline"))
    return sorted(headings, key=lambda heading: heading.first)


def headings_from_style(lines: list[Line]) -> list[Heading]:
    """Find lines that are bigger than normal text, or bold."""
    normal_size, normal_is_bold = _normal_style(lines)
    page_tops: dict[int, float] = {}
    for line in lines:
        page_tops[line.page] = max(line.y, page_tops.get(line.page, 0))

    def style(line: Line) -> str | None:
        if line.size >= normal_size * BIG:
            return "big"
        if line.bold and not normal_is_bold and line.size >= normal_size - BOLD_MARGIN:
            return "bold"
        return None

    headings = []
    last_seen: dict[str, Line] = {}
    index = 0
    while index < len(lines):
        first = index
        kind = style(lines[first])
        index += 1
        if kind is None:
            continue
        while index < len(lines) and style(lines[index]) == kind and _continues(lines[index - 1], lines[index]):
            index += 1

        title = " ".join(line.text for line in lines[first:index])
        if index - first > MAX_LINES or not _reads_like_heading(title):
            continue
        previous = last_seen.get(title)
        last_seen[title] = lines[first]
        near_top = lines[first].y >= page_tops[lines[first].page] * TOP_OF_PAGE
        if previous and near_top and _is_same_spot(previous, lines[first]):
            continue
        headings.append(Heading(title, lines[first].page, first, index, kind))
    return headings


def _normal_style(lines: list[Line]) -> tuple[float, bool]:
    """Return the size used by most of the text, and whether most text is bold."""
    letters_by_size: Counter[float] = Counter()
    bold_letters = 0
    for line in lines:
        letters_by_size[line.size] += len(line.text)
        bold_letters += len(line.text) * line.bold
    if not letters_by_size:
        return 0.0, False
    return letters_by_size.most_common(1)[0][0], bold_letters * 2 > letters_by_size.total()


def _continues(above: Line, below: Line) -> bool:
    """True if a heading wraps from the line above onto the line below."""
    gap = above.y - below.y
    return (
        above.page == below.page
        and above.size == below.size
        and 0.5 * above.size < gap <= LINE_GAP * above.size
        and above.text.isupper() == below.text.isupper()
        and not LIST_ITEM.match(below.text)
    )


def _reads_like_heading(title: str) -> bool:
    text = NUMBERING.sub("", title)
    letters = [char for char in text if char.isalpha()]
    return (
        len(letters) >= MIN_LETTERS
        and len(title) <= MAX_CHARS
        and len(letters) * 2 >= len(text.replace(" ", ""))    # at least half letters
        and not letters[0].islower()                          # starts mid-sentence
        and not FIGURE.search(text)
        and not COLUMN_NAME.match(text)
    )


def _is_same_spot(previous: Line, line: Line) -> bool:
    """True if a title is printed at the same height as on a page just before.

    Height matters: Eicher has "Opinion" on pages 196 and 197, and both are real.
    """
    return (
        0 < line.page - previous.page <= RUNNING_PAGES
        and abs(line.y - previous.y) <= RUNNING_HEIGHT
    )


def _letters(text: str) -> str:
    return "".join(char for char in text.casefold() if char.isalnum())


def _same_start(line: str, title: str) -> bool:
    return bool(line) and (title.startswith(line) or line.startswith(title))
