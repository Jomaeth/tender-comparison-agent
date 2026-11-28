#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Copy the tools into teaching_package/agent-skill/ (tools/ is the single source of truth).

    python tools/sync_skill.py            copy
    python tools/sync_skill.py --check    exit 1 if any copy differs
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "teaching_package" / "agent-skill"
SCRIPTS = ("extract_tenders.py", "compare_tenders.py", "check_recommendation.py", "render_comparison_pdf.py",
           "run_pipeline.py", "golden.py")
FILES = [(f"tools/{n}", f"scripts/{n}") for n in SCRIPTS] + [
    ("config/brand.json", "references/brand.json"),
    ("brand_assets/ODD Logo.png", "brand_assets/ODD Logo.png"),
]


def different() -> list[str]:
    return [dst for src, dst in FILES
            if not (SKILL / dst).is_file() or (SKILL / dst).read_bytes() != (ROOT / src).read_bytes()]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if not a.check:
        for src, dst in FILES:
            (SKILL / dst).parent.mkdir(parents=True, exist_ok=True)
            (SKILL / dst).write_bytes((ROOT / src).read_bytes())
    stale = different()
    print(f"agent-skill copies differ: {', '.join(stale)}" if stale else f"agent-skill: {len(FILES)} files identical")
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
