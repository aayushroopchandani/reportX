"""The data shapes that the other files pass to each other."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Line:
    """One line of text, with how it looks and where it sits."""

    page: int       # PDF page number, counting from 1
    text: str
    size: float     # font size in points
    bold: bool      # True only if every letter is bold
    y: float        # distance from the bottom edge of the page


@dataclass(frozen=True, slots=True)
class Heading:
    """A heading that takes up lines[first:after] of the report."""

    title: str
    page: int
    first: int
    after: int
    source: str     # how we found it: "outline", "big" or "bold"


@dataclass(frozen=True, slots=True)
class Section:
    """A heading and the text under it, which is lines[start:end] of the report."""

    title: str
    page: int
    end_page: int
    start: int
    end: int
    source: str     # same as the heading's, or "page_start" for a page without one
