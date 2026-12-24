"""Step 4, headings route: list every heading in a report with its pages.

Run from the project folder:
    .venv/bin/python steps/step4_headings.py                 (all dev reports)
    .venv/bin/python steps/step4_headings.py path/to/a.pdf   (one report)
"""

import json
import sys
from pathlib import Path

from reportx.models import Section
from reportx.sections import read_sections

REPORTS = Path("tests/reports.json")
OUT = Path("output/headings")


def to_markdown(name: str, sections: list[Section]) -> str:
    rows = [f"# Headings in {name}", "", "| Pages | Heading | Found by |", "|---|---|---|"]
    for section in sections:
        pages = str(section.page)
        if section.end_page > section.page:
            pages += f"-{section.end_page}"
        title = section.title.replace("|", "\\|")
        rows.append(f"| {pages} | {title} | {section.source} |")
    return "\n".join(rows) + "\n"


def main() -> None:
    pdf_paths = [Path(argument) for argument in sys.argv[1:]]
    if not pdf_paths:
        pdf_paths = [Path(report["file"]) for report in json.loads(REPORTS.read_text())["dev"]]

    OUT.mkdir(parents=True, exist_ok=True)
    for pdf_path in pdf_paths:
        _, sections = read_sections(pdf_path)
        out_file = OUT / f"{pdf_path.stem}.md"
        out_file.write_text(to_markdown(pdf_path.stem, sections), encoding="utf-8")

        without_heading = sum(section.source == "page_start" for section in sections)
        tokens = sum(len(section.title) + 5 for section in sections) // 4
        print(f"{pdf_path.name}: {len(sections) - without_heading} headings, "
              f"{without_heading} pages without one, about {tokens:,} tokens. Saved to {out_file}")


if __name__ == "__main__":
    main()
