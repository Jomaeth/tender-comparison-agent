# -*- coding: utf-8 -*-
"""Comparison of tool results with golden answers (shared by check.py and verify.py).

A golden file is compared only on the keys it lists.
"""
from __future__ import annotations

import json
import re
import unicodedata

TENDER_FIELDS = ("stated_total_hkd", "recomputed_total_hkd", "line_count", "line_items", "duration_weeks", "deposit_pct",
                 "payment_terms", "warranty_months", "validity_days", "filled_items", "unpriced_items", "fill_hkd",
                 "like_for_like_hkd", "like_for_like_complete", "arithmetic_findings", "unit_findings", "qty_findings",
                 "risk_flags")


def squash(s) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", str(s)))


def same(expected, actual, key: str = "") -> bool:
    if isinstance(expected, dict):
        return isinstance(actual, dict) and all(k in actual and same(v, actual[k], k) for k, v in expected.items())
    if isinstance(expected, list):
        if not isinstance(actual, list) or len(expected) != len(actual):
            return False
        if all(isinstance(x, str) for x in expected):
            return sorted(expected) == sorted(map(str, actual))
        pool = list(actual)
        for e in expected:
            hit = next((i for i, a in enumerate(pool) if same(e, a)), None)
            if hit is None:
                return False
            pool.pop(hit)
        return True
    if isinstance(expected, bool) or expected is None:
        return expected is actual
    if isinstance(expected, (int, float)):
        if not isinstance(actual, (int, float)) or isinstance(actual, bool):
            return False
        if key in ("rate_per_base", "qty_in_base", "quoted_qty_in_base"):
            return abs(actual - expected) <= 0.005 * abs(expected)
        return abs(actual - expected) < 0.5 if key.endswith("_hkd") else abs(actual - expected) < 1e-9
    return squash(expected) == squash(actual)


def differences(want: dict, got: dict, fields=TENDER_FIELDS) -> tuple[list[str], list[str]]:
    """(fields compared, mismatch descriptions) for one tender."""
    listed = [f for f in fields if f in want]
    bad = [f"{f}: golden={json.dumps(want[f], ensure_ascii=False)[:120]} actual={json.dumps(got.get(f), ensure_ascii=False)[:120]}"
           for f in listed if not same(want[f], got.get(f), f)]
    return listed, bad


def pairs(items) -> list[tuple[str, str]]:
    return sorted(tuple(sorted(p)) for p in items)


def comparability_mismatch(golden: dict, comp: dict) -> str | None:
    """None when the golden does not list comparability_pairs or they agree."""
    if "comparability_pairs" not in golden:
        return None
    want = pairs(golden["comparability_pairs"])
    got = pairs((p["a"], p["b"]) for p in comp["comparability"])
    return None if want == got else f"golden={want} actual={got}"
