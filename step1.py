import pdfplumber

with pdfplumber.open("sample_reports/FY2025-26_Annual_Report.pdf") as pdf:
    page = pdf.pages[301]          # page 302, because Python counts from 0
    for w in page.extract_words():
        print(w["text"], round(w["x0"]), round(w["top"]))