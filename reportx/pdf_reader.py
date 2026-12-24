"""Reads a PDF into lines of text. This is the only file that talks to pypdfium2."""

import ctypes
import re
from functools import lru_cache
from pathlib import Path

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c

from reportx.models import Line

# Fonts name their bold version differently: "Arial-Bold", "Helvetica-Bd", "Helvetica-Md"
BOLD_NAME = re.compile(r"bold|black|heavy|demi|[-,](bd|md|medium)", re.IGNORECASE)
LINE_END_HYPHENS = str.maketrans({"\x02": "-", "\ufffe": "-"})


def read_lines(pdf_path: str | Path) -> list[Line]:
    """Return every line of the PDF in reading order."""
    lines = []
    with pdfium.PdfDocument(pdf_path) as pdf:
        for index in range(len(pdf)):
            page = pdf[index]
            text_page = page.get_textpage()
            lines.extend(_read_page(text_page, index + 1))
            text_page.close()
            page.close()
    return lines


def count_pages(pdf_path: str | Path) -> int:
    with pdfium.PdfDocument(pdf_path) as pdf:
        return len(pdf)


def read_outline(pdf_path: str | Path) -> list[tuple[str, int]]:
    """Return the PDF's built-in outline as (title, page). Empty if it has none."""
    entries = []
    with pdfium.PdfDocument(pdf_path) as pdf:
        for bookmark in pdf.get_toc():
            title = (bookmark.get_title() or "").strip()
            target = bookmark.get_dest()
            page_index = target.get_index() if target else None
            if title and page_index is not None:
                entries.append((title, page_index + 1))
    return entries


def _read_page(text_page, page_number: int) -> list[Line]:
    lines = []
    position = 0
    for raw in re.split(r"([\r\n]+)", _page_text(text_page)):
        text = _clean(raw)
        if text:
            # Style comes from the letters, so bullets and numbers can't confuse it
            letters = [position + i for i, char in enumerate(raw) if char.isalpha()]
            first = letters[0] if letters else position + len(raw) - len(raw.lstrip())
            lines.append(Line(
                page=page_number,
                text=text,
                size=_font_size(text_page, first),
                # all() stops at the first letter that isn't bold, so normal
                # text costs one check per line instead of one per letter
                bold=bool(letters) and all(_is_bold(text_page, i) for i in letters),
                y=_char_height(text_page, first),
            ))
        position += len(raw)
    return lines


def _clean(raw: str) -> str:
    # Rejoin characters such as emoji, which PDFium returns in two halves
    text = raw.encode("utf-16", "surrogatepass").decode("utf-16", "replace")
    return " ".join(text.translate(LINE_END_HYPHENS).split())


def _page_text(text_page) -> str:
    """Return the page's text with exactly one character per PDFium character.

    Positions in this string can then be used to look up fonts.
    """
    count = text_page.count_chars()
    if count <= 0:
        return ""
    buffer = (ctypes.c_ushort * (count + 1))()
    written = pdfium_c.FPDFText_GetText(text_page, 0, count, buffer)
    if written == count + 1:      # the usual case: one fast call for the whole page
        return "".join(map(chr, buffer[:count]))
    # Some characters were skipped, so ask for them one by one to keep positions right
    codes = (pdfium_c.FPDFText_GetUnicode(text_page, i) for i in range(count))
    return "".join(chr(code) if 0 < code < 0x110000 else " " for code in codes)


def _font_size(text_page, index: int) -> float:
    size = pdfium_c.FPDFText_GetFontSize(text_page, index)
    matrix = pdfium_c.FS_MATRIX()
    if pdfium_c.FPDFText_GetMatrix(text_page, index, matrix):
        size *= (matrix.c ** 2 + matrix.d ** 2) ** 0.5    # the PDF may scale its text
    return round(size * 2) / 2


def _char_height(text_page, index: int) -> float:
    x, y = ctypes.c_double(), ctypes.c_double()
    pdfium_c.FPDFText_GetCharOrigin(text_page, index, x, y)
    return round(y.value, 1)


def _is_bold(text_page, index: int) -> bool:
    name = ctypes.create_string_buffer(128)
    flags = ctypes.c_int()
    pdfium_c.FPDFText_GetFontInfo(text_page, index, name, len(name), flags)
    return _is_bold_font(name.value)


@lru_cache(maxsize=None)
def _is_bold_font(name: bytes) -> bool:
    return bool(BOLD_NAME.search(name.decode("utf-8", "ignore")))
