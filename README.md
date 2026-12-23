# reportX

**AI agent that turns massive financial reports into clean, structured Markdown, with every number checked against the source PDF and traced to its page.**

> **Status:** early design. There is no working code yet; this README describes what is being built.

## Why

Annual, audit and business reports run to hundreds of pages, and the numbers that matter are scattered across tables and paragraphs. General PDF converters help, but they can break tables apart or silently change a figure: in one test, `5,633.88` came out as `563388` with no error.

reportX aims to extract the important data and to flag any number it can't confirm.

## What it will do

- **Extract tables** as Markdown tables, each with a title, unit, source page and short description.
- **Build tables from text** when a paragraph contains numbers that belong in one.
- **Keep important text** as notes when it doesn't fit a table.
- **Check the numbers** against the text of the original PDF, and flag mismatches instead of guessing.
- **Handle large reports** without sending every page to an LLM.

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
