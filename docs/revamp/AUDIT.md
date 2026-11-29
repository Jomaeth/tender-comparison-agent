# Audit of the existing repo (Tender Comparison Agent)

Date: 2026-11-29. Baseline: `main` @ `18c3de5`

This document is part of a public repo and **contains no demonstration data or answer figures**.

## 1. Demonstration data

The three demonstration tenders at the time of the audit existed only on the local machine, were not tracked by Git, and were judged to be fictional teaching data. Slides and teaching material always refer to bidders by code. New teaching material uses names that are obviously fictional; demonstration data and answers are distributed separately and not committed to Git.

## 2. What existed (at the time of the audit)

| Item | Content |
|---|---|
| Tools | `extract_tenders.py` (extraction), `compare_tenders.py` (fill-back and risk flags), `render_comparison_pdf.py` (HTML / PDF) |
| Configuration | `scope_benchmarks.json`, `brand.json` |
| Documents | `PROJECT.md` / `AGENT.md` / `SKILL.md` / `workflows/` |
| Tests | **No** tests, check loop or golden answers |

## 3. Trial run

With the default reader (PyMuPDF), the whole process passed and produced a PDF. Forcing other readers with `TENDER_PDF_BACKEND`:

| Reader | Result |
|---|---|
| pypdf | Amounts correct; payment terms mixed with other fields |
| pdfminer | **Item descriptions and amounts shifted by one row**; the like-for-like totals and the "lowest" bidder changed with them; **the program reported no error** |
| pdftotext | **Figures seriously wrong**; the screen only printed `CHECK`, the process still produced the comparison table, exit code 0 |

## 4. Weaknesses

| # | Severity | Problem |
|---|---|---|
| W1 | High | Extraction errors did not stop the process (see the table above). The README said any reader would do, which was untrue. |
| W2 | High | No arithmetic check: unit rate × quantity was not verified; a line-item / total mismatch was only printed on screen and did not reach the report. |
| W3 | High | Units (square feet / square metres, etc.) and quantity differences were not handled. |
| W4 | High | No tests or golden answers. |
| W5 | Medium | Risk flags did not cite note numbers, contrary to the `SKILL.md` rule; negated sentences were misjudged. |
| W6 | Medium | No program checked the limits on the recommendation draft; step 3 asked for "which is the best value", close to making the choice for the person. |
| W7 | Medium | The report highlighted a single bidder with shading and a label; especially misleading when the gap was far smaller than the estimating error. |
| W8 | Medium | The configuration file said one benchmark price was the midpoint of a range, but the value entered was not the arithmetic midpoint. **The repo owner decided on 2026-11-29 to use the midpoint.** |
| W9 | Medium | No handling for a missing item with no benchmark price. |
| W10 | Low | Payment-term text was truncated. The signature block did not state the decision-maker's role, the approved sum or what must be checked before signing. |
| W11 | Low | The README's `pip install` instruction contradicted the "no install" rule. |
