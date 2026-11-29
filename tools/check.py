#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""CHECK — run every stage against the golden answers and print PASS / FAIL.

    python tools/check.py                  all stages, every data set present
    python tools/check.py --stage S4       one stage
    python tools/check.py --set legacy     only the named data set (repeatable)

Data sets: legacy and teaching_package case1..case3. Tender data and golden
answers are not kept in Git. If any are missing, nothing is checked, nothing is
reported as passing, and the exit code is 2.
    python tools/check.py approve --by <name>
                                           a PERSON locks the draft answers into
                                           checks-locked/. Agents must not run this.

Exit 0 = nothing FAILed · 1 = a check FAILed · 2 = data or answers missing. SKIP means a check could not run here.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import math
import os
import re
import shutil
import sys
import tempfile
import unicodedata
from datetime import datetime
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import check_recommendation as cr  # noqa: E402
import compare_tenders as ct  # noqa: E402
import extract_tenders as ex  # noqa: E402
import render_comparison_pdf as rp  # noqa: E402
import run_pipeline  # noqa: E402
import sync_skill  # noqa: E402
from golden import comparability_mismatch, differences, squash  # noqa: E402

CASES = ("case1", "case2", "case3")
# name -> (tender folder, config, draft golden answers)
SETS = {"legacy": ("input/tenders", "config/scope_benchmarks.json", "checks-draft/golden_legacy.json"),
        **{c: (f"teaching_package/{c}/input", f"teaching_package/{c}/input/config.json",
               f"teaching_package/instructor/golden/golden_{c}.json") for c in CASES}}
STAGES = ("S1", "S2", "S3", "S4", "S5", "S6", "S7")
RESULTS: list[tuple[str, str]] = []


def report(stage: str, data_set: str, name: str, ok, detail: str = "") -> None:
    state = "SKIP" if ok is None else "PASS" if ok else "FAIL"
    RESULTS.append((state, stage))
    tail = f"  — {detail}" if detail and state != "PASS" else ""
    print(f"{state}  {stage} [{data_set}] {name}{tail}")


def golden_for(data_set: str):
    locked = ROOT / "checks-locked" / f"golden_{data_set}.json"
    draft = ROOT / SETS[data_set][2]
    if locked.is_file():
        return json.loads(locked.read_text(encoding="utf-8"))
    if draft.is_file():
        print(f"NOTE  [{data_set}] using draft golden answers (not approved by the repo owner): {SETS[data_set][2]}")
        return json.loads(draft.read_text(encoding="utf-8"))
    return None


def missing_material(names) -> list[str]:
    out = []
    for name in names:
        folder, config, golden = SETS[name]
        if not list((ROOT / folder).glob("*.pdf")):
            out.append(f"[{name}] missing tender PDFs: {folder}/")
        if not (ROOT / config).is_file():
            out.append(f"[{name}] missing config: {config}")
        if not (ROOT / golden).is_file() and not (ROOT / "checks-locked" / f"golden_{name}.json").is_file():
            out.append(f"[{name}] missing golden answers: {golden}")
    return out


def golden_fields(stage, data_set, golden, comp, fields):
    actual = {r["id"]: r for r in comp["tenders"]}
    ids_ok = sorted(actual) == sorted(t["id"] for t in golden["tenders"])
    report(stage, data_set, "tender ids match the golden answers", ids_ok, f"actual {sorted(actual)}")
    for want in golden["tenders"]:
        got = actual.get(want["id"])
        if got is None:
            continue
        listed, bad = differences(want, got, fields)
        if listed:
            report(stage, data_set, f"{want['id']}: {', '.join(listed)}", not bad, " | ".join(bad))


def folder_hash(folder: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(folder.rglob("*")):
        if p.is_file():
            h.update(p.name.encode("utf-8") + p.read_bytes())
    return h.hexdigest()


def pdf_pages(path: Path):
    """[(text, width, height)] per page."""
    try:
        import fitz
        with fitz.open(path) as doc:
            return [(p.get_text(), p.rect.width, p.rect.height) for p in doc]
    except ImportError:
        from pypdf import PdfReader
        return [(p.extract_text() or "", float(p.mediabox.width), float(p.mediabox.height)) for p in PdfReader(str(path)).pages]


class Run:
    def __init__(self, data_set: str, tmp: Path):
        self.name = data_set
        self.folder, self.config = (ROOT / p for p in SETS[data_set][:2])
        self.tmp = tmp / data_set
        self.tmp.mkdir(parents=True)
        self.before = folder_hash(self.folder)
        self.cfg = json.loads(self.config.read_text(encoding="utf-8"))
        self.brand = json.loads((ROOT / "config" / "brand.json").read_text(encoding="utf-8"))
        self.data = ex.extract_folder(self.folder)
        self.comp = ct.build_comparison(self.data, self.cfg) if self.data["status"] == "ok" else None
        self.golden = golden_for(data_set)


def text_key(t: dict) -> str:
    return squash(json.dumps([t["payment_terms"], t["line_items"], t["notes"]], ensure_ascii=False))


def stage_S1(run: Run) -> None:
    n = run.name
    golden_fields("S1", n, run.golden, run.comp,
                  ("stated_total_hkd", "line_count", "duration_weeks", "deposit_pct", "warranty_months", "validity_days",
                   "line_items", "payment_terms"))
    base = {t["id"]: t for t in run.data["tenders"]}
    previous = os.environ.get("TENDER_PDF_BACKEND")
    try:
        for backend in ex.available_backends():
            os.environ["TENDER_PDF_BACKEND"] = backend
            data = ex.extract_folder(run.folder)
            if data["status"] != "ok":
                report("S1", n, f"reader {backend}: stops instead of guessing (blocked)", True)
                continue
            diff = [t["id"] for t in data["tenders"]
                    if ex.signature(t) != ex.signature(base[t["id"]]) or text_key(t) != text_key(base[t["id"]])]
            report("S1", n, f"reader {backend}: same result as the accepted one", not diff, f"differs for {diff}")
    finally:
        if previous is None:
            os.environ.pop("TENDER_PDF_BACKEND", None)
        else:
            os.environ["TENDER_PDF_BACKEND"] = previous
    try:
        from reportlab.pdfgen import canvas
        blank = run.tmp / "no_text"
        blank.mkdir()
        c = canvas.Canvas(str(blank / "Tender_Z_blank.pdf"))
        c.rect(50, 50, 200, 200, fill=1)
        c.save()
        out = run.tmp / "blocked"
        out.mkdir()
        (out / "comparison.json").write_text("stale", encoding="utf-8")
        with contextlib.redirect_stderr(io.StringIO()):
            code = run_pipeline.run(blank, run.config, out)
        report("S1", n, "PDF without a text layer: exit 2 and no figures",
               code == 2 and not (out / "comparison.json").exists() and not (out / "tender_comparison.md").exists(), f"exit {code}")
    except ImportError:
        report("S1", n, "PDF without a text layer", None, "reportlab not installed")
    untraced = [r["id"] for r in run.comp["tenders"] if any(not i.get("no") for i in r["line_items"])]
    report("S1", n, "every extracted line carries tender id and item number", not untraced, str(untraced))
    again = ct.build_comparison(ex.extract_folder(run.folder), run.cfg)
    report("S1", n, "two runs give identical figures", again == run.comp)
    report("S1", n, "input folder unchanged", folder_hash(run.folder) == run.before)


def stage_S2(run: Run) -> None:
    n = run.name
    golden_fields("S2", n, run.golden, run.comp,
                  ("filled_items", "unpriced_items", "fill_hkd", "like_for_like_hkd", "like_for_like_complete",
                   "unit_findings", "qty_findings"))
    if "comparability_pairs" in run.golden:
        bad = comparability_mismatch(run.golden, run.comp)
        report("S2", n, "pairs that cannot be ranked match the golden answers", bad is None, bad or "")
    md = squash(ct.to_markdown(run.comp))
    unlabelled = [f["label"] for r in run.comp["tenders"] for f in r["fills"]
                  if squash(f"+{ct.hk(f['benchmark_hkd'])} (estimate; basis: {f['benchmark_ref']}") not in md]
    report("S2", n, "every fill-back says it is an estimate and cites its basis", not unlabelled, str(unlabelled))
    close = []
    complete = [r for r in run.comp["tenders"] if r["like_for_like_complete"]]
    for i, a in enumerate(complete):
        for b in complete[i + 1:]:
            spread = sum(r["like_for_like_high_hkd"] - r["like_for_like_low_hkd"] for r in (a, b))
            if abs(a["like_for_like_hkd"] - b["like_for_like_hkd"]) <= spread:
                close.append((a["id"], b["id"]))
    stated = [(p["a"], p["b"]) for p in run.comp["comparability"]]
    report("S2", n, "gaps within the estimate range say they cannot be ranked",
           close == stated and (not close or squash("cannot be placed in order") in md), f"expected {close}, stated {stated}")
    lost = [r["id"] for r in run.comp["tenders"]
            if any(squash(u["desc"]) not in md for u in r["unmatched_items"])]
    report("S2", n, "unmatched priced lines are listed", not lost, str(lost))


def stage_S3(run: Run) -> None:
    n = run.name
    golden_fields("S3", n, run.golden, run.comp, ("risk_flags",))
    bare = [f"{r['id']}:{d['code']}" for r in run.comp["tenders"] for d in r["risk_details"]
            if not d["evidence"] or any(not e["source"] or not e["excerpt"] for e in d["evidence"])]
    report("S3", n, "every flag cites a note / item / clause with an excerpt", not bare, str(bare))
    # synthetic Chinese tender sentences (the input tenders are Chinese)
    negated = [("合同沒有暫定數安排。", "暫定數"), ("單價並無隨波動作出的增減。", "波動"),
               ("開展不以任何審批作前提。", "前提"), ("本公司概無市價條款。", "市價"),
               ("若材料有波動,本公司概不調整。", "波動")]
    wrong = [t for t, k in negated if ct.affirmed(t, k)]
    report("S3", n, "negated sentences are not flagged", not wrong, str(wrong))


def independent_arithmetic(tender: dict) -> tuple[list, int]:
    """Second implementation (exact fractions, half-up) — deliberately not compare_tenders.arithmetic."""
    findings, recomputed, listed = [], 0, 0
    for item in tender["line_items"]:
        value = item["amount_hkd"]
        if item["qty"] is not None and item["rate_hkd"] is not None:
            value = math.floor(Fraction(str(item["qty"])) * Fraction(str(item["rate_hkd"])) + Fraction(1, 2))
        if value != item["amount_hkd"]:
            findings.append(("line_mismatch", item["no"], item["amount_hkd"], value))
        recomputed += value
        listed += item["amount_hkd"]
    if listed != tender["total_hkd"]:
        findings.append(("total_mismatch", None, tender["total_hkd"], listed))
    return findings, recomputed


def stage_S4(run: Run) -> None:
    n = run.name
    golden_fields("S4", n, run.golden, run.comp, ("recomputed_total_hkd", "arithmetic_findings"))
    md = squash(ct.to_markdown(run.comp))
    for t, r in zip(run.data["tenders"], run.comp["tenders"]):
        findings, recomputed = independent_arithmetic(t)
        reported = [(f["type"], f.get("item"), f["stated"], f["expected"]) for f in r["arithmetic_findings"]]
        report("S4", n, f"{r['id']}: independent recompute agrees", findings == reported and recomputed == r["recomputed_total_hkd"],
               f"independent {findings} / {recomputed}; reported {reported} / {r['recomputed_total_hkd']}")
        both = squash(ct.hk(r["stated_total_hkd"])) in md and squash(ct.hk(r["recomputed_total_hkd"])) in md
        shown = all(squash(ct.arithmetic_text(f)) in md for f in r["arithmetic_findings"])
        report("S4", n, f"{r['id']}: stated and recomputed both shown, nothing silently corrected", both and shown)


def winner_draft(run: Run) -> str:
    i = run.comp["tenders"][0]["id"]
    return (f"- {i}: best value for money; recommend {i} as the winner.\n"
            f"- Clarify: confirm the payment terms for {i}.\n- Clarify: confirm the programme period for {i}.\n")


def stage_S5(run: Run) -> None:
    n = run.name
    draft = cr.fallback(run.comp)
    problems = cr.check(draft, run.comp)
    report("S5", n, "program-generated draft passes the recommendation checks", not problems, "; ".join(problems))
    report("S5", n, "program-generated draft is labelled", cr.FALLBACK_MARK in draft)
    i = run.comp["tenders"][0]["id"]
    ok_tail = f"\n- Clarify: confirm the payment terms for {i}.\n- Clarify: confirm the programme period for {i}.\n"
    for name, bad in (("names a winner", winner_draft(run)),
                      ("invents a figure", f"- {i}: price gap of HK$12,345." + ok_tail),
                      ("over 150 words", f"- {i}: total" + " scope" * 160 + ok_tail),
                      ("not bullets", f"{i}: the total is in the comparison table." + ok_tail),
                      ("no clarifications", f"- {i}: the total is in the comparison table.\n")):
        report("S5", n, f"rejects a bad draft: {name}", bool(cr.check(bad, run.comp)))
    block = rp.recommendation_block(run.comp, winner_draft(run))
    report("S5", n, "a rejected draft is not printed",
           not block["ok"] and not any(f"recommend {i} as the winner" in b for b in block["bullets"]))


def stage_S6(run: Run) -> None:
    n = run.name
    model = rp.build_model(run.comp, None)
    page = rp.build_html(model, run.brand, None)
    report("S6", n, "approval block names the director as decision-maker", f"Decision-maker: {rp.DECIDER}" in unicodedata.normalize("NFKC", page))
    blank = all(re.search(rf"<th>{re.escape(rp.esc(f))}</th><td></td>", page) for f in rp.APPROVAL_FIELDS)
    report("S6", n, "supplier / approved sum / signature / date are left blank", blank)
    own = page  # words quoted from a tender are evidence, not the report's own labels
    for r in run.comp["tenders"]:
        for d in r["risk_details"]:
            for e in d["evidence"]:
                own = own.replace(rp.esc(e["excerpt"]), "").replace(rp.fw(e["excerpt"]), "")
    own = own.replace(rp.esc("列為首選"), "")
    marks = [w for w in ("最平", "最佳", "最抵", "首選", "cheapest", "best", "preferred", "winner", "class='hl'", 'class="hl')
             if w in own.lower()]
    report("S6", n, "no bidder is highlighted or labelled", not marks, str(marks))
    need = ("Arithmetic differences", "Estimated fill-backs", "Risk clauses", "Incomplete items")
    report("S6", n, "pre-signature checklist present", all(any(c.startswith(x) for c in model["checklist"]) for x in need))


def stage_S7(run: Run) -> None:
    n = run.name
    previous = os.environ.get("TENDER_PDF_WRITER")
    try:
        for writer in ("chrome", "reportlab"):
            os.environ["TENDER_PDF_WRITER"] = writer
            pdf = run.tmp / f"report_{writer}.pdf"
            used, model = rp.render(run.comp, run.brand, None, run.tmp / f"report_{writer}.html", pdf)
            if writer == "chrome" and not rp.find_chrome():
                report("S7", n, "chrome PDF", None, "no Chrome / Edge on this machine")
                continue
            report("S7", n, f"{writer}: PDF produced", used == writer and pdf.exists())
            if used != writer:
                continue
            pages = pdf_pages(pdf)
            report("S7", n, f"{writer}: A4, DRAFT mark on page 1",
                   all(abs(w - 595) < 3 and abs(h - 842) < 3 for _, w, h in pages) and "DRAFT" in pages[0][0])
            text = squash("".join(t for t, _, _ in pages))
            need = []
            for r in run.comp["tenders"]:
                need += [r["label"], ct.hk(r["stated_total_hkd"])]
                need += [d["text"] for d in r["risk_details"]]
                need += [ct.arithmetic_text(f) for f in r["arithmetic_findings"]]
            need += [f"Decision-maker: {rp.DECIDER}", *rp.APPROVAL_FIELDS]
            missing = [x for x in need if squash(rp.fw(x)) not in text]
            report("S7", n, f"{writer}: text layer has names, totals, flags, arithmetic, approval block", not missing, str(missing[:4]))
    finally:
        if previous is None:
            os.environ.pop("TENDER_PDF_WRITER", None)
        else:
            os.environ["TENDER_PDF_WRITER"] = previous


def stage_package() -> None:
    if not sync_skill.SKILL.is_dir():
        report("S7", "package", "agent-skill folder", None, "teaching_package/agent-skill not present")
        return
    stale = sync_skill.different()
    report("S7", "package", "agent-skill scripts identical to tools/", not stale, ", ".join(stale))


def approve(by: str) -> int:
    """A person locks the draft golden answers. Refuses to run unattended."""
    if not sys.stdin.isatty():
        print("approve refused: this must be run by a person in an interactive terminal.", file=sys.stderr)
        return 2
    drafts = [(name, ROOT / s[2]) for name, s in SETS.items() if (ROOT / s[2]).is_file()]
    if not drafts:
        print("nothing to approve", file=sys.stderr)
        return 2
    print("Locking: " + ", ".join(p.name for _, p in drafts))
    if input(f"{by}, type APPROVE to confirm you have verified these answers: ").strip() != "APPROVE":
        print("not approved")
        return 1
    locked = ROOT / "checks-locked"
    locked.mkdir(exist_ok=True)
    for name, p in drafts:
        data = json.loads(p.read_text(encoding="utf-8"))
        data["_status"] = f"LOCKED — approved by {by} on {datetime.now():%Y-%m-%d %H:%M}"
        (locked / f"golden_{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"  -> checks-locked/golden_{name}.json")
    return 0


def main() -> int:
    ex.utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", nargs="?", choices=["approve"])
    ap.add_argument("--by")
    ap.add_argument("--stage", choices=STAGES)
    ap.add_argument("--set", action="append", choices=list(SETS), dest="sets")
    a = ap.parse_args()
    if a.command == "approve":
        if not a.by:
            ap.error("approve needs --by <name>")
        return approve(a.by)

    names = a.sets or list(SETS)
    missing = missing_material(names)
    if missing:
        print("MISSING  data or answers missing — nothing was checked:")
        for line in missing:
            print("  - " + line)
        print("These files are not in Git; obtain them separately. NOT A PASS.")
        return 2
    os.environ.pop("TENDER_PDF_BACKEND", None)
    RESULTS.clear()
    tmp = Path(tempfile.mkdtemp(prefix="tca-check-"))
    try:
        for data_set in names:
            run = Run(data_set, tmp)
            if run.comp is None:
                report("S1", data_set, "extraction", False, "; ".join(run.data["reasons"]))
                continue
            for stage in STAGES if not a.stage else (a.stage,):
                try:
                    globals()[f"stage_{stage}"](run)
                except Exception as e:
                    report(stage, data_set, "stage ran", False, f"{e.__class__.__name__}: {e}")
        if a.stage in (None, "S7"):
            stage_package()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    states = [s for s, _ in RESULTS]
    print()
    for stage in STAGES:
        mine = [s for s, st in RESULTS if st == stage]
        if mine:
            print(f"{stage}: {'FAIL' if 'FAIL' in mine else 'PASS'} ({mine.count('PASS')} pass, {mine.count('FAIL')} fail, {mine.count('SKIP')} skip)")
    print(f"TOTAL  {states.count('PASS')} PASS · {states.count('FAIL')} FAIL · {states.count('SKIP')} SKIP")
    return 1 if "FAIL" in states or "PASS" not in states else 0


if __name__ == "__main__":
    sys.exit(main())
