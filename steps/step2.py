import pdfplumber
import re

PDF = "sample_reports/FY2025-26_Annual_Report.pdf"

def get_words(page_number):
    with pdfplumber.open(PDF) as pdf:
        return pdf.pages[page_number - 1].extract_words()

def group_rows(words, tolerance=3):
    words = sorted(words, key=lambda w: (w["top"], w["x0"]))
    rows = []
    for w in words:
        if rows and abs(w["top"] - rows[-1][0]["top"]) <= tolerance:
            rows[-1].append(w)      # same height: same row
        else:
            rows.append([w])        # new height: new row
    for row in rows:
        row.sort(key=lambda w: w["x0"])   # left to right
    return rows

def split_columns(row):
    cells = {"item": [], "note": [], "fy26": [], "fy25": []}
    for w in row:
        if abs(w["x1"] - 451) <= 2:       # right edge of the FY26 column
            cells["fy26"].append(w["text"])
        elif abs(w["x1"] - 536) <= 2:     # right edge of the FY25 column
            cells["fy25"].append(w["text"])
        elif w["x0"] > 340:               # between the names and the numbers
            cells["note"].append(w["text"])
        else:
            cells["item"].append(w["text"])
    return {name: " ".join(texts) for name, texts in cells.items()}

def build_table(rows):
    table = []
    for row in rows:
        if not 190 < row[0]["top"] < 640:     # skip page header and signatures
            continue
        cells = split_columns(row)
        # "O ther income" -> "Other income"
        cells["item"] = re.sub(r"^([A-Z]) ([a-z])", r"\1\2", cells["item"])
        # no number + starts with a small letter = rest of the name above
        if table and not cells["fy26"] and cells["item"][0].islower():
            table[-1]["item"] += " " + cells["item"]
        else:
            table.append(cells)
    return table

def to_markdown(table):
    lines = ["| Item | Note | FY2025-26 | FY2024-25 |", "|---|---|---:|---:|"]
    for r in table:
        lines.append(f"| {r['item']} | {r['note']} | {r['fy26']} | {r['fy25']} |")
    return "\n".join(lines)

if __name__ == "__main__":
    print("## Consolidated Statement of Profit and Loss\n")
    print("Unit: ₹ crore | Source: PDF page 302\n")
    print(to_markdown(build_table(group_rows(get_words(302)))))



