# tender-comparison-agent

Agent skill: put several tender PDFs for the same job onto one comparison basis, flag the risk clauses, and produce an **OpenDeedigital-styled A4 PDF comparison report** (with a recommendation draft and an approval signature block). AI drafts; a person decides. No winning bidder is named.

**Data policy:** this repository holds instructions, tools and configuration only. Demonstration tender PDFs and generated reports stay on the presenter's machine (`input/` and `outputs/` are git-ignored).

## Structure

```
tender-comparison-agent/
├── PROJECT.md                      [md]      Layer 1 · work context
├── AGENT.md                        [md]      Layer 2 · role and permissions
├── SKILL.md                        [md]      Layer 3 · procedure (each step tagged DET / LLM / HUM / CFG)
├── AGENTS.md                       [md]      Codex / agent entry point, pointing to the three files above
├── README.md                       [md]      this overview
├── workflows/
│   └── tender_comparison.md        [md]      the human SOP the skill was written from
├── tools/                          [python]  3 deterministic tools
│   ├── extract_tenders.py                    1 EXTRACT
│   ├── compare_tenders.py                    2 COMPARE
│   └── render_comparison_pdf.py              3 RENDER to PDF
├── config/
│   ├── scope_benchmarks.json       [config]  scope items · benchmark prices · risk rules
│   └── brand.json                  [config]  OpenDeedigital colours · fonts · logo
├── brand_assets/ODD Logo.png       [asset]
├── requirements.txt                [text]    Python packages
├── input/tenders/                  [input]   tender PDFs, never committed
└── outputs/                        [output]  where the tools and the agent write; the final file is a .pdf
```

| File or folder | What it is | 中文說明 |
|---|---|---|
| [`PROJECT.md`](PROJECT.md) | Layer 1: purpose, files, data handling, environment, how to open in Codex. | 第一層（工作背景）：說明目的、檔案、資料處理方式、執行環境及於 Codex 開啟的方法。 |
| [`AGENT.md`](AGENT.md) | Layer 2: role, permissions, and how the model is constrained. | 第二層（角色與權限）：界定代理的身分、可為與不可為之事，以及對模型的約束方式。 |
| [`SKILL.md`](SKILL.md) | Layer 3: ordered procedure; every step is tagged `[DET]` deterministic Python, `[LLM]` bounded LLM, `[HUM]` human gate or `[CFG]` configuration. | 第三層（執行程序）：按次序列出各步驟，並標示其屬確定性程式、受限模型、人手關卡或設定。 |
| [`AGENTS.md`](AGENTS.md) | Entry point that Codex and similar agents load automatically. | 入口檔案：Codex 及同類代理工具自動載入，並指引其閱讀上述三個檔案。 |
| `README.md` | This overview. | 本儲存庫的總覽說明。 |
| [`workflows/tender_comparison.md`](workflows/tender_comparison.md) | The human standard operating procedure that `SKILL.md` follows. | 人手標準作業程序，為 `SKILL.md` 的編寫依據。 |
| `tools/extract_tenders.py` | Tool 1: reads each tender PDF and extracts price, line items, terms and notes. | 工具一（抽取）：讀取每份標書 PDF，抽取總價、分項、條款及附註。 |
| `tools/compare_tenders.py` | Tool 2: adds excluded scope back at benchmark prices and applies the risk rules. | 工具二（比較）：以基準價補回標書不包括的範圍，並套用風險規則。 |
| `tools/render_comparison_pdf.py` | Tool 3: builds the branded A4 report and prints it to PDF. | 工具三（輸出）：按模板生成品牌化 A4 報告並輸出為 PDF。 |
| `config/scope_benchmarks.json` | Required scope items, benchmark prices with their basis, and risk thresholds. | 設定檔：載列必需範圍項目、基準價及其依據，以及風險門檻。 |
| `config/brand.json` | Colours, fonts, logo path and footer of the report. | 設定檔：載列報告的色彩、字體、標誌路徑及頁腳。 |
| `brand_assets/ODD Logo.png` | Logo printed on the report. | 報告所用的公司標誌。 |
| `requirements.txt` | Python packages the tools can use. | 工具可使用的 Python 套件清單。 |
| `input/tenders/` | Tender PDFs, one per bidder. Local only; see [`input/README.md`](input/README.md). | 標書存放位置（每名投標者一份 PDF）；僅存於本機，不提交至版本控制。 |
| `outputs/` | Everything the tools and the agent write. Local only. | 工具及代理的唯一寫入位置；內容僅存於本機。 |
| `.gitignore` | Keeps tender documents and generated reports out of Git. | 排除標書文件及生成報告，使其不會提交至 Git。 |

## Which parts are .md and which are Python

| Type | Files | Written by | Role |
|---|---|---|---|
| `.md` | `SKILL.md` | Someone who knows how to read tenders | Tells the agent the objective, the rules, which tool to use when, when to stop, and the delivery format |
| `.md` | `workflows/tender_comparison.md` | Same person | The manual method written step by step (SOP); `SKILL.md` is its agent version |
| `.py` | `tools/*.py` | Developer | Deterministic calculation and templating: the same input always gives the same output; no model, no network |
| `.json` | `config/*.json` | Tender practitioner / brand owner | Business parameters and brand: change these without changing code |

## Deterministic tools

| # | Tool | Reads | Writes | Does |
|---|---|---|---|---|
| 1 | `extract_tenders.py` | `input/tenders/*.pdf` | `outputs/tenders_extracted.json` | From each PDF: company, total price, line items, duration, deposit, payment, warranty, validity, notes |
| 2 | `compare_tenders.py` | JSON + `scope_benchmarks.json` | `outputs/tender_comparison.md` | Adds excluded items back (at benchmark prices with a stated basis) to give a like-for-like total; risk flags; points to clarify |
| 3 | `render_comparison_pdf.py` | JSON + recommendation `.md` + `brand.json` + logo | `outputs/tender_comparison_report.html` and **`.pdf`** | OpenDeedigital-styled A4 report: colour band, comparison table, one card per tender, recommendation, approval signature block |

## How the output is produced

```
input/tenders/*.pdf
   │  1 extract_tenders.py                                  (python · deterministic)
   ▼
outputs/tenders_extracted.json
   │  2 compare_tenders.py + scope_benchmarks.json          (python · deterministic)
   ▼
outputs/tender_comparison.md          ← comparison table, add-back detail, risk clauses
   │  the agent reads the table and follows SKILL.md step 3 (model · drafting)
   ▼
outputs/tender_recommendation.md      ← recommendation draft, 150 words at most
   │  3 render_comparison_pdf.py + brand.json + logo        (python · template, printed by headless Chrome)
   ▼
outputs/tender_comparison_report.pdf  ← final deliverable (A4 · OpenDeedigital style · DRAFT · signature block)
   │
   ▼
A person: confirms the basis · clarifies with bidders · decides · signs   (gate)
```

All figures are calculated by Python. The model only reads the table and writes the recommendation, and every figure it quotes must point back to its source. The layout is decided by the template and the brand configuration, not by the model.

## Run

```bash
pip install -r requirements.txt          # PDF output also uses a local Chrome or Edge
# put the tender PDFs in input/tenders/
python tools/extract_tenders.py
python tools/compare_tenders.py
# (the agent writes outputs/tender_recommendation.md)
python tools/render_comparison_pdf.py
```

Open this folder with an agent (Codex / Claude Code). It reads `AGENTS.md`, which leads to `SKILL.md`. Then enter:

```
Follow SKILL.md: compare the tenders in input/tenders and produce the PDF comparison report. Do not name a winner.
```

## Input data

`input/` is never committed: tenders are project documents. The three fictional tenders used in the demonstration are provided separately (zip); put them in `input/tenders/`. They are written in Chinese, so the parsing patterns and benchmark keywords are Chinese, and text quoted from the tenders appears in the report as written.

## Requirements

Python 3.10+. To read PDFs, any one of PyMuPDF / pypdf / pdfminer.six / poppler `pdftotext` (the tool picks one). To produce the PDF, a local Chrome or Edge; otherwise reportlab (built-in CJK font). No API key, no network and no extra download are needed at run time.
