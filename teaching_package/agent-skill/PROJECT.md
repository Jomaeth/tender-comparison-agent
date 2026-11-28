# PROJECT.md — 工作背景 / Work context

## 目的 / Purpose

同一工程有多份標書時，在簽署前做同一基準比較。決策人：董事。
Before signing, put several tenders for one job on the same basis. Decision owner: a director.

## 資料夾 / Folder

| 路徑 | Control | 內容 |
|---|---|---|
| `SKILL.md` `AGENT.md` `PROJECT.md` | `[LLM]` / `[HUM]` | 程序、權限、背景 |
| `scripts/` | `[DET]` | 抽取、比較、摘要檢查、報告、一條指令管線 |
| `references/` | `[CFG]` | 品牌設定、設定檔範本、人手程序 |
| `brand_assets/` | — | 報告標誌 |

整個資料夾可複製使用。Copy the whole folder to use it.

## 輸入 / Inputs

- `<input>`：每名投標者一份有文字層的 PDF，檔名 `Tender_<代號>_<公司>.pdf`。
- 分項表：`項目 | 工程內容 | 單位 | 數量 | 單價 (HK$) | 金額 (HK$)`；總價行 `投標總價 <金額>`。
- 條款欄：`施工期`、`付款條款`、`保修期`、`標書有效期`；附註以 `1. ` 起編號。
- `<config>`：見 `references/config.example.json`。

版式不符者工具會停止而不是猜測。Layouts that do not fit are blocked, not guessed.

## 設定 / Configuration `[CFG]`

`scope_items[]`（範圍項目、基本單位、參考數量、基準價及高低值，可為 `null`）、`units`（換算系數）、`exclusion_keywords`、`risk_rules`（門檻、關鍵字、`instruction_keywords`）、`qty_tolerance_pct`（預設 2）。

## 環境 / Environment

Python 3.10 或以上；任何一個 PDF 文字讀取工具（PyMuPDF、pypdf、pdfminer.six、pdftotext）；PDF 用 Chrome 或 Edge，否則 reportlab。執行期間毋須網絡，不安裝任何東西。

## 資料保密 / Data

真實標書屬機密文件，未經公司批准不得放入公共 AI 工具或公開儲存庫。
