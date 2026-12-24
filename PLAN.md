# reportX build plan

The steps we follow from start to finish. Tick each one when its "done when" is true.
Test data and known problems are in [data-extractor-handoff.md](data-extractor-handoff.md).

## Goal

Take a report PDF and produce one Markdown file with:
- **Tables** from the report, each with a title, unit, source page and short description.
- **Numbers in paragraphs**, turned into a table when they fit one, otherwise kept as text notes.

## Rough architecture

```
PDF → 1. Read pages → 2. Find the important ones → 3. Extract (tables + text) → 4. Check numbers → 5. Markdown
                                                          ↑                            │
                                                          └────── retry failures ──────┘
```

The numbers here are the boxes of the pipeline, not the build steps below.

Boxes 2 and 3 use three routes, because each one finds something the others miss:

```
                ┌→ TABLES:   number links + page labels → picked pages → Docling ─────────────────┐
PDF → all pages ┼→ NUMBERS:  sentences with a number + unit → LLM → table or note ────────────────┼→ Markdown
                └→ HEADINGS: outline, or big/bold lines → LLM picks → read the text below → note ─┘
```

## Rules

- Build one small step at a time, and understand it before moving on.
- Write each step as a plain Python function with a clear input and output. LangGraph comes in at step 6.
- An LLM may decide what a number means, but the digits must come from the PDF.
- All LLM calls go through one function, `ask_llm()`. It uses LangChain's `init_chat_model`, so changing the model means changing one name.
- If a number can't be confirmed, flag it. Never guess.

## Keeping LLM cost low

1. **Send less text:** the LLM only sees what the three routes pick, never the whole report.
2. **Save every answer to a file:** running the same input again reads the saved answer and costs nothing.
3. **Put many items in one call:** for example, many headings together, so the instructions aren't sent again each time.

Running about 5 calls at once saves time, not money.

## Reports: dev and test

One report can't tell us if the tool works on others, so we split by report. The full list with links is in `tests/reports.json`.

| Set | Reports | How we use it |
|---|---|---|
| **Dev** | Eicher Motors, HDFC Bank, CAG audit report | Look at mistakes and improve the code |
| **Test** | Wipro, Novo Nordisk, Berkshire Hathaway, Economic Survey of India | Don't open or tune on these. Score them in step 7 |

## Steps

### [x] Step 1: Look inside one page
- **Build:** open PDF page 302 (consolidated profit and loss) and print its raw data.
- **Learn:** what a PDF really stores: characters at positions, usually with no "table" inside.
- **Done when:** we can list every word on the page with its position.

### [x] Step 2: Rebuild one table
- **Build:** turn page 302 into a Markdown table with our own small version using word positions, then with ready-made tools.
- **Learn:** how rows and columns come from positions (same row = same distance from the top, same number column = same right edge), and what a ready-made tool does for us.
- **Done when:** our version gives a Markdown table for page 302, with its title, unit and source page, and we have picked a tool.
- **First decision (changed in step 3b):** Camelot (`stream` mode) as the main table tool. On 80 known values from four Eicher pages, Camelot got 80 and Docling's best setting got 68.

### [x] Step 3: Score it
- **Build:** a script that compares Camelot's tables with the correct values in `tests/known_values.json` (taken from section 7 of the handoff).
- **Learn:** evaluation, like a test set in ML, and checking that the test itself works.
- **Done when:** every known row on pages 301 and 302 matches, including the five values on page 302 that PyMuPDF4LLM damaged, and the script catches a number we break on purpose.
- **Note:** this is a regression test (did we break something?), not an accuracy score.

### [ ] Step 3b: Add the other dev reports
- **Build:** 300 random table rows from HDFC Bank and the CAG report (`tests/answer_key_300.json`), a script that scores any tool on them, and a check that items add up to their total.
- **Learn:** bias, data leakage, and checks that need no labels.
- **Done when:** the script gives the scores below, the total check works on all three dev reports, and we have spot-checked about 10 rows of the answer key ourselves.

**Results so far.** A row is right only if its name and all its numbers are right.

| Tool | HDFC Bank (150) | CAG (150) | Total (300) |
|---|---|---|---|
| **Docling** (default settings) | 140 | 131 | **271 (90%)** |
| Camelot `stream` | 106 | 45 | 151 (50%) |
| Camelot `lattice` | 5 | 126 | 131 (44%) |

- **Decision:** Docling is the main table tool, and Camelot `stream` is the backup for pages that fail our checks. Our first test used only Eicher, so it picked the wrong tool.
- **Why we keep a backup:** on the four Eicher pages, Docling merged some rows and got 62 of 80 values with default settings, where Camelot got all 80.
- **Hard cases for Docling:** rows inside rows (19 misses) and a sideways table (9 misses). The last miss was one lost row name.
- **Limits:** the rows come from 43 pages of two dev reports, and the answer key was read from page pictures by Claude, then checked against the PDF's text. The real accuracy comes from step 7.

### [ ] Step 4: Find the important parts
Important means the main statements, any page strongly linked to them (key notes, summaries), and the key facts written in sentences, with or without numbers.

- **Build, for tables:** link pages that share the same exact figure and rank them (PageRank). An LLM reads only the first 300 characters of each page to label it (company, standalone or consolidated, statement, unit). Docling then runs only on the pages we pick, because it takes about 5 seconds a page.
- **Build, for text:** search every page for sentences with a number and a unit, such as "market share of 19.3%". Step 5 sends only these to an LLM.
- **Build, for headings:** list every heading with its page number, so an LLM can pick the important ones. This finds facts without numbers, such as an auditor's opinion.
  1. Use the PDF's outline if it has one. If not, take lines that are bigger than normal text **or bold**.
  2. If a page has no heading, use its first 300 characters.
  3. Give each heading a start and an end (where the next heading begins), so we know which text belongs to it.
  4. Keep repeated headings with their page numbers, because the standalone and consolidated reports use the same ones.
- **Headings status: built** (`reportx/headings.py`, run with `steps/step4_headings.py`). On 18 random dev pages it finds 55 of 56 headings, and 83% of what it picks is right. Pages it had never seen scored lower (46 of 56 before fixes), so expect about that on new reports.
- **To test:** whether the headings can also replace the first 300 characters for page labels. Then one LLM call does both jobs.
- **Learn:** ranking with a graph, classification, precision and recall.
- **Done when:** the page map in section 7 is reproduced automatically, the main statements match their known values, and it also finds the important pages in the other two dev reports.
- **First test:** the consolidated balance sheet ranked 1st in both Eicher and HDFC Bank. Cash flow pages ranked low (32nd to 67th), so the page labels are needed too. Not tested on the CAG report yet.
- **Why text needs its own search:** about 80% of number sentences in the three dev reports are outside the 100 most linked pages.
- **Why bold as well as big:** none of the three dev reports has an outline. In CAG only 13 of 426 pages have big text, but 340 have big or bold lines. "Opinion" and "Key Audit Matters" are bold at normal size.
- **Why not PageIndex:** we tried its free no-LLM mode. It found 10 of 10 headings we checked in Eicher, but only 3 of 10 in HDFC Bank and 5 of 9 in CAG. We borrow its idea of a start and end for each section.

### [ ] Step 5: Facts in paragraphs
- **Build, for numbers:** an LLM reads the sentences found in step 4, keeps the important ones, and turns them into a table if they fit together or a note if they don't.
- **Build, for headings:** an LLM picks the important headings from step 4, then reads the text under them and writes a short note with the source page. The heading only says "Opinion"; the fact is in the text below it.
- **Learn:** LLMs with structured output.
- **Done when:** it is scored on pages we labelled by hand, and every digit it returns is in the PDF text. For headings, it picks the main auditor's opinions (Eicher pages 197 and 291, HDFC Bank pages 344 and 457).

### [ ] Step 6: Checks and retry loop
- **Build:** number and accounting checks, a retry for pages that fail (turn a sideways page upright, or try Camelot), and the final Markdown file, connected with LangGraph.
- **Learn:** LangGraph and agent design.
- **Done when:** all 9 damaged figures in section 3 are flagged, no correct value is (including `-` for nil), and one run turns the PDF into one Markdown file.

### [ ] Step 7: Test on other reports
- **Build:** run it on the four test reports and hand-check rows picked at random.
- **Learn:** whether it generalises.
- **Done when:** we have real accuracy numbers, per value and per report, in the README.

## Still to decide

- Which kinds of headings count as important, to tell the LLM (before step 5).
- Which LLM to use (before step 5).
