from pathlib import Path

import camelot

PDF = "sample_reports/FY2025-26_Annual_Report.pdf"
OUT = Path("output/step2_camelot.md")

def clean_rows(rows):
    # The header is split over two rows: "Particulars ..." and "No. | March 31 ..."
    start = next(i for i, row in enumerate(rows) if row[0] == "Particulars")
    header = [f"{a} {b}".strip() for a, b in zip(rows[start], rows[start + 1])]
    table = [header]
    for row in rows[start + 2:]:
        if row[0].startswith("See accompanying notes"):   # text below the table
            break
        # only a name + starts with a small letter = rest of the name above
        if row[0][:1].islower() and not any(row[1:]):
            table[-1][0] += " " + row[0]
        else:
            table.append(list(row))
    return table

def to_markdown(table):
    lines = ["| " + " | ".join(row) + " |" for row in table]
    lines.insert(1, "|---|---|---:|---:|")    # Markdown needs this line under the header
    return "\n".join(lines)

if __name__ == "__main__":
    tables = camelot.read_pdf(PDF, pages="302", flavor="stream")
    table = clean_rows(tables[0].df.values.tolist())
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(
        "## Consolidated Statement of Profit and Loss\n\n"
        "Unit: ₹ crore | Source: PDF page 302\n\n" + to_markdown(table) + "\n",
        encoding="utf-8",
    )
    print(f"Saved to {OUT}")
