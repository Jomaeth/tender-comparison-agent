# 標書比較 Agent Skill：教學套件
# Tender comparison Agent Skill: teaching package

## 用途 / Purpose

示範一個 Agent Skill 如何把多份標書放在同一基準上比較及標示問題。**Agent 只做比較和標記，不揀中標者；價格決定由董事簽署。**

The skill puts several tenders on the same basis and flags problems. **It never picks a bidder. A director decides and signs.**

## 案例資料另行派發 / Case material is distributed separately

**GitHub repo 不包含案例資料夾及講者資料。** 它們經 Drive 另行派發。

**The case folders and instructor material are not in the GitHub repo.** They are shared separately through Drive.

| 路徑 / Path | 內容 / Content | 來源 / Source |
|---|---|---|
| `00_READ_ME.md` | 本說明 / This file | GitHub |
| `agent-skill/` | 可整個複製使用的技能資料夾 / The skill folder; copy it as a whole | GitHub |
| `verify.py` | 重跑案例並與預期輸出比對 / Re-runs the cases and compares with expected output | GitHub |
| `STUDENT_HANDOUT.md` | 學員講義 / Student worksheet | Drive |
| `case1/`、`case2/`、`case3/` | 案例說明、輸入檔及預期輸出 / Case notes, input files, expected output | Drive |
| `instructor/` | 講者資料，只供講者 / For the instructor only | Drive |

三個案例主題 / The three case themes:

1. `case1`：基本比較 / A basic comparison
2. `case2`：同一比較基準 / Putting tenders on the same basis
3. `case3`：細讀條款 / Reading the terms closely

案例資料全屬虛構，只供教學；當中的基準價是課堂假設，並非市價。
All case material is fictional and for teaching only. Benchmark prices are classroom assumptions, not market rates.

### 如找不到案例資料夾 / If the case folders are missing

1. 向講者索取 Drive 上的案例資料。
   Ask your instructor for the case material on Drive.
2. 把 `case1/`、`case2/`、`case3/`（講者另加 `instructor/`）及講義放入本資料夾，即與本檔案並列，保留原有結構及檔名。
   Put the folders and the handout beside this file. Keep the structure and file names.
3. 未取得資料前，不要執行下列案例指令，亦**不要叫 Agent 自行製作標書或答案代替**。
   Until you have them, do not run the case commands, and **do not ask an agent to make up substitute tenders or answers**.
4. 學員只應收到講義及案例資料夾；`instructor/` 不派給學員，預期輸出待人手閱讀後才打開。
   Students get the handout and case folders only, not `instructor/`. They open the expected output after reading the tenders themselves.

## 所需環境 / Requirements

- Python 3.10 或以上 / Python 3.10 or later.
- 任何一個 PDF 文字讀取工具（PyMuPDF、pypdf、pdfminer.six 或 pdftotext）/ One PDF text reader.
- PDF 輸出使用本機 Chrome 或 Edge，否則使用 reportlab / Chrome or Edge for PDF output, otherwise reportlab.
- 毋須網絡；工具不調用模型；不要為課堂臨時安裝套件 / No network, no model calls in the tools; do not install anything during class.

## 執行方法 / How to run

先放好案例資料，然後在本資料夾內執行（`case1` 可換成 `case2`、`case3`）：
With the case folders in place, run from this folder (replace `case1` with `case2` or `case3`):

```powershell
python agent-skill/scripts/run_pipeline.py --input case1/input --config case1/input/config.json --out my_output/case1
```

exit code 0 代表完整草稿（有發現屬正常）；2 代表受阻，不產出比較數字。
Exit code 0: a complete draft (findings are normal). Exit code 2: blocked; no comparison figures are produced.

交由 Agent 執行時輸入 / To run it through an agent, type:

```text
請按 agent-skill/SKILL.md 比較 case1/input 內的標書，設定檔用 case1/input/config.json，輸出寫入 my_output/case1。
不要閱讀 instructor/ 及任何 expected_output/。只作比較及標記，不得指定或暗示中標者。完成草稿後停在人手關卡。
```

自行檢查（供講者使用）/ Self-check (for the instructor):

```powershell
python verify.py
```

自行檢查需要案例資料夾**及** `instructor/`。學員的副本沒有 `instructor/`，因此會顯示 MISSING（exit code 2），屬刻意設計，並非故障。
The self-check needs the case folders **and** `instructor/`. A student copy has no `instructor/`, so it reports MISSING (exit code 2). This is by design, not a fault.

## 已驗證／未驗證 / Verified and not verified

已驗證（2026-11-29，在套件的獨立副本內）/ Verified on 2026-11-29, on a standalone copy of the package:

- 三個案例的執行指令及 `verify.py` 均通過（25 PASS，0 FAIL）。工具其後如有修改，請重跑 `verify.py`。
  The three case commands and `verify.py` passed (25 PASS, 0 FAIL). Re-run `verify.py` after any change to the tools.

未驗證 / Not verified:

- 未曾以 Agent 實機完整執行（包括由模型撰寫建議）。
  No live agent run, including the model-written recommendation.
- 未在其他電腦或 macOS 試跑。
  Not tried on another computer or on macOS.
- 沒有以真實標書或掃描件測試；版式不同可能令工具受阻。
  Not tested on real or scanned tenders; other layouts may be blocked.

## 工具的限制 / Limits

自動檢查只是輔助，不能代替人閱讀標書原文及建議草稿。
The automatic checks are an aid only. A person must still read the tenders and the draft recommendation.

## 資料提示 / Data

真實標書屬機密資料。未經公司批准，不得放入公共 AI 工具或公開儲存庫。
Real tenders are confidential. Do not put them into public AI tools or public repositories without company approval.
