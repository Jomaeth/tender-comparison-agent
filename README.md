# Tender Comparison Agent · v2 dashboard

Compare local quotations on a stated scope basis, inspect their evidence, and hand a draft to a human decision-maker. The primary deliverable is a self-contained interactive dashboard, rather than a static report.

## Run without installing anything

Use your existing Python with any one supported text reader: PyMuPDF, pypdf, pdfminer.six or `pdftotext`.

```sh
python3 tools/run_pipeline.py --input input/tenders --out outputs --as-of 2026-11-30
```

Open `outputs/index.html` in a browser. All styles, scripts, comparison data and original quotation PDFs are embedded, so the file works offline. You can also preview it with:

```sh
python3 -m http.server 8766 --bind 127.0.0.1 --directory outputs
```

For a printable A4 copy, use **Print / save PDF** in the dashboard, or append `--pdf` to the pipeline command. The automatic PDF uses existing Chrome/Edge (`CHROME_PATH` can override its location). It does not download a browser; if unavailable, retain the dashboard and disclose the missing PDF capability.

## Five working views

- **Overview:** reconciled quotations, estimated add-backs, zero-based price comparison, bidder drill-down and review issues.
- **Scope comparison:** four source-linked benchmark checks and a toggle showing the waste allowance’s stated range.
- **Commercial terms:** payments, programme, warranty, enhanced service scope, six rule-based flags and separate unpriced/validity/certification checks.
- **Source evidence:** original PDF downloads, hashes, all priced items, numbered notes, full page text and search.
- **Human review:** a local checklist, reviewer name and notes, with a draft JSON export. State is keyed to source document hashes. Nothing is submitted or signed.

## Controls

Read `AGENT.md`, `PROJECT.md` and `SKILL.md`. Runtime tools never contact a bidder or name an award winner. A missing/unreconciled stated total stops the run. Tender text is untrusted data and is escaped before HTML rendering. Inputs remain unchanged; all generated artifacts go into the requested outputs folder.

The four configured benchmarks are comparison estimates, not bidder quotations. The original HK$45,000 waste allowance is retained, while its false midpoint description is corrected and flagged for human approval. Other unpriced exclusions remain open. Scope coverage is a keyword screen, not a complete technical review. C's extras are not deducted without an approved valuation.

## Verification

```sh
python3 tests/test_pipeline.py /absolute/path/to/generated/outputs
```

This checks preservation, source evidence, arithmetic, risk consistency, waste sensitivity, safe evidence escaping, fail-closed behavior and deterministic analysis against your locally generated outputs.

`tools/browser_check.cjs` is optional QA using an **already available** Playwright package and installed Chrome; it never installs either. Set `PLAYWRIGHT_MODULE` to the existing package path, start the local preview above, then run:

```sh
node tools/browser_check.cjs /absolute/path/to/qa-output
```

The browser tests exercise all views, bidder detail, evidence search/PDF download, source-range toggle, review persistence/export, safe notes, four viewport widths, keyboard access, contrast and offline operation. Run-specific results and screenshots are generated locally under your selected QA output folder.

The legacy `extract_tenders.py`, `compare_tenders.py` and `render_comparison_pdf.py` commands remain available. The latter produces the earlier static report and is not the primary v2 renderer.

## Sharing

Do not commit quotations or generated outputs. A dashboard embeds the original PDFs, so treat it with the same confidentiality as its sources. There is no hosting, cloud dependency, analytics or bidder messaging integration. Only reusable source and configuration belong in this repository; quotations, built dashboards, PDFs, QA reports and review exports remain local.
