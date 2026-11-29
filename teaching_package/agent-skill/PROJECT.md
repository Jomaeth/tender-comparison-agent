# PROJECT.md — Work context

## Purpose

Before signing, put several tenders for one job on the same basis. Decision owner: a director.

## Folder

| Path | Control | Content |
|---|---|---|
| `SKILL.md` `AGENT.md` `PROJECT.md` | `[LLM]` / `[HUM]` | Procedure, authority, context |
| `scripts/` | `[DET]` | Extraction, comparison, note check, report, one-command pipeline |
| `references/` | `[CFG]` | Brand settings, configuration template, human procedure |
| `brand_assets/` | — | Report logo |

Copy the whole folder to use it.

## Inputs

The tools read Chinese tenders, so the labels below are matched as written.

- `<input>`: one PDF with a text layer per bidder, named `Tender_<code>_<company>.pdf`.
- Price table: `項目 | 工程內容 | 單位 | 數量 | 單價 (HK$) | 金額 (HK$)` (item, description, unit, quantity, unit rate, amount); total line `投標總價 <amount>`.
- Term fields: `施工期` (programme), `付款條款` (payment terms), `保修期` (warranty), `標書有效期` (validity); notes numbered from `1. `.
- `<config>`: see `references/config.example.json`.

Layouts that do not fit are blocked, not guessed.

## Configuration `[CFG]`

`scope_items[]` (scope item, base unit, reference quantity, benchmark price with low and high values, may be `null`), `units` (conversion factors), `exclusion_keywords`, `risk_rules` (thresholds, keywords, `instruction_keywords`), `qty_tolerance_pct` (default 2).

## Environment

Python 3.10 or later; any one PDF text reader (PyMuPDF, pypdf, pdfminer.six, pdftotext); Chrome or Edge for PDF, otherwise reportlab. No network is needed during a run and nothing is installed.

## Data

Real tenders are confidential. Do not put them into public AI tools or public repositories without company approval.
