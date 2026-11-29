# tender-comparison-agent

**AI2C (HKIC) class demo.** 本 repo 為 AI2C（HKIC）課堂示範。

An agent skill that puts several tender PDFs for the same job on one like-for-like basis, checks the arithmetic, flags risk clauses and produces an **OpenDeedigital-styled A4 PDF comparison report** (with a short findings note and a blank approval block). The input tenders are Chinese; the documents and the report are in English, with tender text quoted as written. **The agent only compares and flags and never picks a winning bidder; the price decision is signed by a director.**

## 架構簡介（繁體中文）

整個技能分三層，agent 依次閱讀：

| 層 | 檔案 | 內容 |
|---|---|---|
| 1 | [`PROJECT.md`](PROJECT.md) | 工作背景：目的、檔案、資料處理、環境、開啟方法 |
| 2 | [`AGENT.md`](AGENT.md) | 權限層：代理的角色、可做及絕不可做的事 |
| 3 | [`SKILL.md`](SKILL.md) | 執行程序；每步標示 `[DET]` 確定性 Python、`[LLM]` 受限模型、`[HUM]` 人手關卡、`[CFG]` 設定 |

`AGENTS.md` 與 `AGENT.md` 不同：`AGENTS.md` 是 Codex 及同類工具自動載入的入口檔；`AGENT.md` 是 PROJECT / AGENT / SKILL 結構中的權限層（角色及權限）。

```
tender-comparison-agent/
├── PROJECT.md / AGENT.md / SKILL.md   [md]      三層：背景 · 權限 · 程序（每步標 DET / LLM / HUM / CFG）
├── AGENTS.md                          [md]      Codex / agent 入口
├── workflows/tender_comparison.md     [md]      人手做法 SOP —— 技能依此撰寫
├── tools/                             [python]
│   ├── extract_tenders.py                       1 抽取（讀不穩便停，exit 2）
│   ├── compare_tenders.py                       2 比較（單位 · 數量 · 算術 · 補回 · 風險）
│   ├── check_recommendation.py                  3 檢查模型撰寫的摘要 + 後備草稿
│   ├── render_comparison_pdf.py                 4 輸出 PDF
│   ├── run_pipeline.py                          一條指令完成全部
│   └── check.py                                 逐階段 PASS / FAIL
├── tests/                             [python]  單元測試（合成文字，毋須 PDF）
├── config/                            [config]  範圍項目 · 基準價 · 風險規則 · 品牌
├── teaching_package/                            agent-skill/（可複製）+ verify.py；案例資料不入 Git
├── input/tenders/                     [input]   標書 PDF —— 不會提交
└── outputs/                           [output]  唯一寫入位置；最終成品為 .pdf
```

流程：

```
<標書>/*.pdf
   │  extract_tenders.py                    python · 嚴格語法；讀不穩便停
   ▼
tenders_extracted.json
   │  compare_tenders.py + 設定檔           python · 單位／數量／算術／補回／風險
   ▼
tender_comparison.md + comparison.json
   │  agent 讀表，依 SKILL.md 第 3 步       模型 · 只比較及標示
   ▼
tender_recommendation.md ── check_recommendation.py（不合格便不列印）
   │  render_comparison_pdf.py              python · 模板 → Chrome（後備 reportlab）
   ▼
tender_comparison_report.pdf               DRAFT · 核對清單 · 空白批准欄
   ▼
董事：核對 · 由人向投標者澄清 · 決定 · 簽署        （人手關卡）
```

數字全部由 Python 計算；模型只讀表及撰寫摘要；版面由模板及品牌設定決定。

## Data policy

This repository holds instructions, tools and configuration only. Demonstration tender PDFs and generated reports stay on the presenter's machine (`input/` and `outputs/` are git-ignored).

## Run

Nothing needs to be installed; the tools use what is already on the machine.

```powershell
python tools/run_pipeline.py --input input/tenders --config config/scope_benchmarks.json --out outputs
```

Teaching package (see `teaching_package/00_READ_ME.md`). **The case data and answers are not in Git; obtain them separately and put them into `teaching_package/`:**

```powershell
python tools/run_pipeline.py --input teaching_package/case2/input --config teaching_package/case2/input/config.json --out outputs/case2
```

```powershell
python teaching_package/verify.py
```

Exit code 0 = a complete draft (findings are normal); 2 = blocked (extraction is not reliable) and no comparison figures are produced.

To use an agent (Codex / Claude Code), open this folder; it reads `AGENTS.md` and then follows `SKILL.md`:

```
Follow SKILL.md: compare the tenders in input/tenders and produce the PDF comparison report. Compare and flag only; do not pick a winner.
```

## Checks

```powershell
python -m unittest discover -s tests
```

```powershell
python tools/check.py
```

Tender data and golden answers are not in Git. When they are missing, `check.py` and `verify.py` list what is missing and stop with exit code 2; they do not report PASS. The answers are drafts (the screen says so until the repo owner has approved them). Only the repo owner may approve and lock them; an agent must not run that command.

## Readers and limits

The tools try all of PyMuPDF / pypdf / pdfminer.six / `pdftotext` that are present. **Not every reader can read every layout** (the run is blocked when no reader gives a reliable result), and it also stops when two readers succeed but disagree on a figure. Scanned documents (no text layer) are not supported. Risk flags are keyword rules and can miss a clause, so the decision-maker still reads the original documents.

## Input data

`input/` is never committed: tenders are project documents.

## Requirements

Python 3.10+. PDF output uses a local Chrome / Edge, otherwise reportlab. No API key and no network are needed.
