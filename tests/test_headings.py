"""Quick checks for the heading finder. They need no PDF and no API key.

Run from the project folder: .venv/bin/python -m unittest discover tests
"""

import unittest

from reportx.headings import headings_from_outline, headings_from_style
from reportx.models import Line
from reportx.sections import build_sections, section_text


def line(text, page=1, y=500.0, size=9.0, bold=False):
    return Line(page=page, text=text, size=size, bold=bold, y=y)


def body(page=1, y=100.0):
    return line("Normal text that fills most of the report, sentence after sentence.", page, y)


def titles(lines):
    return [heading.title for heading in headings_from_style(lines)]


class FindingHeadings(unittest.TestCase):
    def test_finds_big_and_bold_lines(self):
        lines = [line("ANNUAL REPORT", size=24), body(), line("Opinion", bold=True), body()]
        self.assertEqual(titles(lines), ["ANNUAL REPORT", "Opinion"])

    def test_joins_a_heading_that_wraps(self):
        lines = [line("CONSOLIDATED STATEMENT OF", y=700, size=24),
                 line("PROFIT AND LOSS", y=672, size=24), body(), body()]
        self.assertEqual(titles(lines), ["CONSOLIDATED STATEMENT OF PROFIT AND LOSS"])

    def test_keeps_a_long_question(self):
        question = ["11. If the entity has offices in ecologically sensitive areas such as national parks,",
                    "wildlife sanctuaries or wetlands where environmental approvals are required,",
                    "please specify details in the following format:"]
        lines = [line(text, y=500 - 12 * n, bold=True) for n, text in enumerate(question)]
        self.assertEqual(titles(lines + [body() for _ in range(9)]), [" ".join(question)])

    def test_keeps_two_columns_apart(self):
        lines = [line("Mitigation", bold=True), line("Strategies", bold=True), body(), body()]
        self.assertEqual(titles(lines), ["Mitigation", "Strategies"])

    def test_ignores_table_rows_and_column_names(self):
        for text in ("Total expenses 18,534.39 14,941.99", "Particulars", "Sl. No. Name of CPSE",
                     "As at March 31, 2026", "FY 2025-26", "2,470.01"):
            with self.subTest(text):
                self.assertEqual(titles([line(text, bold=True), body(), body()]), [])

    def test_keeps_numbered_titles(self):
        for text in ("Table 6.10: Capacity utilisation", "5.6.1 Analysis of Focus Area",
                     "Annexure-XXXII (Refer Para No.5.11)"):
            with self.subTest(text):
                self.assertEqual(titles([line(text, bold=True), body(), body()]), [text])

    def test_ignores_paragraphs_in_big_text(self):
        lines = [line(f"Big words {n}", y=700 - 20 * n, size=14) for n in range(5)]
        self.assertEqual(titles(lines + [body() for _ in range(5)]), [])

    def test_ignores_bold_when_the_whole_report_is_bold(self):
        self.assertEqual(titles([line("Everything here is bold", bold=True)] * 5), [])


class RepeatedHeadings(unittest.TestCase):
    def test_keeps_a_page_header_only_once(self):
        lines = [part for page in (1, 2, 3) for part in (line("NOTES", page, 700, 24), body(page))]
        self.assertEqual(titles(lines), ["NOTES"])

    def test_keeps_the_same_title_at_another_height(self):
        lines = [line("Opinion", 196, 300, bold=True), body(196),
                 line("Opinion", 197, 650, bold=True), body(197)]
        self.assertEqual(titles(lines), ["Opinion", "Opinion"])

    def test_keeps_a_page_header_that_returns_later(self):
        lines = [line("NOTES", 214, 700, 24), body(214), line("NOTES", 306, 700, 24), body(306)]
        self.assertEqual(titles(lines), ["NOTES", "NOTES"])


class Sections(unittest.TestCase):
    def test_section_ends_at_the_next_heading(self):
        lines = [line("Opinion", bold=True), line("The accounts are fair."), body(page=2),
                 line("Basis for Opinion", page=2, bold=True), body(page=2)]
        first, second = build_sections(lines, headings_from_style(lines))
        self.assertEqual((first.title, first.page, first.end_page), ("Opinion", 1, 2))
        self.assertTrue(section_text(lines, first).startswith("The accounts are fair."))
        self.assertNotIn("Basis", section_text(lines, first))
        self.assertEqual(second.title, "Basis for Opinion")

    def test_page_without_a_heading_uses_its_first_text(self):
        lines = [line("Opinion", bold=True), body(1), body(2)]
        last = build_sections(lines, headings_from_style(lines))[-1]
        self.assertEqual((last.source, last.page, last.end_page), ("page_start", 2, 2))
        self.assertTrue(last.title.startswith("Normal text"))

    def test_empty_report(self):
        self.assertEqual(build_sections([], headings_from_style([])), [])


class Outline(unittest.TestCase):
    def test_finds_the_title_on_its_page(self):
        lines = [body(1), body(2), line("4. Directors’ Report", 2), line("Dear members", 2)]
        heading, = headings_from_outline(lines, [("4. DIRECTORS’ REPORT", 2), ("Empty page", 9)])
        section, = [s for s in build_sections(lines, [heading]) if s.source == "outline"]
        self.assertEqual(section_text(lines, section), "Dear members")

    def test_starts_at_the_page_when_the_title_is_not_in_its_text(self):
        lines = [body(1), line("Dear members", 2)]
        heading, = headings_from_outline(lines, [("Chairman's letter", 2)])
        self.assertEqual((heading.first, heading.after), (1, 1))


if __name__ == "__main__":
    unittest.main()
