import json
import camelot

PDF = "sample_reports/FY2025-26_Annual_Report.pdf"
ANSWERS = "tests/known_values.json"

def get_rows(page):
    tables = camelot.read_pdf(PDF, pages=page, flavor="stream")
    return [row for table in tables for row in table.df.values.tolist()]

def row_name(row):
    # the last 3 cells are note, FY26, FY25. Everything before them is the name.
    return " ".join(" ".join(row[:-3]).split())

def score(rows, answers):
    correct = 0
    for name, expected in answers.items():
        found = [row[-2:] for row in rows if row_name(row) == name]
        if expected in found:
            correct += 1
        else:
            print(f"  WRONG: {name} | expected {expected} | got {found}")
    return correct

if __name__ == "__main__":
    with open(ANSWERS) as f:
        known = json.load(f)
    for page, answers in known.items():
        correct = score(get_rows(page), answers)
        print(f"Page {page}: {correct}/{len(answers)} rows correct")