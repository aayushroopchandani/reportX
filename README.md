# reportX

**AI data extractor agent for massive reports. Give it a 400-page PDF: it finds the data that matters, rebuilds the tables, turns numbers buried in paragraphs into new ones, and checks every figure against the source.**

Reports hide their most important data in two places: tables that break when you convert them, and paragraphs nobody turns into tables. reportX goes after both.

- **Tables** are extracted with their title, unit, source page and a description of what they show.
- **Numbers in text** become new tables wherever they fit together.
- **Key facts** that don't fit a table are kept as clear notes.
- **Every figure** is checked against the original PDF. If it can't be confirmed, it's flagged, never guessed.

The result is one clean Markdown file with the data that matters from the whole report.

> **Status:** early design. There is no working code yet; this README describes what is being built.

## Why

Annual, audit and business reports run to hundreds of pages, and the numbers that matter are scattered across tables and paragraphs. General PDF converters help, but they can break tables apart or silently change a figure: in one test, `5,633.88` came out as `563388` with no error.

## Example output

An illustration of the target format:

```markdown
## Consolidated Profit and Loss

Income and profit for the whole group, compared with the previous year.
Unit: ₹ crore | Source: PDF page 302

| Item                | FY2025-26 | FY2024-25 |
|---------------------|----------:|----------:|
| Revenue             | 23,407.56 | 18,870.35 |
| Other income        |  1,486.53 |  1,304.90 |
| Total income        | 24,894.09 | 20,175.25 |
| Profit for the year |  5,515.23 |  4,734.44 |
```

## How it will work

```
PDF → read pages → find the relevant ones → extract text and tables → check numbers → Markdown
                                                    ↑                       │
                                                    └──── retry failures ───┘
```

The main rule: an LLM may help decide what a number means, but the digits must come from the PDF itself.

## Roadmap

- [ ] Read the PDF and label its pages
- [ ] Extract the main financial statements
- [ ] Check extracted numbers against the source
- [ ] Extract important text and turn it into tables where possible
- [ ] Export to Markdown
- [ ] Test on reports from several companies
- [ ] Support more report types

The first version targets digital annual reports. Scanned PDFs will come later.

## Design notes

Test results, known problems and design ideas are in [data-extractor-handoff.md](data-extractor-handoff.md).
