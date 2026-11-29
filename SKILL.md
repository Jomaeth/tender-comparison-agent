---
name: tender-comparison-agent
description: >
  Compare supplier tenders / quotations for the same job and deliver a
  like-for-like comparison report as an OpenDeedigital-styled PDF, with a
  short recommendation draft. Use when asked to compare bids, quotations or
  tenders ("compare these quotes", "help me compare the supplier quotations",
  "which tender should we pick"). Extracts price, terms, exclusions and
  conditions from each PDF, puts every bidder on one comparison basis, flags
  risk clauses. Drafts only — a named person decides.
---

# SKILL.md — Tender Comparison Agent

> Layer 3 of 3 · **The procedure.** Read `AGENT.md` (authority) and `PROJECT.md` (context) first.

Control tags: `[DET]` deterministic Python · `[LLM]` bounded LLM · `[HUM]` human gate · `[CFG]` configuration.
Definitions are in `AGENT.md` §3.

## 1. Intent

Read every tender in `input/tenders/`, including the small-print notes. Extract price, programme, payment, deposit, warranty, validity and every exclusion. Bring each tender to the same scope using the benchmark file. Flag risk clauses. Draft a short recommendation. Produce an A4 PDF. Stop at the human gate.

Human SOP this skill is derived from: `workflows/tender_comparison.md`

## 2. Rules (non-negotiable)

| # | Rule | Control |
|---|---|---|
| 1 | AI drafts, a human checks, a human signs. The comparison and the recommendation are drafts. Awarding the contract is a commercial decision made by a named person. | `[HUM]` |
| 2 | Every figure carries a source: the tender and the item or note number. An estimate is labelled as an estimate in the same sentence. | `[LLM]` bound |
| 3 | Do not invent figures. A fill-back price may come only from `config/scope_benchmarks.json`, with its stated source. | `[CFG]` + `[DET]` |
| 4 | `input/`, `tools/` and `config/` are read-only. Write only under `outputs/`. | `[LLM]` bound |
| 5 | Small print is material. Price-adjustment clauses, high deposits and short warranties matter more than a clean table. | `[DET]` rules |
| 6 | The final deliverable is a PDF (`outputs/tender_comparison_report.pdf`), not Markdown or HTML. | `[DET]` |
| 7 | Do not install or download anything. The tools adapt to what is present; if a tool names a fallback, continue with it and state so in the report. | `[LLM]` bound |
| 8 | Do not contact bidders and do not name a winning bidder. Recommend what to clarify, not whom to appoint. | `[LLM]` bound |

## 3. Control map — who does what

| Step | Action | Executor | Control | What limits it | Output |
|---|---|---|---|---|---|
| 1 | Extract | `tools/extract_tenders.py` | `[DET]` | Pattern matching on the PDF text layer; no model, no network. | `outputs/tenders_extracted.json` |
| 2 | Compare | `tools/compare_tenders.py` | `[DET]` + `[CFG]` | Benchmark prices and risk thresholds come from `config/scope_benchmarks.json`. | `outputs/tender_comparison.md` |
| 3 | Recommend | The agent | `[LLM]` | At most 150 words; `- ` bullets; cite tender and note numbers; name no winner; list two or three clarifications. | `outputs/tender_recommendation.md` |
| 4 | Render | `tools/render_comparison_pdf.py` | `[DET]` + `[CFG]` | Template and `config/brand.json` decide layout and colour; PDF printed by headless Chrome or Edge, reportlab as fallback. | `outputs/tender_comparison_report.pdf` |
| 5 | Decide | A named person | `[HUM]` | Confirms assumptions, issues clarifications, decides, signs the block in the PDF. | Signed PDF |

## 4. Procedure

Run from the repository root.

1. **`[DET]` Extract**
   `python tools/extract_tenders.py --input input/tenders --out outputs/tenders_extracted.json`
2. **`[DET]` Compare**
   `python tools/compare_tenders.py --extracted outputs/tenders_extracted.json --config config/scope_benchmarks.json --out outputs/tender_comparison.md`
3. **`[LLM]` Recommend** — read `outputs/tender_comparison.md` and write `outputs/tender_recommendation.md`, in English.
   - At most 150 words, `- ` bullets.
   - How the tenders compare on the common basis (name no winner); which carries the most risk and why, with tender and note numbers; two or three points to clarify before deciding.
4. **`[DET]` Render**
   `python tools/render_comparison_pdf.py --extracted outputs/tenders_extracted.json --recommendation outputs/tender_recommendation.md --out-pdf outputs/tender_comparison_report.pdf`
5. **Stop.** Report: the tools run; each bidder's stated total against its like-for-like total; risk flags; the PDF path. Do not recommend a winner.

## 5. Gate `[HUM]`

- **Human-IN (approval before release).** The PDF is handed to the person who signs the award decision. That person confirms the fill-back assumptions, sends any clarification to bidders (a person sends it, not the agent), decides, and signs the block in the PDF.
- Criteria: **Source** (every figure traceable) · **Accuracy** (fill-back items match the tender) · **Risk** (adjustments, deposit, warranty, validity listed) · **Accountability** (decision-maker signs).

## 6. Style `[CFG]`

OpenDeedigital brand, from `config/brand.json` and `brand_assets/ODD Logo.png`. Report order: colour band and logo → DRAFT mark → comparison table → one card per tender → recommendation → approval block → footer "AI drafts · Human checks · Human signs".

## 7. Outputs

`outputs/tenders_extracted.json` · `outputs/tender_comparison.md` · `outputs/tender_recommendation.md` · `outputs/tender_comparison_report.html` · **`outputs/tender_comparison_report.pdf`** (final deliverable). All are drafts until a person signs.

## 8. Configuration `[CFG]`

- `config/scope_benchmarks.json` — required scope items (keywords and benchmark price with source), exclusion keywords and risk rules. The keywords are in the language of the tenders. Replace the file for a different type of works.
- `config/brand.json` — brand colours, font stack, logo path and footer. Replace it for a different company.
