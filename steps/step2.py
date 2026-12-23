import pdfplumber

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

for row in group_rows(get_words(302)):
    print(" ".join(w["text"] for w in row))