# teaching_package/ format and division of work

The repo is public: no committable file may **contain** real company names or realistic-looking addresses, telephone numbers, email addresses, personal names, keys, absolute local paths, demonstration data or answers.

**Commit rule**: only `agent-skill/`, `00_READ_ME.md` and `verify.py` are committed to Git. `case*/`, `instructor/`, `STUDENT_HANDOUT.md` and any golden answers are distributed separately. When the data is missing, `verify.py` must say so and end with a non-zero exit code.

| Path | Author | Committed | Content |
|---|---|---|---|
| `00_READ_ME.md` | demo | Yes | Purpose, how to run, requirements, verified / not verified |
| `agent-skill/` | builder | Yes | Can be copied whole for teaching: `SKILL.md` (frontmatter `name` / `description`), `AGENT.md`, `PROJECT.md`, `scripts/`, `references/`; self-contained |
| `verify.py` | builder | Yes | Re-runs the three cases and compares with `expected_output/` (generation date ignored; PDFs compared by text); scans for absolute paths; also compares golden answers when present and labels them "DRAFT answers" |
| `STUDENT_HANDOUT.md` | demo | No | Student worksheet; does not reveal the planted problems |
| `case1..3/CASE.md`, `input/` | demo | No | Scenario, points for students to observe, expected result, judging criteria; fictional tenders and configuration |
| `case1..3/expected_output/` | builder | No | **Must be produced by actually running the tools**; never written by hand |
| `instructor/` | demo | No | Instructor run sheet, answers, hand-worked draft golden answers, tender source text |

The three cases cover, in order: normal comparable tenders; data problems the tools must flag; a situation that must stop and go to the director. Details are recorded only in files that are not committed.
