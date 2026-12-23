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

## Rules

- Build one small step at a time, and understand it before moving on.
- Write each step as a plain Python function with a clear input and output. LangGraph comes in at step 6.
- An LLM may decide what a number means, but the digits must come from the PDF.
- If a number can't be confirmed, flag it. Never guess.

## Steps

### [x] Step 1: Look inside one page
- **Build:** open PDF page 302 (consolidated profit and loss) and print its raw data.
- **Learn:** what a PDF really stores: characters at positions, usually with no "table" inside.
- **Done when:** we can list every word on the page with its position.

### [ ] Step 2: Rebuild one table
- **Build:** turn page 302 into a Markdown table in two ways: our own small version using word positions, and Docling.
- **Learn:** how rows and columns come from positions (same row = same distance from the top, same number column = same right edge), and what a ready-made tool does for us.
- **Done when:** both versions give a Markdown table for page 302, with its title, unit and source page.

### [ ] Step 3: Score it
- **Build:** a script that compares both versions with the correct values in section 7 of the handoff. Keep the better one.
- **Learn:** evaluation, like a test set in ML, and choosing a tool by its score.
- **Done when:** both versions have a score, and the one we keep matches every known value for page 302, including the five that PyMuPDF4LLM damaged.

### [ ] Step 4: Find the important pages
- **Build:** label all 430 pages (company, standalone or consolidated, statement, unit), then run step 2 on the ones that matter.
- **Learn:** classification, precision and recall.
- **Done when:** the page map in section 7 is reproduced automatically, and the main statements match their known values.

### [ ] Step 5: Numbers in paragraphs
- **Build:** use an LLM to pull numbers out of text, then make a table or a note.
- **Learn:** LLMs with structured output.
- **Done when:** it is scored on pages we labelled by hand, and every digit it returns is in the PDF text.

### [ ] Step 6: Checks and retry loop
- **Build:** number and accounting checks, a retry for failures, and the final Markdown file, connected with LangGraph.
- **Learn:** LangGraph and agent design.
- **Done when:** all 9 damaged figures in section 3 are flagged, no correct value is (including `-` for nil), and one run turns the PDF into one Markdown file.

### [ ] Step 7: Test on other reports
- **Build:** run it on five other companies' reports and check the results by hand.
- **Learn:** whether it generalises.
- **Done when:** we have real accuracy numbers, per value and per report, in the README.

## Still to decide

- What counts as "important data" in a report (before step 4).
- Which LLM to use (before step 5).
