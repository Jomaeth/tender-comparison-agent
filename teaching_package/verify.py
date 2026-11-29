#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""VERIFY the teaching package. Self-contained: uses agent-skill/scripts only.

    python verify.py                 (from this folder)
    python verify.py --update        regenerate case*/expected_output by running the tools

1. re-runs each case and compares with case*/expected_output (the generation
   date is ignored; PDFs are compared by their text);
2. scans the package for absolute local paths;
3. compares with instructor/golden (hand-worked DRAFT answers);
4. inside the repository, checks agent-skill/ is identical to tools/.
The case data and answers are not kept in Git. If any are missing, nothing is
run, nothing is reported as passing, and the exit code is 2.
Exit 0 = nothing FAILed · 1 = a check FAILed · 2 = data or answers missing.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
SCRIPTS = HERE / "agent-skill" / "scripts"
sys.path.insert(0, str(SCRIPTS))
from golden import comparability_mismatch, differences, squash  # noqa: E402

CASES = ("case1", "case2", "case3")
OUTPUT_FILES = ("tenders_extracted.json", "comparison.json", "tender_comparison.md", "recommendation_fallback.md",
                "tender_comparison_report.html", "tender_comparison_report.pdf")
MACHINE_KEYS = {"pdf_reader", "readers_agreed", "source_folder", "text_lines"}  # depend on the installed PDF reader
# a drive letter or a user's home folder; the standard program folders the renderer looks in are allowed
ABSOLUTE = re.compile(r"(?<![A-Za-z])[A-Za-z]:(?:\\{1,2}|/(?!/))(?!Program Files|Windows)[^\s\"'<>|]+|/Users/[^\s\"'/]+/|/home/[^\s\"'/]+/|file:/{3}")
RESULTS: list[str] = []


def report(name: str, ok, detail: str = "") -> None:
    state = "SKIP" if ok is None else "PASS" if ok else "FAIL"
    RESULTS.append(state)
    print(f"{state}  {name}" + (f"  — {detail}" if detail and state != "PASS" else ""))


def strip_machine(node):
    if isinstance(node, dict):
        return {k: strip_machine(v) for k, v in node.items() if k not in MACHINE_KEYS}
    if isinstance(node, list):
        return [strip_machine(v) for v in node]
    return node


def undated(text: str) -> str:
    # the report date line, in English ("Generated") or in older Chinese output (產生日期)
    return re.sub(r"(產生日期|Generated)\s*\d{4}-\d{2}-\d{2}", r"\1", unicodedata.normalize("NFKC", text))


def pdf_text(path: Path):
    """(text, writer family, metadata string) or None when no reader is installed."""
    try:
        import fitz
        with fitz.open(path) as doc:
            meta = " ".join(str(v) for v in (doc.metadata or {}).values() if v)
            text = "".join(p.get_text() for p in doc)
    except ImportError:
        try:
            from pypdf import PdfReader
        except ImportError:
            return None
        r = PdfReader(str(path))
        meta = " ".join(str(v) for v in (r.metadata or {}).values())
        text = "".join(p.extract_text() or "" for p in r.pages)
    family = "reportlab" if "reportlab" in meta.lower() else "chrome"
    return text, family, meta


def missing_material(update: bool) -> list[str]:
    out = []
    for case in CASES:
        if not list((HERE / case / "input").glob("*.pdf")):
            out.append(f"missing tender PDFs: {case}/input/")
        if not (HERE / case / "input" / "config.json").is_file():
            out.append(f"missing config: {case}/input/config.json")
        if not update and not all((HERE / case / "expected_output" / n).is_file() for n in OUTPUT_FILES):
            out.append(f"missing expected output: {case}/expected_output/")
        if not (HERE / "instructor" / "golden" / f"golden_{case}.json").is_file():
            out.append(f"missing golden answers: instructor/golden/golden_{case}.json")
    return out


def run_case(case: str, out: Path) -> int:
    """Run the skill's one-command pipeline from the package folder, as the class does."""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
    env.pop("TENDER_PDF_BACKEND", None)
    cmd = [sys.executable, str(SCRIPTS / "run_pipeline.py"), "--input", f"{case}/input",
           "--config", f"{case}/input/config.json", "--out", str(out)]
    p = subprocess.run(cmd, cwd=HERE, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    if p.returncode:
        print((p.stdout + p.stderr)[-800:])
    return p.returncode


def compare_outputs(case: str, new: Path, expected: Path) -> None:
    missing = [n for n in OUTPUT_FILES if not (expected / n).is_file()]
    if missing:
        report(f"{case}: expected_output complete", False, "missing " + ", ".join(missing))
        return
    for name in OUTPUT_FILES:
        a, b = new / name, expected / name
        label = f"{case}: {name}"
        if name.endswith(".json"):
            same = strip_machine(json.loads(a.read_text(encoding="utf-8"))) == strip_machine(json.loads(b.read_text(encoding="utf-8")))
            report(label, same, "figures or text differ")
        elif name.endswith(".pdf"):
            x, y = pdf_text(a), pdf_text(b)
            if x is None or y is None:
                report(label, None, "no PDF reader installed")
            elif x[1] != y[1]:
                comp = json.loads((new / "comparison.json").read_text(encoding="utf-8"))
                need = [r["label"] for r in comp["tenders"]] + [f"{r['stated_total_hkd']:,}" for r in comp["tenders"]]
                lost = [n for n in need if squash(n) not in squash(x[0])]
                report(label + f" (different writers: {x[1]} / {y[1]}; names and totals only)", not lost, str(lost))
            else:
                report(label + " (text)", squash(undated(x[0])) == squash(undated(y[0])), "PDF text differs")
        else:
            report(label, undated(a.read_text(encoding="utf-8")) == undated(b.read_text(encoding="utf-8")), "content differs")


def scan_paths() -> None:
    found, unread = [], []
    for p in sorted(HERE.rglob("*")):
        if not p.is_file() or "__pycache__" in p.parts or "my_output" in p.parts:
            continue
        where = p.relative_to(HERE).as_posix()
        if p.suffix.lower() == ".pdf":
            got = pdf_text(p)
            if got is None:
                unread.append(where)
                continue
            content = got[0] + " " + got[2]
        elif p.suffix.lower() in (".png", ".jpg"):
            continue
        else:
            content = p.read_text(encoding="utf-8", errors="replace")
        hit = ABSOLUTE.search(content)
        if hit:
            found.append(f"{where}: {hit.group(0)[:60]}")
    report("no absolute local paths anywhere in the package", not found, "; ".join(found[:5]))
    if unread:
        report("PDF path scan", None, "no PDF reader installed")


def compare_golden(case: str, comp: dict) -> None:
    path = HERE / "instructor" / "golden" / f"golden_{case}.json"
    golden = json.loads(path.read_text(encoding="utf-8"))
    got = {r["id"]: r for r in comp["tenders"]}
    problems = [] if sorted(got) == sorted(t["id"] for t in golden["tenders"]) else ["tender ids differ"]
    for want in golden["tenders"]:
        if want["id"] in got:
            problems += [f"{want['id']} {d}" for d in differences(want, got[want["id"]])[1]]
    pair = comparability_mismatch(golden, comp)
    if pair:
        problems.append("comparability " + pair)
    draft = "(DRAFT answers)" if "DRAFT" in golden.get("_status", "") else ""
    report(f"{case}: matches golden answers {draft}", not problems, " | ".join(problems[:4]))


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--update", action="store_true", help="regenerate expected_output by running the tools")
    a = ap.parse_args()

    missing = missing_material(a.update)
    if missing:
        print("MISSING  data or answers missing — nothing was verified:")
        for line in missing:
            print("  - " + line)
        print("These files are not in Git; obtain them separately. NOT A PASS.")
        return 2
    tmp = Path(tempfile.mkdtemp(prefix="tca-verify-"))
    try:
        for case in CASES:
            expected = HERE / case / "expected_output"
            if a.update:
                code = run_case(case, Path(case) / "expected_output")
                report(f"{case}: expected_output generated by a real run", code == 0, f"exit {code}")
            out = tmp / case
            code = run_case(case, out)
            report(f"{case}: pipeline exit 0", code == 0, f"exit {code}")
            if code:
                continue
            compare_outputs(case, out, expected)
            compare_golden(case, json.loads((out / "comparison.json").read_text(encoding="utf-8")))
        scan_paths()
        repo_sync = HERE.parent / "tools" / "sync_skill.py"
        if repo_sync.is_file():
            p = subprocess.run([sys.executable, str(repo_sync), "--check"], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
            report("agent-skill/ identical to the repository tools/", p.returncode == 0, p.stdout.strip())
        else:
            print("NOTE  not inside the repository: tools/ comparison not applicable")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"\nTOTAL  {RESULTS.count('PASS')} PASS · {RESULTS.count('FAIL')} FAIL · {RESULTS.count('SKIP')} SKIP")
    return 1 if "FAIL" in RESULTS else 0


if __name__ == "__main__":
    sys.exit(main())
