# tender-comparison-agent

Agent skill：將同一項工程嘅多份標書（PDF）砌返同一比較基準、核對算術、標出風險條款，出一份 **OpenDeedigital 風格嘅 A4 PDF 比較報告**（連發現摘要同空白批准欄）。**Agent 只做比較同標記，從不揀中標者；價格決定由董事簽署。**

## Skill layers 技能層級 (EN / 繁中)

| Layer 層 | File 檔案 | English | 繁體中文 |
|---|---|---|---|
| 1 | [`PROJECT.md`](PROJECT.md) | Work context: purpose, files, data handling, environment, how to open in Codex. | 工作背景：目的、檔案、資料處理、環境、於 Codex 開啟的方法。 |
| 2 | [`AGENT.md`](AGENT.md) | Role, permissions, and how the model is constrained. | 角色、權限，以及模型如何受到約束。 |
| 3 | [`SKILL.md`](SKILL.md) | Ordered procedure; every step tagged `[DET]` deterministic Python, `[LLM]` bounded LLM, `[HUM]` human gate, `[CFG]` configuration. | 有序程序；每步標示 `[DET]` 確定性 Python、`[LLM]` 受限 LLM、`[HUM]` 人手關卡、`[CFG]` 設定。 |

**Data policy 資料政策：** this repository holds instructions, tools and configuration only. Demonstration tender PDFs and generated reports stay on the presenter's machine (`input/` and `outputs/` are git-ignored).
本 repo 僅存放指令、工具及設定；示範標書 PDF 及所生成報告只存放於講者本機（`input/` 與 `outputs/` 已被 git 排除）。

## Structure

```
tender-comparison-agent/
├── PROJECT.md / AGENT.md / SKILL.md   [md]      三層：背景 · 權限 · 程序（每步標 DET / LLM / HUM / CFG）
├── AGENTS.md                          [md]      Codex / agent 入口
├── workflows/tender_comparison.md     [md]      人做法 SOP —— skill 跟呢份寫
├── tools/                             [python]
│   ├── extract_tenders.py                       1 EXTRACT（讀唔穩就停，exit 2）
│   ├── compare_tenders.py                       2 COMPARE（單位 · 數量 · 算術 · 補回 · 風險）
│   ├── check_recommendation.py                  3 檢查模型寫嘅摘要 + 後備草稿
│   ├── render_comparison_pdf.py                 4 RENDER → PDF
│   ├── run_pipeline.py                          一條指令跑晒
│   └── check.py                                 逐階段 PASS / FAIL
├── tests/                             [python]  unittest（合成文字，唔使 PDF）
├── config/                            [config]  範圍項目 · 基準價 · 風險規則 · 品牌
├── teaching_package/                            agent-skill/（可複製）+ verify.py；案例資料唔入 Git
├── input/tenders/                     [input]   標書 PDF —— 唔會 commit
└── outputs/                           [output]  唯一寫入位置；最終係 .pdf
```

## Run

唔使安裝任何嘢；用機上已有嘅套件。

```powershell
python tools/run_pipeline.py --input input/tenders --config config/scope_benchmarks.json --out outputs
```

教學套件（見 `teaching_package/00_READ_ME.md`）。**案例資料同答案唔喺 Git，要另外攞返放入 `teaching_package/`**：

```powershell
python tools/run_pipeline.py --input teaching_package/case2/input --config teaching_package/case2/input/config.json --out outputs/case2
```

```powershell
python teaching_package/verify.py
```

exit code 0 = 完整草稿（有發現屬正常）；2 = 受阻（抽取不可靠），唔會出任何比較數字。

用 agent（Codex / Claude Code）開呢個 folder，佢會讀 `AGENTS.md → SKILL.md`：

```
跟住 SKILL.md 做：比較 input/tenders 入面嘅標書，出 PDF 比較報告。只做比較同標記，唔好揀中標者。
```

## Output 點樣產生

```
<標書>/*.pdf
   │  extract_tenders.py                    python · 嚴格語法；讀唔穩就停
   ▼
tenders_extracted.json
   │  compare_tenders.py + 設定檔           python · 單位／數量／算術／補回／風險
   ▼
tender_comparison.md + comparison.json
   │  agent 讀表，跟 SKILL.md 第 3 步       model · 只比較及標示
   ▼
tender_recommendation.md ── check_recommendation.py（唔合格就唔印）
   │  render_comparison_pdf.py              python · 模板 → Chrome（後備 reportlab）
   ▼
tender_comparison_report.pdf               DRAFT · 核對清單 · 空白批准欄
   ▼
董事：核對 · 由人向投標者澄清 · 決定 · 簽名        (gate)
```

數字全部由 python 計；model 只讀表同寫摘要；版面由模板同品牌 config 決定。

## Checks

```powershell
python -m unittest discover -s tests
```

```powershell
python tools/check.py
```

標書資料同標準答案唔喺 Git；缺少時 `check.py` 同 `verify.py` 會列明缺乜並以 exit code 2 停止，唔會報 PASS。答案係草稿（未經 repo 負責人批核時畫面會註明）。只有 repo 負責人可以批核鎖定；agent 唔可以執行。

## Reader 同限制

工具會試晒機上嘅 PyMuPDF / pypdf / pdfminer.six / `pdftotext`。**唔係每個 reader 都讀到每種版式**（讀唔到可靠結果就阻截）；兩個讀到但數字唔同亦會停。掃描檔（冇文字層）唔支援。風險標記係關鍵字規則，可能漏標，決定人仍然要睇原文。

## Input data

`input/` 唔會 commit —— 標書係項目文件。

## Requirements

Python 3.10+。出 PDF：本機 Chrome / Edge，冇就 reportlab。冇 API key、冇網絡需求。
