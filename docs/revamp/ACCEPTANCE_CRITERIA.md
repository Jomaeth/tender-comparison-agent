# Acceptance criteria (each is judged only pass / fail)

Version v1 · 2026-11-29 · Drafted by the Coordinator; the repo owner may amend.
Each small stage (S1–S7) gets at most 3 rounds of "QA → fix"; if it still fails or needs a decision, it goes to the repo owner.

## 0. General

| ID | Criterion |
|---|---|
| G1 | No package is installed or downloaded; the tools use no network and call no model. |
| G2 | The tools never write into `input/`; output goes only to the output folder given. |
| G3 | The three existing commands in `SKILL.md` (extract → compare → render) still run as before. |
| G4 | The results for the original demonstration tenders (cited in the course slides) match the draft golden answers (the answers are not recorded in this document). |
| G5 | Running the same input twice gives exactly the same figures. |

## S1 Extraction

| ID | Criterion |
|---|---|
| E1 | All line items of both data sets (number, description, amount; plus unit, quantity and unit rate where present) match the golden answers. |
| E2 | Stated total, programme, deposit, warranty and validity match the golden answers; payment terms are complete, neither truncated nor mixed with other fields. |
| E3 | Every installed PDF reader either matches the golden answers or stops with a non-zero exit code. **It must never silently give a different result.** |
| E4 | No text layer, or no total or line items found: exit code 2, state the reason, produce no comparison containing figures. |
| E5 | Every extracted value is traceable: tender id + item / note / clause name. |

## S2 Common comparison basis

| ID | Criterion |
|---|---|
| B1 | Units are converted correctly (factors in the configuration file); the converted unit rate is within 0.5% of the golden answer. |
| B2 | A missing item with a benchmark price is filled back, stating "estimate" and the benchmark source in the same sentence. |
| B3 | A missing item with no benchmark price **must not be treated as 0**; that tender's like-for-like total is marked "incomplete" and takes no part in any "lowest" comparison. |
| B4 | A quoted quantity that differs from the tender reference quantity is flagged; the price is never silently changed. |
| B5 | When the gap between two like-for-like totals is no larger than the estimate range (high and low values), the report states that they cannot be placed in order. |
| B6 | Priced lines that match nothing, and unknown units, are listed, never dropped. |

## S3 Risk clause flags

| ID | Criterion |
|---|---|
| R1 | Every risk clause in the golden answers is found. |
| R2 | No over-reporting; negated sentences (for example "毋須訂金", no deposit required; "不設物價調整", no price adjustment) must not be flagged. |
| R3 | Every flag carries the tender id, note number or clause name, and an excerpt of the original text. |
| R4 | Thresholds and keywords come from the configuration file. |

## S4 Arithmetic check

| ID | Criterion |
|---|---|
| A1 | Quantity × unit rate ≠ amount: flag it and list both figures. |
| A2 | Line-item sum ≠ tender total: flag it and list both figures. |
| A3 | A tender with no error must have no arithmetic flag. |
| A4 | Nothing is silently corrected: the report shows both "stated in the tender" and "recalculated"; a person decides whether to correct. |
| A5 | The check program recalculates independently and agrees with the report. |

## S5 Recommendation draft

| ID | Criterion |
|---|---|
| D1 | `tools/check_recommendation.py`: more than 150 words (each English word or Chinese character counts 1; numbers do not count), or anything other than `- ` bullets → fail. |
| D2 | Wording that names a winner, recommends, appoints, awards, or says "best / best value / first choice" (English or Chinese) → fail. |
| D3 | Amounts, percentages, months and days in the draft must appear in the comparison result. |
| D4 | Tender ids are cited; 2–3 items needing clarification are listed. |
| D5 | A failing draft must not be printed into the PDF (the reasons are printed instead). |
| D6 | A program-generated fallback draft exists that passes D1–D4 (for use if the model fails on the day, labelled "Program-generated"). |

## S6 Approval block

| ID | Criterion |
|---|---|
| H1 | The director is named as decision-maker, with blank fields: supplier selected, approved sum (HK$), signature, date. |
| H2 | The tools never fill in those fields; no bidder is highlighted with shading or a "best"-type label. |
| H3 | Pre-signature checklist: arithmetic differences, estimated fill-backs, risk clauses, incomplete items. |

## S7 PDF

| ID | Criterion |
|---|---|
| P1 | Both the Chrome and the reportlab paths produce a PDF. |
| P2 | A4; DRAFT mark on the first page. |
| P3 | The PDF text layer of both paths contains: each tender's name and total, all risk flags, arithmetic findings, the approval block. |
| P4 | Visual check (QA turns the pages into images): no clipping, overlap or garbled characters. |

## Interface contract (builder and demonstration data both follow it)

**One command**
`python tools/run_pipeline.py --input <tender folder> --config <config.json> --out <output folder> [--recommendation <md>]`
exit 0 = a complete draft (findings are normal); exit 2 = blocked (extraction unreliable), no comparison figures produced.

**Check command**
`python tools/check.py [--stage S1..S7]` prints PASS / FAIL item by item; any FAIL gives a non-zero exit.
Golden answers: `checks-draft/golden_<set>.json`. **Only a person (the repo owner) may approve them** (`python tools/check.py approve --by <name>` moves them into `checks-locked/`); no agent may run approve. The screen must say when draft answers are used.

**Data sets**
- `legacy`: `input/tenders/` + `config/scope_benchmarks.json`
- Teaching cases: `teaching_package/case1..3/input/` (distributed separately, not committed to Git; see `TEACHING_PACKAGE.md`)

**`comparison.json` (in the output folder; golden answers compare only the fields they list)**
```json
{"tenders": [{
  "id": "A", "stated_total_hkd": 0, "recomputed_total_hkd": 0,
  "filled_items": ["scope_key"], "unpriced_items": ["scope_key"],
  "fill_hkd": 0, "like_for_like_hkd": 0, "like_for_like_complete": true,
  "arithmetic_findings": [{"type": "line_mismatch", "item": "3", "stated": 0, "expected": 0},
                          {"type": "total_mismatch", "stated": 0, "expected": 0}],
  "unit_findings": [{"item": "2", "scope_key": "x", "quoted_unit": "平方呎", "base_unit": "平方米",
                     "qty_in_base": 0.0, "rate_per_base": 0.0}],
  "qty_findings": [{"scope_key": "x", "quoted_qty_in_base": 0.0, "reference_qty": 0.0}],
  "risk_flags": ["deposit", "warranty", "validity", "escalation", "provisional", "conditional_programme"]
}]}
```
`recomputed_total_hkd` = the sum of the line items (quantity × unit rate where both exist, rounded to the dollar).
`like_for_like_hkd` = `stated_total_hkd` + `fill_hkd` (based on the stated total; the recalculation difference is listed separately for a person to decide).

**Configuration file** (backward compatible with the existing format)
`scope_items[]` may add: `unit` (base unit), `reference_qty`, `benchmark_low_hkd`, `benchmark_high_hkd`; `benchmark_hkd` may be `null` (no benchmark).
Top-level `units` (the Chinese unit names are those written in the tenders: square metre, square foot, metre, foot, item): `{"平方米": {"base": "平方米", "factor": 1}, "平方呎": {"base": "平方米", "factor": 0.092903}, "米": {"base": "米", "factor": 1}, "呎": {"base": "米", "factor": 0.3048}, "項": {"base": "項", "factor": 1}}`

**Demonstration tender layout** (the tenders are in Chinese)
- File name `Tender_<code>_<fictional company>.pdf`; the first line is the company name.
- Price table columns in this order: `項目 | 工程內容 | 單位 | 數量 | 單價 (HK$) | 金額 (HK$)` (item, description, unit, quantity, unit rate, amount); a lump-sum item has unit "項" and quantity 1. Quantities may have thousands separators or two decimals.
- Total line: `投標總價 1,234,000` (tender total).
- Term table labels: `施工期` (programme), `付款條款` (payment terms), `保修期` (warranty), `標書有效期` (validity).
- Notes are numbered from `1. `.
- Supplier, address and contact details must be obviously fictional (for example "示例供應商甲有限公司", Example Supplier A Ltd; no telephone, email or real street).
