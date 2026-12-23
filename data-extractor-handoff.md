# Data Extractor Agent: project handoff

Everything worked out in the planning chat on 23 Dec 2026, so design can continue in a local Claude session.

**For Claude, reading this file:**
- Section 2 separates what the user decided from what was only suggested. Don't treat suggestions as decisions.
- Sections 3 and 7 come from tests on a real PDF. Section 8 comes from web pages, so re-check anything that may have changed.
- The user is a CSE student who has built projects with LangChain and LangGraph and is aiming for AI engineer roles. Explain things simply and define new terms.
- Start by agreeing the open questions in section 2, then build step 1 of section 9.

---

## 1. Goal

Build a system that takes a report as a PDF, often a large one, and pulls out the important data, both text and tables, in a clean structured form.

What the user asked for:
- Handle financial, audit, business and other reports that contain numbers.
- Handle large reports.
- Avoid using too many LLM tokens.
- Use existing tools where they are good enough.

Sample report: `FY2025-26_Annual_Report.pdf` (Eicher Motors, 430 pages, 54 MB). Keep a copy in the project folder. It contains business, audit and financial sections, so it covers all three types.

---

## 2. Status

### Decided by the user
- Build a data-extractor agent, and design it in a local Claude session.
- Target reports with a lot of numerical data, like the sample.

### Suggested, not yet confirmed
- Don't train or fine-tune a model at first. Use an existing parser and a low-cost LLM API.
- Use a fixed pipeline with a small retry loop, not an agent that decides every step (reason in section 4).
- Start with annual reports only, then add other types.
- First target: the consolidated balance sheet, P&L and cash flow from the sample, fully correct.
- Leave scanned PDFs for later. They have no built-in text to check numbers against.

### Open questions
1. What counts as "important data" for each report type? This defines the fields.
2. What should the output be: Excel, JSON, a database, or a web app?
3. Which LLM: a hosted API, or a local model for private reports?
4. Is there a GPU available, locally or on Colab? This affects the choice of parser.
5. Is this a portfolio project only, or might it be used commercially? This affects licences (section 8).

---

## 3. What testing showed

### The PDF
- 430 PDF pages, digital (it has a real text layer), about 355,000 tokens of text (estimated as characters / 4).
- No built-in table of contents.
- 98 PDF pages are double-page spreads, so PDF page numbers and printed page numbers differ. PDF page 302 is printed as 387.
- 68 pages contain more than 40 decimal numbers. The main tables are on these pages.

### MarkItDown vs PyMuPDF4LLM
Tested on 61 number-heavy pages holding 3,791 two-decimal figures. Each figure was compared with the PDF's own text (`pdftotext -layout`).

| | MarkItDown 0.1.7 | PyMuPDF4LLM 2.3 |
|---|---|---|
| Figures kept intact | 3,791 | 3,773 |
| Figures split across two columns | 0 | 9 |
| Figures damaged | 0 | 9 |
| Table structure | Poor: the P&L came out in 23 pieces, with some columns shifted | Better: the P&L stayed one table |
| Headings | Not marked as headings | Kept |

This test checked whether each figure survived, not whether it landed in the right row and column.

The 9 damaged figures were all in the main financial statements, and no error was shown. **Use them as regression tests:**

| PDF page | Item | Correct | PyMuPDF4LLM gave |
|---|---|---|---|
| 302 | Profit for the year, FY26 | 5,515.23 | 5,515.3 |
| 302 | Total comprehensive income (owners), FY26 | 5,633.88 | 563388 |
| 302 | Total comprehensive income (owners), FY25 | 4,504.12 | 450412 |
| 302 | Basic EPS, FY26 | 201.09 | 20109 |
| 302 | Basic EPS, FY25 | 172.76 | 17276 |
| 301 | Contract liabilities, FY25 | 270.68 | 27068 |
| 209 | Dues to micro and small enterprises, FY26 | 100.34 | 10034 |
| 209 | Dues to micro and small enterprises, FY25 | 40.11 | 4011 |
| 209 | Contract liabilities, FY25 | 264.42 | 26442 |

**Main lesson:** converting the PDF is the easier part. The value of this project is catching wrong numbers.

### Traps in the sample report
1. **Three sets of statements.** Eicher standalone (company only), Eicher consolidated (whole group), and VE Commercial Vehicles, a joint venture. PDF pages 301 and 394 are both titled "Consolidated Balance Sheet" but belong to different companies.
2. **Different units.** Eicher uses ₹ crore with two decimals. VE Commercial Vehicles uses ₹ million with one decimal. (1 crore = 10 million.)
3. **Two valid revenue figures.** FY26 revenue is 22,699.73 standalone and 23,407.56 consolidated.
4. **₹ is misread.** It comes out as a backtick or as "C", for example "C 23,408 Crores".
5. **Indian comma style.** Numbers such as `1,04,121.5` appear. Brackets mean negative, and `-` means nil.
6. **Tables that continue.** The consolidated cash flow runs across PDF pages 304 and 305.
7. **Cash figures that differ correctly.** Closing cash in the cash flow (207.39) is not the balance sheet cash (234.29), because a bank overdraft of 26.90 is subtracted. A simple "these must match" check would raise a false alarm.
8. **Multi-column text.** On PDF page 14, both tools put some text columns in the wrong order.

---

## 4. Suggested architecture

```
PDF
 -> 1. Read the text layer, page by page (source of truth for numbers)
 -> 2. Label pages: entity, basis, statement type, unit
 -> 3. Filter: keep only relevant pages
 -> 4. Parse table structure on those pages (Docling)
 -> 5. Extract rows into one common format (LLM only where rules fail)
 -> 6. Validate (plain code)
 -> 7. Retry only the failed rows with a stronger model
 -> 8. Export, with a source page and a status for every value
```

**Why a fixed pipeline:** an agent that re-reads the whole report at each step multiplies the cost. Fifteen steps means about fifteen times the input tokens. LangGraph fits steps 5 to 7, where a failed check should trigger a retry.

**Two layers, to support many report types:**
- **General layer:** every number from any report is saved in the same row format (section 5).
- **Report-specific layer:** a small template per report type lists the expected fields and checks. Begin with annual reports.

**Rule for numbers:** the LLM may choose which number belongs to a field, but the digits must come from the PDF text. If two sources disagree, flag the value and don't guess.

---

## 5. Suggested data format

```python
from decimal import Decimal
from typing import Literal, Optional
from pydantic import BaseModel


class ExtractedValue(BaseModel):
    entity: str                       # "Eicher Motors Limited"
    basis: Optional[Literal["standalone", "consolidated"]] = None
    section: str                      # "Profit and Loss", "Balance Sheet", ...
    label: str                        # "Profit for the year"
    value: Optional[Decimal] = None   # Decimal avoids rounding errors
    raw_text: str                     # exactly as printed, e.g. "(55.45)"
    unit: str                         # "INR crore", "INR million", "%", "INR"
    period: str                       # "FY2025-26" or "2026-03-31"
    pdf_page: int
    printed_page: Optional[int] = None
    status: Literal["verified", "unchecked", "flagged"] = "unchecked"
    reason: Optional[str] = None      # why it was flagged


def parse_number(raw: str) -> Optional[Decimal]:
    """'1,04,121.5' -> 104121.5, '(55.45)' -> -55.45, '-' -> 0"""
    s = raw.strip().replace(",", "").replace(" ", "")
    if s in {"-", "–"}:
        return Decimal(0)
    negative = s.startswith("(") and s.endswith(")")
    s = s.strip("()")
    try:
        number = Decimal(s)
    except ArithmeticError:
        return None
    return -number if negative else number
```

---

## 6. Validation checks

**Check 1: the number is printed on that page.** Compare whole numbers, not parts of numbers. This catches all 9 damaged figures in section 3. It does not catch a correct number placed in the wrong row or column.

**Check 2: the accounting adds up.** This catches wrong rows, wrong columns and mixed-up entities. All 12 checks below pass on the sample for both years, standalone and consolidated.

```python
import re


def printed_on_page(raw: str, page_text: str) -> bool:
    tokens = re.findall(r"\d[\d,]*(?:\.\d+)?", page_text)
    return raw.strip("() ") in tokens


def accounting_checks(g: dict, tol: float = 0.02) -> dict:
    ok = lambda a, b: abs(a - b) <= tol
    return {
        "assets add up": ok(g["non_current_assets"] + g["current_assets"], g["total_assets"]),
        "equity adds up": ok(g["share_capital"] + g["other_equity"], g["total_equity"]),
        "liabilities add up": ok(g["non_current_liabilities"] + g["current_liabilities"], g["total_liabilities"]),
        "balance sheet balances": ok(g["total_equity"] + g["total_liabilities"], g["total_assets"]),
        "income adds up": ok(g["revenue"] + g["other_income"], g["total_income"]),
        "profit before exceptional": ok(g["total_income"] - g["total_expenses"] + g["jv_profit"], g["profit_before_exceptional"]),
        "profit before tax": ok(g["profit_before_exceptional"] + g["exceptional"], g["profit_before_tax"]),
        "profit after tax": ok(g["profit_before_tax"] - g["tax"], g["profit"]),
        "comprehensive income": ok(g["profit"] + g["oci"], g["total_comprehensive_income"]),
        "cash flow adds up": ok(g["cfo"] + g["cfi"] + g["cff"] + g["fx"], g["net_cash_change"]),
        "closing cash": ok(g["opening_cash"] + g["net_cash_change"], g["closing_cash"]),
        "cash matches balance sheet": ok(g["balance_sheet_cash"] - g["bank_overdraft"], g["closing_cash"]),
    }
```

**Other useful checks:**
- EPS × number of shares should be close to profit. The FY26 figures imply about 27.43 crore shares. This catches errors like 201.09 becoming 20109.
- This year's opening cash should equal last year's closing cash.
- Line items should add up to their subtotal.

---

## 7. Test data from the sample report

### Page map

| Statement | Standalone (PDF / printed) | Consolidated (PDF / printed) | VE Commercial Vehicles, consolidated (PDF / printed) |
|---|---|---|---|
| Auditor's report starts | 195 / 280 | 291 / 376 | not mapped |
| Balance sheet | 209 / 294 | 301 / 386 | 394 / 480 |
| Profit and loss | 210 / 295 | 302 / 387 | 395 / 481 |
| Changes in equity | 211 / 296 | 303 / 388 | not mapped |
| Cash flow | 212–213 / 297–298 | 304–305 / 389–390 | 396–397 / 482–483 |

The Directors' Report summary table is on PDF page 142 (printed 227) and uses standalone figures.

### Correct values (₹ crore)

Taken from the PDF text and confirmed by the 12 checks above. `oci` is other comprehensive income. `cfo`, `cfi` and `cff` are cash flow from operating, investing and financing activities. `fx` is the currency translation line.

```json
{
  "consolidated": {
    "FY2025-26": {
      "non_current_assets": 22609.31, "current_assets": 9554.25, "total_assets": 32163.56,
      "share_capital": 27.43, "other_equity": 25072.72, "total_equity": 25100.15,
      "non_current_liabilities": 2039.43, "current_liabilities": 5023.98, "total_liabilities": 7063.41,
      "revenue": 23407.56, "other_income": 1486.53, "total_income": 24894.09, "total_expenses": 18534.39,
      "jv_profit": 797.81, "profit_before_exceptional": 7157.51, "exceptional": -55.45,
      "profit_before_tax": 7102.06, "tax": 1586.83, "profit": 5515.23,
      "oci": 118.65, "total_comprehensive_income": 5633.88, "eps_basic": 201.09, "eps_diluted": 200.73,
      "cfo": 4804.84, "cfi": -2963.98, "cff": -1982.87, "fx": 130.44, "net_cash_change": -11.57,
      "opening_cash": 218.96, "closing_cash": 207.39, "balance_sheet_cash": 234.29, "bank_overdraft": 26.90
    },
    "FY2024-25": {
      "non_current_assets": 20220.25, "current_assets": 6954.16, "total_assets": 27174.41,
      "share_capital": 27.42, "other_equity": 21269.07, "total_equity": 21296.49,
      "non_current_liabilities": 1612.14, "current_liabilities": 4265.78, "total_liabilities": 5877.92,
      "revenue": 18870.35, "other_income": 1304.90, "total_income": 20175.25, "total_expenses": 14941.99,
      "jv_profit": 699.81, "profit_before_exceptional": 5933.07, "exceptional": 0,
      "profit_before_tax": 5933.07, "tax": 1198.63, "profit": 4734.44,
      "oci": -230.32, "total_comprehensive_income": 4504.12, "eps_basic": 172.76, "eps_diluted": 172.37,
      "cfo": 3979.92, "cfi": -2483.34, "cff": -1398.67, "fx": 22.66, "net_cash_change": 120.57,
      "opening_cash": 98.39, "closing_cash": 218.96, "balance_sheet_cash": 218.96, "bank_overdraft": 0
    }
  },
  "standalone": {
    "FY2025-26": {
      "non_current_assets": 19040.92, "current_assets": 9522.84, "total_assets": 28563.76,
      "share_capital": 27.43, "other_equity": 21780.43, "total_equity": 21807.86,
      "non_current_liabilities": 1981.66, "current_liabilities": 4774.24, "total_liabilities": 6755.90,
      "revenue": 22699.73, "other_income": 1694.80, "total_income": 24394.53, "total_expenses": 17702.57,
      "jv_profit": 0, "profit_before_exceptional": 6691.96, "exceptional": -55.45,
      "profit_before_tax": 6636.51, "tax": 1595.69, "profit": 5040.82,
      "oci": 97.42, "total_comprehensive_income": 5138.24, "eps_basic": 183.79, "eps_diluted": 183.46,
      "cfo": 4708.72, "cfi": -2998.05, "cff": -1911.21, "fx": 105.31, "net_cash_change": -95.23,
      "opening_cash": 117.22, "closing_cash": 21.99, "balance_sheet_cash": 48.89, "bank_overdraft": 26.90
    },
    "FY2024-25": {
      "non_current_assets": 17298.24, "current_assets": 6788.16, "total_assets": 24086.40,
      "share_capital": 27.42, "other_equity": 18472.42, "total_equity": 18499.84,
      "non_current_liabilities": 1570.12, "current_liabilities": 4016.44, "total_liabilities": 5586.56,
      "revenue": 18451.46, "other_income": 1408.65, "total_income": 19860.11, "total_expenses": 14391.55,
      "jv_profit": 0, "profit_before_exceptional": 5468.56, "exceptional": 0,
      "profit_before_tax": 5468.56, "tax": 1189.30, "profit": 4279.26,
      "oci": -219.84, "total_comprehensive_income": 4059.42, "eps_basic": 156.15, "eps_diluted": 155.80,
      "cfo": 3829.94, "cfi": -2477.94, "cff": -1314.73, "fx": 34.75, "net_cash_change": 72.02,
      "opening_cash": 45.20, "closing_cash": 117.22, "balance_sheet_cash": 117.22, "bank_overdraft": 0
    }
  }
}
```

---

## 8. Existing tools

Star counts are from 10 Dec 2026, except LangExtract's, which has no exact date. PDF scores are out of 1, from an April 2026 benchmark.

### PDF to Markdown or structured tables

| Tool | Stars | PDF score | Licence | Notes |
|---|---|---|---|---|
| [MarkItDown](https://github.com/microsoft/markitdown) (Microsoft) | 200,784 | 0.589 | MIT | Probably the repo from the reels. Kept every number here but broke up tables. |
| [MinerU](https://github.com/opendatalab/MinerU) | 85,042 | 0.831 | Apache-2.0 with extra terms | Good on complex layouts. Its more accurate mode needs a GPU. |
| [Docling](https://github.com/docling-project/docling) (IBM) | 71,804 | 0.882 | MIT | **Suggested first choice.** Runs locally and works with LangChain. |
| [Marker](https://github.com/datalab-to/marker) | 41,233 | 0.861 | Apache-2.0 (code) | Outputs Markdown, JSON or HTML. |
| PyMuPDF4LLM | not checked | not listed | PyMuPDF is AGPL or paid | Damaged numbers here. Check the licence before commercial use. |

Small OCR models such as PaddleOCR-VL (0.9B) lead document-parsing benchmarks and are worth a look when scanned PDFs are added.

### Document or text to chosen fields

| Tool | Input | Notes |
|---|---|---|
| lift (Datalab, 9B) | PDF + JSON schema | On its maker's own benchmark: 90.2% of fields correct, but only 20.9% of documents fully correct. Weights have commercial limits. |
| NuExtract 3 (NuMind, 4B) | Document + JSON template | 81.5% of fields on the same benchmark. Check its licence. |
| [LangExtract](https://github.com/google/langextract) (Google, about 37k stars) | Text, not PDF | Links each value to its position in the source text. Apache-2.0. |

The gap between 90.2% of fields and 20.9% of documents is the opening for this project: reliable output with errors flagged. lift is a good baseline to compare against.

### Cost estimate
Using Gemini 3.1 Flash-Lite at $0.25 per million input tokens and $1.50 per million output tokens, seen on 23 Dec 2026. Check the live price.

| What is sent | Input tokens | Input cost |
|---|---|---|
| Whole report once | about 355,000 | about $0.09 |
| 61 number-heavy pages | about 39,000 | about $0.01 |

Output tokens cost extra: 20,000 would add about $0.03.

---

## 9. Suggested build order

1. **Load and label pages.** Read text per page and detect entity, basis, statement and unit. *Done when* the page map in section 7 is reproduced automatically.
2. **Extract three statements.** Consolidated balance sheet, P&L and cash flow. *Done when* every value in section 7 matches.
3. **Add validation.** *Done when* all 9 damaged figures are flagged and no correct value is.
4. **Test Docling** on the same pages and compare it with step 2.
5. **Add the LLM and retry loop** for tables that the rules can't handle.
6. **Export** with a source page and status for each value.
7. **Try five other companies.** Hand-check the results and report accuracy per field and per document.
8. **Add a second report type** through a new template.

---

## 10. Not tested yet

- Docling, MinerU, Marker, lift, NuExtract and LangExtract were not run. Their notes come from web sources.
- No LLM extraction has been run, so there is no accuracy figure for this project yet.
- Charts and images in the report were not examined.
- Only one report has been tested.

---

## 11. Sources

- Star counts, licences and releases: https://xerj.org/compare/markitdown-alternatives-2026
- PDF scores (OpenDataLoader benchmark): https://yage.ai/share/markitdown-survey-en-20260412.html
- lift and NuExtract: https://www.marktechpost.com/2026/07/04/structured-pdf-to-json-a-guide-to-open-source-extraction-models-in-2026/
- LangExtract: https://dev.co/ai/frameworks/langextract and https://www.nutrient.io/blog/langextract-vs-llamaindex-extraction-comparison.md
- OCR model rankings: https://blog.roboflow.com/best-open-source-ocr-models/
- Gemini prices: https://ai.google.dev/gemini-api/docs/pricing
