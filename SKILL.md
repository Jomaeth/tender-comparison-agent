---
name: tender-comparison-agent
description: Compare local quotations in a traceable interactive dashboard and optional PDF; stop for human review.
---

# Procedure v2

Read AGENT.md and PROJECT.md first.

1. **[DET] Extract** every quotation, including small print, using the existing installed reader fallback chain. Require a stated total and reconciliation to priced items. Preserve source page text and document hashes.
2. **[DET + CFG] Compare** using only configured benchmark values. State add-backs as estimates and cite the original item/numbered note. Preserve six risk-screening rules.
3. **[DET] Audit** source references, open exclusions, current-validity questions, additional services and benchmark inconsistencies. Calculate sensitivity only from a stated source range. Do not replace the configured rate.
4. **[DET] Build the dashboard**: summary, zero-based price chart, comparable totals, scope matrix, commercial terms/risk register, original source PDFs and searchable source text, local draft review checklist. No network or package installation.
5. **[DET] Export** an A4 dashboard PDF with `--pdf` if an existing browser is available. Otherwise retain the dashboard and disclose the missing PDF capability; do not install a browser. Print evidence must include all bidders, regardless of current screen filters.
6. **[LLM, optional] Draft clarifications** in at most 150 English words, using bullets and explicit source references. No winner.
7. **[HUM] Stop.** The named person confirms scope and allowances, sends any clarification personally, decides and signs. Browser checks and JSON export do not approve an award.

## Run

```sh
python3 tools/run_pipeline.py --input input/tenders --out outputs --as-of YYYY-MM-DD --pdf
```

Without `--pdf`, the core dashboard needs only an existing PDF reader and Python. Open `outputs/index.html` directly, or serve that folder locally. Runtime outputs stay in the selected outputs directory.

## Report

Link the dashboard and any PDF; give stated and comparable totals, estimate limitations, material risks and the human gate status. Do not name an award winner. Do not contact bidders or upload documents.
