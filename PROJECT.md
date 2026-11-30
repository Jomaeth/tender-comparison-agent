# Tender Comparison Agent v2

## Outcome

An evidence-backed, offline dashboard for reviewing the supplied office fit-out quotations. The five sections are Overview, Scope comparison, Commercial terms, Source evidence and Human review. An optional A4 dashboard PDF remains available for the human gate.

## Files

- `tools/extract_tenders.py`: existing reader fallback chain, hardened reconciliation, bounded payment fields, source-page text and SHA-256 hashes.
- `tools/compare_tenders.py`: original benchmark arithmetic and six risk rules; missing/unreconciled stated totals now fail closed.
- `tools/analyse_dashboard.py`: structured evidence, risk sources, unpriced review issues and source-range sensitivity.
- `tools/build_dashboard.py`: standalone HTML with inline styles, scripts, logo, data and original PDFs.
- `tools/render_dashboard_pdf.py`: optional dashboard print using existing Chrome/Edge and an isolated output-folder profile.
- `tools/run_pipeline.py`: the single runtime entry point.
- `dashboard/`: editable buildless HTML/CSS/JavaScript; no package manager or build service.
- `config/`: scope prices/rules and legacy brand configuration. Current visual tokens are in `brand_assets/odd-tokens.css`.
- `tests/`: data and security regression checks. Optional browser QA is `tools/browser_check.cjs`.

## Boundaries

The comparison covers the four configured scope checks, not every technical specification. C's design/services and enhanced warranty remain in its total. No unsupported value deduction is made. B's unpriced note 9 exclusions, provisional sums and escalation remain open.

The waste allowance stays HK$45,000. The stated HK$35,000–50,000 range has a different arithmetic midpoint; the dashboard explicitly flags this configuration issue and shows only a source-based sensitivity range. The sensitivity is not an approved replacement price.

## Local data

Inputs and outputs are never committed or uploaded. The standalone output contains original source PDFs and must be handled as confidential where real quotations are used. Browser review state is local and keyed to source hashes. No server stores it, and nothing is sent externally.

The demo parser targets the Chinese quotation formats in this job. Other document layouts need a controlled parser/configuration update and fresh validation. When page boundaries cannot be extracted by the installed reader, the source text remains available without asserted page numbers.
