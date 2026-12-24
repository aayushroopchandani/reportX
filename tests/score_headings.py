"""Scores the heading finder against headings labelled by hand.

Recall:    of the real headings, how many did we find?
Precision: of the lines we called headings, how many really are?

Run from the project folder: .venv/bin/python tests/score_headings.py
"""

import json
from collections import Counter

from reportx.sections import read_sections

REPORTS = "tests/reports.json"
ANSWERS = "tests/headings_answer_key.json"


def normalise(title):
    return "".join(char for char in title.casefold() if char.isalnum())


def score_page(found, answers):
    """Return (correct, missed, extra) for one page. Repeated headings are counted."""
    found = Counter(normalise(title) for title in found)
    real = Counter(normalise(title) for title in answers["headings"])
    optional = {normalise(title) for title in answers.get("optional", [])}
    extra = Counter({title: n for title, n in (found - real).items() if title not in optional})
    return (found & real).total(), real - found, extra


def main():
    with open(REPORTS) as file:
        files = {report["name"]: report["file"] for report in json.load(file)["dev"]}
    with open(ANSWERS) as file:
        answer_key = json.load(file)

    correct = missed = extra = 0
    for name, pages in answer_key.items():
        if name == "about":
            continue
        _, sections = read_sections(files[name])
        for page, answers in pages.items():
            found = [s.title for s in sections if s.page == int(page) and s.source != "page_start"]
            page_correct, page_missed, page_extra = score_page(found, answers)
            correct += page_correct
            missed += page_missed.total()
            extra += page_extra.total()
            print(f"{name}, page {page}: {page_correct}/{len(answers['headings'])} found, {page_extra.total()} extra")
            for label, titles in (("MISSED", page_missed), ("EXTRA", page_extra)):
                for title in titles.elements():
                    print(f"    {label}: {title}")

    print(f"\nRecall:    {correct}/{correct + missed} = {correct / (correct + missed):.0%}")
    print(f"Precision: {correct}/{correct + extra} = {correct / (correct + extra):.0%}")


if __name__ == "__main__":
    main()
