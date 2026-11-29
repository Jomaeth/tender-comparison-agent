# Tender comparison Agent Skill: teaching package

## Purpose

The skill puts several tenders on the same basis and flags problems. **It never picks a bidder. A director decides and signs.**

## Case material is distributed separately

**The case folders and instructor material are not in the GitHub repo.** They are shared separately through Drive.

| Path | Content | Source |
|---|---|---|
| `00_READ_ME.md` | This file | GitHub |
| `agent-skill/` | The skill folder; copy it as a whole | GitHub |
| `verify.py` | Re-runs the cases and compares with expected output | GitHub |
| `STUDENT_HANDOUT.md` | Student worksheet | Drive |
| `case1/`, `case2/`, `case3/` | Case notes, input files, expected output | Drive |
| `instructor/` | For the instructor only | Drive |

The three case themes:

1. `case1`: A basic comparison
2. `case2`: Putting tenders on the same basis
3. `case3`: Reading the terms closely

All case material is fictional and for teaching only. Benchmark prices are classroom assumptions, not market rates.

### If the case folders are missing

1. Ask your instructor for the case material on Drive.
2. Put `case1/`, `case2/`, `case3/` (and, for the instructor, `instructor/`) and the handout beside this file. Keep the structure and file names.
3. Until you have them, do not run the case commands, and **do not ask an agent to make up substitute tenders or answers**.
4. Students get the handout and case folders only, not `instructor/`. They open the expected output after reading the tenders themselves.

## Requirements

- Python 3.10 or later.
- One PDF text reader (PyMuPDF, pypdf, pdfminer.six or pdftotext).
- Chrome or Edge for PDF output, otherwise reportlab.
- No network and no model calls in the tools; do not install anything during class.

## How to run

With the case folders in place, run from this folder (replace `case1` with `case2` or `case3`):

```powershell
python agent-skill/scripts/run_pipeline.py --input case1/input --config case1/input/config.json --out my_output/case1
```

Exit code 0: a complete draft (findings are normal). Exit code 2: blocked; no comparison figures are produced.

To run it through an agent, type:

```text
Follow agent-skill/SKILL.md to compare the tenders in case1/input, using case1/input/config.json as the configuration, and write the output to my_output/case1.
Do not read instructor/ or any expected_output/. Compare and flag only; do not name or hint at a winning bidder. Stop at the human gate once the draft is complete.
```

Self-check (for the instructor):

```powershell
python verify.py
```

The self-check needs the case folders **and** `instructor/`. A student copy has no `instructor/`, so it reports MISSING (exit code 2). This is by design, not a fault.

## Verified and not verified

Verified on 2026-11-29, on a standalone copy of the package:

- The three case commands and `verify.py` passed (25 PASS, 0 FAIL). Re-run `verify.py` after any change to the tools.

Not verified:

- No live agent run, including the model-written recommendation.
- Not tried on another computer or on macOS.
- Not tested on real or scanned tenders; other layouts may be blocked.

Changed since that check: the tools' output was converted to English on 2026-11-30. Expected output generated before then no longer matches; regenerate it with `python verify.py --update` and have a person read it before distributing it.

## Limits

The automatic checks are an aid only. A person must still read the tenders and the draft recommendation.

## Data

Real tenders are confidential. Do not put them into public AI tools or public repositories without company approval.
