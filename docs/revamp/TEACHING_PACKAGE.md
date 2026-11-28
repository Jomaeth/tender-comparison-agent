# teaching_package/ 格式及分工約定

repo 屬公開：所有可提交檔案**不得**含真實公司名稱或貌似真實的地址、電話、電郵、個人姓名、密鑰、本機絕對路徑、示範資料或答案。

**提交規則**：只有 `agent-skill/`、`00_READ_ME.md`、`verify.py` 提交至 Git。`case*/`、`instructor/`、`STUDENT_HANDOUT.md`、任何標準答案另行分發。缺資料時 `verify.py` 須講明並以非零 exit code 結束。

| 路徑 | 撰寫者 | 提交 | 內容 |
|---|---|---|---|
| `00_READ_ME.md` | demo | 是 | 用途、執行方法、所需環境、已驗證／未驗證 |
| `agent-skill/` | builder | 是 | 可整個複製去教學：`SKILL.md`（frontmatter `name`／`description`）、`AGENT.md`、`PROJECT.md`、`scripts/`、`references/`；自給自足 |
| `verify.py` | builder | 是 | 重跑三個個案與 `expected_output/` 比對（忽略產生日期；PDF 比文字內容）；掃描絕對路徑；有標準答案時一併比對並註明「草稿答案」 |
| `STUDENT_HANDOUT.md` | demo | 否 | 學員講義，不透露埋藏問題 |
| `case1..3/CASE.md`、`input/` | demo | 否 | 情景、學員觀察要點、預期結果、判斷準則；虛構標書及設定 |
| `case1..3/expected_output/` | builder | 否 | **必須由工具實跑產生**，不得手寫 |
| `instructor/` | demo | 否 | 講者流程、答案、人手推算的草稿標準答案、標書原稿 |

三個個案依次涵蓋：正常可比標書；須由工具標出的資料問題；須停下交由董事處理的情況。詳情只載於不提交的檔案。
