# Workflow — Tender Comparison 標書比較（白話 SOP）

> 呢份係「一個識睇標書嘅人」平時點做嘅步驟，寫俾 AI agent 跟。唔係 code。
> The practitioner writes this. The agent follows it. The tools do the arithmetic.

## 觸發 Trigger
收到同一份工程 / 同一項採購的兩份或以上報價 / 標書，需要喺簽署前做同一基準比較。

## 輸入 Inputs
- 每份標書 PDF（放喺一個 folder）
- 一份範圍基準表（例如 `config/scope_benchmarks.json`）：必要項目、基本單位、招標參考數量、參考價同高低值、換算系數、風險門檻

## 步驟 Steps

1. **逐份讀，包括附註細字。** 每份抽：公司、總價、分項（單位、數量、單價、金額）、工期、付款、訂金、保修、有效期、所有「不包括 / 另行報價 / 實報實銷 / 暫定數」。讀唔清就停，唔好估。
   → 工具：`extract_tenders.py`
2. **核對算術。** 數量 × 單價是否等於金額；分項相加是否等於投標總價。只列出兩個數字，唔好自己改。
3. **砌返同一比較基準。** 換算單位；數量同招標參考唔同就標出。缺項有基準價就補返並寫明「估算 · 基準出處」；冇基準價就標「不完整」，唔好當 0。差距唔大過估算幅度，寫明「不能據此分高低」。
4. **標出風險條款。** 高訂金、短保修、短有效期、物價調整、暫定數、有條件工期 —— 逐項引附註或條款。留意否定句（「不設物價調整」唔係風險）。
   → 步驟 2–4 工具：`compare_tenders.py`
5. **寫一段唔多於 150 字嘅發現摘要。** 有咩唔同、有咩風險、決定前要澄清嘅兩三點。**唔好寫邊份好啲、邊份抵啲、應該用邊個。**
   → Agent 寫；`check_recommendation.py` 檢查
6. **停。** 交俾董事。唔會自動聯絡任何投標者。

## 人手把關 Human gate
- 董事（及覆核人員）核對清單：算術差異、估算補回、風險條款、不完整項目、數量差異
- 有需要就向投標者發澄清（人發，唔係 agent 發）
- 採用供應商、核准金額、簽名、日期：董事親自填

## 輸出 Outputs
`tenders_extracted.json` · `tender_comparison.md` · `comparison.json` · `tender_recommendation.md` · `tender_comparison_report.pdf`（全部 DRAFT，寫喺 `outputs/`）

## 常見錯誤 Common mistakes this SOP prevents
- 見到「最平」就簽 —— 補返唔包嘅嘢之後可能分唔到高低
- 缺項當 0
- 單位唔同就直接比單價
- 冇覆核乘數同合計
- 冇睇附註嘅物價調整條款
- 用 AI「估」市價 —— 只准用列明來源嘅基準價
