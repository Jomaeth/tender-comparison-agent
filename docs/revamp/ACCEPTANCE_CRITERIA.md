# 合格準則（每項只判 通過／不通過）

版本 v1 · 2026-11-29 · 由 Coordinator 擬定，repo 負責人可修改。
每個小流程（S1–S7）最多 3 輪「QA → 修正」；仍不通過或需要拍板，交 repo 負責人。

## 0. 通用

| ID | 準則 |
|---|---|
| G1 | 不安裝、不下載任何套件；工具不連網、不調用模型。 |
| G2 | 工具不寫入 `input/`；輸出只寫往指定輸出資料夾。 |
| G3 | `SKILL.md` 現有三條指令（extract → compare → render）仍可照舊執行。 |
| G4 | 原有示範標書（課堂投影片所引用）的結果與草稿標準答案一致（答案不載於本文件）。 |
| G5 | 相同輸入執行兩次，數字結果完全相同。 |

## S1 抽取

| ID | 準則 |
|---|---|
| E1 | 兩套資料的所有分項（編號、內容、金額；如有則包括單位、數量、單價）與標準答案一致。 |
| E2 | 表面總價、工期、訂金、保修、有效期與標準答案一致；付款條款完整、沒有截斷或混入其他欄位。 |
| E3 | 每個已安裝的 PDF reader：結果與標準答案一致，或以非零 exit code 停止。**不得靜默給出不同結果。** |
| E4 | 無文字層、抽不到總價或分項：exit code 2，說明原因，不產出含數字的比較。 |
| E5 | 每項抽取資料可追溯：標書代號＋項目／附註／條款名稱。 |

## S2 統一比較基準

| ID | 準則 |
|---|---|
| B1 | 單位換算正確（換算系數放設定檔），換算後單價與標準答案相差 ≤0.5%。 |
| B2 | 缺項而有基準價：補回，同一句內註明「估算」及基準出處。 |
| B3 | 缺項而沒有基準價：**不得當作 0**；該標書的可比較總成本標為「不完整」，不參與「最低」比較。 |
| B4 | 報價數量與招標參考數量不同：標記；不得靜默改價。 |
| B5 | 兩份可比較總成本的差距不大於估算幅度（高低值）時，報告寫明「不能據此分高低」。 |
| B6 | 未能對應的計價分項或未知單位：列出，不得丟棄。 |

## S3 風險條款標記

| ID | 準則 |
|---|---|
| R1 | 標準答案中的風險條款全部找到。 |
| R2 | 沒有多報；否定句（例如「毋須訂金」「不設物價調整」）不得標記。 |
| R3 | 每個標記附標書代號、附註編號或條款名稱，以及原文摘錄。 |
| R4 | 門檻及關鍵字來自設定檔。 |

## S4 算術核對

| ID | 準則 |
|---|---|
| A1 | 數量×單價 ≠ 金額：標記，列出兩個數字。 |
| A2 | 分項合計 ≠ 投標總價：標記，列出兩個數字。 |
| A3 | 沒有錯誤的標書不得有算術標記。 |
| A4 | 不得靜默更正：報告同時顯示「投標書所列」及「重算」；更正與否由人決定。 |
| A5 | 檢查程式以獨立方法重算，與報告一致。 |

## S5 建議草稿

| ID | 準則 |
|---|---|
| D1 | `tools/check_recommendation.py`：超過 150 字（每個中文字或英文詞作 1 字，數字不計）或非 `- ` 項目符號 → 不通過。 |
| D2 | 含指定中標、推薦、委聘、授標、「最佳／最抵／首選」一類字句 → 不通過。 |
| D3 | 草稿中的金額、百分比、月數、天數必須出現在比較結果內。 |
| D4 | 引用標書代號；列出 2–3 項須澄清事項。 |
| D5 | 不通過的草稿不得印入 PDF（改印原因）。 |
| D6 | 備有由程式生成、可通過 D1–D4 的後備草稿（現場模型失靈時用，並標明「程式生成」）。 |

## S6 批准欄

| ID | 準則 |
|---|---|
| H1 | 列明決定人為董事，並有空白欄：採用供應商、核准金額（HK$）、簽名、日期。 |
| H2 | 工具永不填寫上述欄位；任何投標者不得以底色或「最佳」類標籤突出。 |
| H3 | 簽署前核對清單：算術差異、估算補回、風險條款、不完整項目。 |

## S7 PDF

| ID | 準則 |
|---|---|
| P1 | Chrome 與 reportlab 兩條路徑均產出 PDF。 |
| P2 | A4；首頁有 DRAFT 標記。 |
| P3 | 兩條路徑的 PDF 文字層均包含：每份標書名稱及總價、全部風險標記、算術發現、批准欄。 |
| P4 | 目視檢查（QA 把頁面轉成圖片）：沒有裁切、重疊、亂碼。 |

## 介面約定（builder 與示範資料共同遵守）

**一條指令**
`python tools/run_pipeline.py --input <標書資料夾> --config <設定.json> --out <輸出資料夾> [--recommendation <md>]`
exit 0 = 完整草稿（有發現亦屬正常）；exit 2 = 受阻（抽取不可靠），不產出比較數字。

**檢查指令**
`python tools/check.py [--stage S1..S7]` 逐項印 PASS／FAIL；任何 FAIL 即非零 exit。
標準答案：`checks-draft/golden_<set>.json`。**只有人（repo 負責人）可批核**（`python tools/check.py approve --by <姓名>` 搬入 `checks-locked/`）；任何 agent 不得執行 approve。使用草稿答案時須在畫面註明。

**資料集**
- `legacy`：`input/tenders/`＋`config/scope_benchmarks.json`
- 教學個案：`teaching_package/case1..3/input/`（另行分發，不提交至 Git；見 `TEACHING_PACKAGE.md`）

**`comparison.json`（輸出資料夾內；標準答案只比對自己列出的欄位）**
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
`recomputed_total_hkd` = 各分項（有數量及單價者以數量×單價，四捨五入至元）之和。
`like_for_like_hkd` = `stated_total_hkd` + `fill_hkd`（以投標書所列總價為基礎；重算差額另列，由人決定）。

**設定檔**（向後兼容現有格式）
`scope_items[]` 可加：`unit`（基本單位）、`reference_qty`、`benchmark_low_hkd`、`benchmark_high_hkd`；`benchmark_hkd` 可為 `null`（無基準）。
頂層 `units`：`{"平方米": {"base": "平方米", "factor": 1}, "平方呎": {"base": "平方米", "factor": 0.092903}, "米": {"base": "米", "factor": 1}, "呎": {"base": "米", "factor": 0.3048}, "項": {"base": "項", "factor": 1}}`

**示範標書版式**
- 檔名 `Tender_<代號>_<虛構公司>.pdf`；首行為公司名稱。
- 分項表欄位次序：`項目 | 工程內容 | 單位 | 數量 | 單價 (HK$) | 金額 (HK$)`；整筆項目單位寫「項」、數量 1。數量可有千分位或兩位小數。
- 總價行：`投標總價 1,234,000`。
- 條款表標籤沿用：`施工期`、`付款條款`、`保修期`、`標書有效期`。
- 附註以 `1. ` 起編號。
- 供應商、地址、聯絡資料必須一望而知為虛構（例如「示例供應商甲有限公司」；不放電話、電郵、真實街道）。
