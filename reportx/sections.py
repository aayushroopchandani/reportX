"""Splits a report into sections, so we know which text belongs to which heading."""

from pathlib import Path

from reportx.headings import headings_from_outline, headings_from_style
from reportx.models import Heading, Line, Section
from reportx.pdf_reader import count_pages, read_lines, read_outline

MIN_OUTLINE_ENTRIES_PER_PAGE = 0.2      # a thinner outline misses too much to rely on
PAGE_START_CHARS = 300


def read_sections(pdf_path: str | Path) -> tuple[list[Line], list[Section]]:
    """Read a PDF and return its lines and its sections."""
    lines = read_lines(pdf_path)
    outline = read_outline(pdf_path)
    if len(outline) >= count_pages(pdf_path) * MIN_OUTLINE_ENTRIES_PER_PAGE:
        headings = headings_from_outline(lines, outline)
    else:
        headings = headings_from_style(lines)
    return lines, build_sections(lines, headings)


def build_sections(lines: list[Line], headings: list[Heading]) -> list[Section]:
    """Give each heading the text up to the next heading.

    A page without any heading also gets a "page_start" section, titled with its
    first 300 characters. It covers only that page, and it overlaps the section
    that runs through the page.
    """
    sections = []
    ends = [heading.first for heading in headings[1:]] + [len(lines)]
    for heading, end in zip(headings, ends):
        end_page = lines[max(end, heading.after) - 1].page
        sections.append(Section(
            heading.title, heading.page, end_page, heading.after, end, heading.source
        ))
    sections.extend(_page_starts(lines, {heading.page for heading in headings}))
    return sorted(sections, key=lambda section: (section.page, section.start))


def section_text(lines: list[Line], section: Section) -> str:
    return "\n".join(line.text for line in lines[section.start:section.end])


def _page_starts(lines: list[Line], pages_with_heading: set[int]) -> list[Section]:
    sections = []
    start = 0
    while start < len(lines):
        page = lines[start].page
        end = start
        while end < len(lines) and lines[end].page == page:
            end += 1
        if page not in pages_with_heading:
            title = " ".join(line.text for line in lines[start:end])[:PAGE_START_CHARS]
            sections.append(Section(title, page, page, start, end, "page_start"))
        start = end
    return sections
