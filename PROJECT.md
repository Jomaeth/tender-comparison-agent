# PROJECT.md — Tender Comparison Agent

> Layer 1 of 3 · **The work context: what is being done, with what, by whom.**
> Layer 2 `AGENT.md` = role and authority · Layer 3 `SKILL.md` = procedure.

## 1. Purpose

- Compare two or more supplier tenders for the same job on one like-for-like basis, flag risk clauses, and deliver a branded A4 PDF report with a short recommendation draft and an approval block.
- Decision owner: a named person (for example the commercial manager or quantity surveyor). The agent prepares; the person decides.

## 2. The three-layer model

```
PROJECT.md   what is the work, which data, which standards        → written by the practitioner
AGENT.md     who the agent is, what it may and must never do       → written by the practitioner
SKILL.md     the ordered procedure; each step tagged DET/LLM/HUM   → written by the practitioner
   │
   ├── tools/      [DET]  Python: extraction, comparison, rendering
   ├── config/     [CFG]  JSON: benchmark prices, risk thresholds, brand
   └── workflows/  [HUM]  the human SOP the skill was derived from
```

## 3. Files and who owns them

| Path | Type | Control | Owner | Purpose |
|---|---|---|---|---|
| `PROJECT.md` `AGENT.md` `SKILL.md` | `.md` | `[LLM]` bound / `[HUM]` | Practitioner | Instructions the model follows. |
| `workflows/tender_comparison.md` | `.md` | `[HUM]` | Practitioner | The human SOP in plain language. |
| `tools/extract_tenders.py` | `.py` | `[DET]` | Developer | Reads each tender PDF and extracts price, items, terms, exclusions and notes by pattern matching. |
| `tools/compare_tenders.py` | `.py` | `[DET]` | Developer | Fills excluded scope back at benchmark prices and applies risk rules. |
| `tools/render_comparison_pdf.py` | `.py` | `[DET]` | Developer | Builds the branded HTML and prints it to PDF. |
| `config/scope_benchmarks.json` | `.json` | `[CFG]` | Practitioner | Required scope items, benchmark prices with sources, risk thresholds. |
| `config/brand.json` | `.json` | `[CFG]` | Brand owner | Colours, fonts, logo path, footer. |
| `input/tenders/` | PDFs | — | Project team | Tender documents. **Local only. Never committed.** |
| `outputs/` | generated | — | Agent / tools | Extracted data, comparison table, recommendation, final PDF. **Local only. Never committed.** |

## 4. Data handling

- This repository contains **instructions, tools and configuration only**. Demonstration tender documents and the generated reports are kept on the presenter's machine and are excluded by `.gitignore`.
- Real tender documents are confidential. Do not place them in a public tool or a public repository.
- The agent never contacts bidders. Clarification requests, if any, are sent by a person.

## 5. Environment

- Python 3.10 or later. One PDF text reader is sufficient; the tool uses whichever is already installed (PyMuPDF, pypdf, pdfminer.six or poppler).
- PDF output uses headless Chrome or Edge if present, otherwise reportlab. Nothing needs to be downloaded during a run.

## 6. Run

```bash
python tools/extract_tenders.py    --input input/tenders --out outputs/tenders_extracted.json      # [DET]
python tools/compare_tenders.py    --extracted outputs/tenders_extracted.json \
                                   --config config/scope_benchmarks.json --out outputs/tender_comparison.md   # [DET]
# The agent now writes outputs/tender_recommendation.md (<= 150 words)                            # [LLM]
python tools/render_comparison_pdf.py --extracted outputs/tenders_extracted.json \
       --recommendation outputs/tender_recommendation.md --out-pdf outputs/tender_comparison_report.pdf  # [DET]
```

## 7. Opening this project in Codex

1. Open Codex and choose **Open folder**; select the folder that contains this file.
2. Confirm that `input/tenders/` contains the tender PDFs (local copies).
3. Codex reads `AGENTS.md`, which points to `AGENT.md`, `PROJECT.md` and `SKILL.md`.
4. Enter the instruction:

```
Follow SKILL.md. Compare the tenders in input/tenders and produce the PDF comparison report.
Do not name a winner. Stop at the human gate.
```

## 8. Glossary

| Term | Meaning |
|---|---|
| Like-for-like | All bidders priced on the same scope. |
| Fill-back (add-back) | Adding the benchmark price of an excluded item to a bidder's total. |
| Provisional sum | A placeholder amount that may change. |
| Human gate | A point where the process stops for a named person. |
