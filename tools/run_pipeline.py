#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""One command: extract → compare → recommendation check → report.

    python tools/run_pipeline.py --input <tender folder> --config <config.json> --out <output folder> \
        [--recommendation <draft.md>]

exit 0 = a complete draft (findings are normal) · exit 2 = blocked: extraction
is not reliable (or the inputs are unreadable) and no comparison figures are
written · exit 1 = no PDF writer on this machine.
Without --recommendation the program-generated draft is used and labelled.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import check_recommendation as cr  # noqa: E402
import compare_tenders as ct  # noqa: E402
import extract_tenders as ex  # noqa: E402
import render_comparison_pdf as rp  # noqa: E402

OUTPUTS = ("tenders_extracted.json", "comparison.json", "tender_comparison.md", "recommendation_fallback.md",
           "tender_comparison_report.html", "tender_comparison_report.pdf")


def run(input_dir: Path, config: Path, out: Path, recommendation: Path | None = None) -> int:
    o, i = out.resolve(), input_dir.resolve()
    if o == i or i in o.parents or o in i.parents:
        print("PIPELINE  refused: the output folder is, holds, or is inside the tender folder", file=sys.stderr)
        return ex.EXIT_BLOCKED
    ex.assert_not_input(out, input_dir)
    out.mkdir(parents=True, exist_ok=True)
    for name in OUTPUTS:  # results from an earlier run must not survive a blocked run
        (out / name).unlink(missing_ok=True)

    try:
        cfg = json.loads(config.read_text(encoding="utf-8"))
        brand = json.loads(rp.brand_file().read_text(encoding="utf-8"))
        rec_md = recommendation.read_text(encoding="utf-8-sig") if recommendation else None
    except (OSError, ValueError) as e:
        print(f"PIPELINE  BLOCKED — {e}", file=sys.stderr)
        return ex.EXIT_BLOCKED

    data = ex.extract_folder(input_dir)
    (out / "tenders_extracted.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    if data["status"] != "ok":
        print("PIPELINE  BLOCKED at extraction — no comparison figures written:", file=sys.stderr)
        for r in data["reasons"]:
            print("  - " + r, file=sys.stderr)
        return ex.EXIT_BLOCKED
    print(f"1 EXTRACT         {len(data['tenders'])} tenders")

    try:
        comp = ct.build_comparison(data, cfg)
    except ValueError as e:
        print(f"PIPELINE  BLOCKED — {e}", file=sys.stderr)
        return ex.EXIT_BLOCKED
    ct.write_outputs(comp, out / "tender_comparison.md")
    findings = sum(len(r["arithmetic_findings"]) for r in comp["tenders"])
    print(f"2 COMPARE         arithmetic findings {findings}; risk flags "
          + ", ".join(f"{r['id']}={len(r['risk_flags'])}" for r in comp["tenders"]))

    (out / "recommendation_fallback.md").write_text(cr.fallback(comp), encoding="utf-8")
    print("3 RECOMMENDATION  " + ("checking " + recommendation.name if recommendation else "no draft given — program-generated draft"))

    writer, model = rp.render(comp, brand, rec_md, out / "tender_comparison_report.html", out / "tender_comparison_report.pdf")
    if not model["recommendation"]["ok"]:
        print("                  draft FAILED its checks and was not printed: " + "; ".join(model["recommendation"]["bullets"]))
    if not writer:
        print("4 RENDER          no PDF writer available; HTML written", file=sys.stderr)
        return 1
    print(f"4 RENDER          {ex.rel(out / 'tender_comparison_report.pdf')} (via {writer})")
    print(f"DRAFT only. Stop here: the {rp.DECIDER.lower()} checks, decides and signs.")
    return 0


def main() -> int:
    ex.utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True)
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--recommendation")
    a = ap.parse_args()
    return run(ex._resolve(a.input), ex._resolve(a.config), ex._resolve(a.out),
               ex._resolve(a.recommendation) if a.recommendation else None)


if __name__ == "__main__":
    sys.exit(main())
