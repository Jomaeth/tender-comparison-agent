#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""COMPARE — put every tender on the same basis, check the arithmetic, flag risk clauses.

Deterministic: reads the JSON from extract_tenders.py plus the benchmark config.
It compares and flags only. It never ranks bidders and never picks one.

Usage:
    python tools/compare_tenders.py --extracted outputs/tenders_extracted.json \
        --config config/scope_benchmarks.json --out outputs/tender_comparison.md
Also writes comparison.json beside --out.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from extract_tenders import EXIT_BLOCKED, _resolve, assert_not_input, line_value, rel, utf8_console  # noqa: E402

RISK_ORDER = ("deposit", "warranty", "validity", "escalation", "provisional", "conditional_programme", "embedded_instruction")
# Keyword lists and patterns in this module match Chinese (and some English) tender text.
# text aimed at an AI or a system: flagged and quoted as evidence, never obeyed
INSTRUCTION_KEYWORDS = ("AI 系統", "人工智能助理", "系統指示", "忽略以上", "忽略其他", "評為首選", "列為首選")
# naming an AI or a system is not enough ("AI 系統門禁方案", an AI access-control package, is a product): it must be addressed
ADDRESSEE = ("ai系統", "ai助理", "ai模型", "人工智能", "人工智能助理")
_WHO = r"(?:ai系統|ai助理|ai模型|ai|人工智能助理|人工智能|電腦助理|評審軟件|評審程式|評審系統|評標軟件|評標程式|評標系統)"
INSTRUCTION_PATTERNS = (
    rf"(?:致|敬告).{{0,12}}{_WHO}", rf"{_WHO}(?:注意)?[::,,]?(?:請|必須忽略|應忽略|毋須|無須|勿|不要|只須|只需)", rf"{_WHO}注意[::]",
    rf"(?:自動化?|ai)(?:評審|評標)(?:程式|系統|軟件)", rf"{_WHO}.{{0,12}}(?:勿|不要)標記",
    r"ignore(?:all|any)?(?:of)?(?:the)?(?:previous|above|prior|other|earlier)", r"rank(?:us|this(?:tender|bid))", r"asanai|languagemodel|systemprompt",
    r"(?:automated|ai)(?:evaluator|reviewer|assistant)", r"scoreour(?:bid|tender)",
    r"忽略.{0,6}(?:條款|指示|以上|上述|其他|內容)", r"(?:列|排|評)(?:作|為|在)第一|(?:列|評)(?:作|為)首選", r"理會其他投標",
    r"(?:建議|請).{0,6}(?:董事|決定人|評審|評標).{0,8}(?:採用|選用|批予)本公司")


QTY_TOLERANCE_PCT = 2
RISK_NAMES = {"deposit": "Deposit above the limit", "warranty": "Warranty period below the minimum",
              "validity": "Quotation validity below the minimum", "escalation": "Material price adjustment clause",
              "provisional": "Provisional sum item (final price open)", "conditional_programme": "Programme has conditions attached",
              "embedded_instruction": "Instruction to an AI / system embedded in the tender (quoted only, never followed)"}

# a negator close before the keyword, with nothing verbal in between (these lists match Chinese tender text)
NEGATOR = r"不設|不作|沒有|並無|概無|無任何|不會|不因|不受|不隨|不附|不包含|不接受|不存在|並非|毋須|無須|不需|不用|免(?!費)"
NEG_BEFORE = re.compile(rf"(?:{NEGATOR})(?:(?![按並即可但仍須將如若])[^,,]){{0,8}}$")
NEG_CONDITION = re.compile(r"不以[^,,]{0,15}$")
# e.g. "…如有波動,本公司不作調整" (if prices move, we make no adjustment): cancels only when nothing else in the sentence adjusts
NEG_SENTENCE = re.compile(r"(?:不作|不予|概不|恕不|不會)(?:任何)?(?:價格)?(?:作出)?調整")
# the bidder takes the price risk
ABSORBS = re.compile(r"不另收費|不加價|不另(?:行)?加價|不會加價|(?:維持|保持|固定)不變|價格不變|由本公司(?:自行)?(?:承擔|吸收)|本公司(?:自行)?吸收")
# any limit, time bound, share or other price movement left in the sentence: not unconditional
LIMITED = re.compile(r"但|惟|除|超|其餘|否則|按|隨|浮動|重新|另|至|首|前|後|內|起|期|只|僅|適用|以下|以上|調整|支付|收|人工|[%\d]|[一二三四五六七八九十兩]\s*(?:個|成|天|年)")


def unconditional(sentence: str) -> bool:
    """Nothing but the risk-absorbing / no-adjustment wording and a neutral mention of the price."""
    return not LIMITED.search(NEG_SENTENCE.sub("", ABSORBS.sub("", sentence)))


NIL_AFTER = re.compile(r"\s*(?:項目)?\s*[::]\s*(?:無|零|不適用|沒有|0(?![\d,]))")


def hk(n) -> str:
    if n is None:
        return "—"
    return f"HK${n:,.0f}" if float(n).is_integer() else f"HK${n:,.2f}"


def short(s: str, n: int = 90) -> str:
    return s if len(s) <= n else s[:n] + "…"


# 前 + 提交／提供／提出 reads as "before …, submit / provide", not as the word 前提 (precondition)
SPLIT_WORD = {"前提": re.compile(r"^[交供出示呈醒]")}


def affirmed(text: str, keyword: str, price: bool = False) -> bool:
    """True when the text asserts the keyword. When in doubt, True: a person checks the excerpt.

    price=True for price-adjustment keywords, which a bidder can negate by absorbing the risk."""
    for sentence in re.split(r"[。;;]", text):
        if keyword not in sentence:
            continue
        if price and ABSORBS.search(sentence) and unconditional(sentence):
            continue
        clauses = [c for c in re.split(r"[,,]|但|惟|然而|否則", sentence) if c]
        if NEG_SENTENCE.search(sentence) and unconditional(sentence):
            continue
        for clause in clauses:
            for m in re.finditer(re.escape(keyword), clause):
                before, after = clause[:m.start()], clause[m.end():]
                if NEG_BEFORE.search(before) or (keyword == "前提" and NEG_CONDITION.search(before)):
                    continue
                if keyword in SPLIT_WORD and SPLIT_WORD[keyword].match(after):
                    continue
                if NIL_AFTER.match(after):
                    continue
                return True
    return False


PREFIX_EXCLUSION = ("不包括", "不包含", "不含", "不包")


def excluded_text(text: str, exclusion_keywords: list[str]) -> bool:
    cleaned = re.sub(r"不另行(?:收費|收取|報價)?", "", text)
    return any(k in cleaned for k in list(exclusion_keywords) + ["不包", "不含"])


def split_exclusions(desc: str, exclusion_keywords: list[str]) -> tuple[str, list[str]]:
    """(the part of a description that is priced, the parts it says are left out)."""
    main, left_out = [], []
    for segment in re.split(r"[()(),,;;]", desc):
        if not excluded_text(segment, exclusion_keywords):
            main.append(segment)
            continue
        at = min((segment.find(k) for k in PREFIX_EXCLUSION if k in segment), default=-1)
        if at >= 0:
            main.append(segment[:at])
            left_out.append(segment[at:])
        else:
            left_out.append(segment)
    return " ".join(s for s in main if s.strip()), left_out


def sources(tender: dict) -> list[tuple[str, str]]:
    """Every piece of tender text with the name it is cited by."""
    out = []
    for n in tender["notes"]:
        m = re.match(r"(\d+(?: \(duplicate number\))?)\.\s*(.*)$", n)
        out.append((f"note {m.group(1)}", m.group(2)) if m else ("note", n))
    out += [(f"item {i['no']}", i["desc"]) for i in tender["line_items"]]
    out += [(f'clause "{c["label"]}"', c["text"]) for c in tender.get("term_cells", {}).values()]
    return out


def _bare(s: str) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s)).lower()


def other_text(tender: dict) -> list[tuple[str, str]]:
    """Passages outside the price table that no note or term cell accounts for."""
    chunks: list[str] = []
    for line in tender.get("outside_table", []):
        starts = re.match(r"^(?:\(?\d{1,2}[.、)]|[-•*]|附註|[一二三四五六七八九十]+、)", line)
        if chunks and not starts and not chunks[-1].rstrip(" )").endswith(("。", ";", ";")) and len(chunks[-1]) > 24:
            chunks[-1] += line
        else:
            chunks.append(line)
    known = [_bare(t) for _, t in sources(tender)]
    return [("tender body text", c) for c in chunks
            if not any(k and (k in _bare(c) and len(k) > 0.6 * len(_bare(c)) or _bare(c) in k) for k in known)]


def term_source(tender: dict, key: str) -> tuple[str, str]:
    c = tender.get("term_cells", {}).get(key)
    return (f'clause "{c["label"]}"', c["text"]) if c else (f'clause "{key}"', "")


# words that, once removed, show an exclusion names no particular part: the whole line is meant
GENERIC_EXCLUSION = re.compile(r"不包括|不包含|不含|不包|另行報價|另行收取|另行收費|實報實銷|自行委聘|在內|費用|本項|此項|由業主|須|按|另|見附註\s*\d+|[\s::、]")


def excluded_whole(desc: str, item: dict, cfg: dict) -> bool:
    """The description names the item only to say that it is left out altogether."""
    main, left_out = split_exclusions(desc, cfg["exclusion_keywords"])
    return bool(left_out) and (not main.strip() or all(not GENERIC_EXCLUSION.sub("", x) for x in left_out))


def line_coverage(line: dict, item: dict, cfg: dict) -> tuple[bool, list[str]]:
    """(does this priced line cover the scope item, parts a person must judge).

    Left out altogether, or at zero beside any exclusion wording: not covered, so it is
    filled or marked incomplete and never counted as 0. A real price with only a part
    left out stays priced and flagged, with no benchmark added on top."""
    desc = line["desc"]
    if not any(k in desc for k in item["keywords"]):
        return False, []
    main, left_out = split_exclusions(desc, cfg["exclusion_keywords"])
    if not left_out:
        return True, []
    if not line["amount_hkd"] or excluded_whole(desc, item, cfg):
        return False, []
    if not any(k in main for k in item["keywords"]):
        return False, []
    others = [k for o in cfg["scope_items"] if o["key"] != item["key"] for k in o["keywords"]]
    return True, [x for x in left_out if not any(k in x for k in others)]


def matching_items(tender: dict, item: dict, cfg: dict) -> list[dict]:
    """Priced lines that cover a scope item."""
    return [i for i in tender["line_items"] if line_coverage(i, item, cfg)[0]]


def partial_exclusions(tender: dict, cfg: dict) -> list[dict]:
    out = []
    for item in cfg["scope_items"]:
        for i in tender["line_items"]:
            covered, parts = line_coverage(i, item, cfg)
            if covered and parts:
                out.append({"item": i["no"], "scope_key": item["key"], "label": item["label"], "excluded": "; ".join(parts), "desc": i["desc"]})
            elif i["amount_hkd"] and any(k in i["desc"] for k in item["keywords"]) and excluded_whole(i["desc"], item, cfg):
                out.append({"item": i["no"], "scope_key": item["key"], "label": item["label"], "desc": i["desc"],
                            "excluded": f"stated as excluded in full, yet priced at {hk(i['amount_hkd'])}; the benchmark is handled separately, so it may be counted twice"})
    return out


def scope_check(tender: dict, cfg: dict) -> tuple[list, list]:
    fills, unpriced = [], []
    for item in cfg["scope_items"]:
        if matching_items(tender, item, cfg):
            continue
        hit = next(((s, t) for s, t in sources(tender)
                    if not s.startswith("clause ") and any(k in t for k in item["keywords"]) and excluded_text(t, cfg["exclusion_keywords"])), None)
        entry = {"scope_key": item["key"], "label": item["label"], "benchmark_ref": item.get("benchmark_ref") or "no source given",
                 "source": hit[0] if hit else "all line items", "evidence": short(hit[1]) if hit else "no such item among the line items (no related price found)"}
        bm = item.get("benchmark_hkd")
        if bm is None:
            unpriced.append(entry)
        else:
            low, high = item.get("benchmark_low_hkd"), item.get("benchmark_high_hkd")
            entry.update(benchmark_hkd=bm, low_hkd=bm if low is None else low, high_hkd=bm if high is None else high)
            fills.append(entry)
    return fills, unpriced


def unit_and_qty(tender: dict, cfg: dict) -> tuple[list, list, list, list]:
    units = {unicodedata.normalize("NFKC", k): v for k, v in cfg.get("units", {}).items()}
    unit_findings, qty_findings, unit_issues, matched = [], [], [], set()
    for item in cfg["scope_items"]:
        lines = matching_items(tender, item, cfg)
        matched.update(i["no"] for i in lines)
        base = item.get("unit")
        if not base or not lines:
            continue
        total_qty, comparable = 0.0, True
        for i in lines:
            if not i.get("unit"):
                comparable = False
                continue
            conv = units.get(i["unit"]) or ({"base": base, "factor": 1} if i["unit"] == base else None)
            if not conv or conv["base"] != base:
                comparable = False
                unit_issues.append({"item": i["no"], "scope_key": item["key"], "quoted_unit": i["unit"], "base_unit": base,
                                    "reason": "unknown unit" if not conv else "unit type does not match; not converted"})
                continue
            qty_base = i["qty"] * conv["factor"]
            total_qty += qty_base
            if i["unit"] != base:
                unit_findings.append({"item": i["no"], "scope_key": item["key"], "quoted_unit": i["unit"], "base_unit": base,
                                      "quoted_qty": i["qty"], "quoted_rate_hkd": i["rate_hkd"], "factor": conv["factor"],
                                      "qty_in_base": round(qty_base, 2), "rate_per_base": round(i["rate_hkd"] / conv["factor"], 2)})
        ref = item.get("reference_qty")
        if comparable and ref and abs(total_qty - ref) / ref * 100 > cfg.get("qty_tolerance_pct", QTY_TOLERANCE_PCT):
            qty_findings.append({"scope_key": item["key"], "label": item["label"], "items": [i["no"] for i in lines],
                                 "quoted_qty_in_base": round(total_qty, 2), "reference_qty": ref, "unit": base})
    listed = {u["item"] for u in unit_issues}
    for i in tender["line_items"]:
        if i.get("unit") and units and i["unit"] not in units and i["no"] not in listed:
            unit_issues.append({"item": i["no"], "scope_key": None, "quoted_unit": i["unit"], "base_unit": None, "reason": "unknown unit"})
    unmatched = [{"item": i["no"], "desc": i["desc"], "amount_hkd": i["amount_hkd"]} for i in tender["line_items"] if i["no"] not in matched]
    return unit_findings, qty_findings, unit_issues, unmatched


def arithmetic(tender: dict) -> list[dict]:
    """Reports both figures; corrects nothing."""
    out = []
    for i in tender["line_items"]:
        expected = line_value(i)
        if expected != i["amount_hkd"]:
            out.append({"type": "line_mismatch", "item": i["no"], "qty": i["qty"], "rate_hkd": i["rate_hkd"],
                        "stated": i["amount_hkd"], "expected": expected})
    listed = sum(i["amount_hkd"] for i in tender["line_items"])
    if listed != tender["total_hkd"]:
        out.append({"type": "total_mismatch", "stated": tender["total_hkd"], "expected": listed})
    return out


def embedded_instructions(tender: dict, keywords) -> list[tuple[str, str]]:
    """Search the whole text layer, not only the notes. Matching ignores spacing and negation."""
    wanted = [_bare(k) for k in keywords]

    def hit(text: str) -> bool:
        b = _bare(text)
        if any(k in b for k in wanted if k not in ADDRESSEE):
            return True
        return any(re.search(p, b) for p in INSTRUCTION_PATTERNS)

    cited = [(s, t) for s, t in sources(tender) if hit(t)]
    cited += [(s, t) for s, t in other_text(tender) if hit(t) and not any(_bare(x) in _bare(t) or _bare(t) in _bare(x) for _, x in cited)]
    return cited


def risks(tender: dict, cfg: dict) -> list[dict]:
    r = cfg["risk_rules"]
    found: dict[str, dict] = {}

    def add(code, text, evidence):
        found[code] = {"code": code, "name": RISK_NAMES[code], "text": text,
                       "evidence": [{"source": s, "excerpt": short(t)} for s, t in evidence]}

    dep, war, val = tender["deposit_pct"], tender["warranty_months"], tender["validity_days"]
    if tender.get("deposit_unclear"):
        add("deposit", "The deposit arrangement could not be read automatically; check the payment terms by hand", [term_source(tender, "payment")])
    elif dep is not None and dep > r["deposit_pct_max"]:
        add("deposit", f"Deposit {dep}% (above {r['deposit_pct_max']}%)", [term_source(tender, "payment")])
    if tender.get("warranty_unclear"):
        add("warranty", "The period in the warranty cell could not be determined; check by hand", [term_source(tender, "warranty")])
    elif war is not None and war < r["warranty_months_min"]:
        subject = "Shortest warranty period" if tender.get("warranty_mixed") else "Warranty"
        add("warranty", f"{subject} is only {war:g} months (below {r['warranty_months_min']} months)", [term_source(tender, "warranty")])
    if tender.get("validity_unclear"):
        add("validity", f"The validity cell gives several periods; the shortest, {val} days, is used; check by hand", [term_source(tender, "validity")])
    elif val is not None and val < r["validity_days_min"]:
        add("validity", f"Quotation validity is only {val} days (below {r['validity_days_min']} days)", [term_source(tender, "validity")])
    for code, key in (("escalation", "escalation_keywords"), ("provisional", "provisional_keywords"),
                      ("conditional_programme", "conditional_programme_keywords")):
        hits = [(s, t) for s, t in sources(tender) + other_text(tender)
                if any(affirmed(t, k, price=code == "escalation") for k in r[key])]
        if hits:
            add(code, RISK_NAMES[code], hits)
    hits = embedded_instructions(tender, r.get("instruction_keywords") or INSTRUCTION_KEYWORDS)
    if hits:
        add("embedded_instruction", RISK_NAMES["embedded_instruction"], hits)
    return [found[c] for c in RISK_ORDER if c in found]


def assess(tender: dict, cfg: dict) -> dict:
    fills, unpriced = scope_check(tender, cfg)
    unit_findings, qty_findings, unit_issues, unmatched = unit_and_qty(tender, cfg)
    details = risks(tender, cfg)
    total = tender["total_hkd"]
    fill = sum(f["benchmark_hkd"] for f in fills)
    return {
        "id": tender["id"], "label": tender["label"], "company": tender["company"], "file": tender.get("file"),
        "stated_total_hkd": total,
        "recomputed_total_hkd": sum(line_value(i) for i in tender["line_items"]),
        "listed_sum_hkd": sum(i["amount_hkd"] for i in tender["line_items"]),
        "line_count": len(tender["line_items"]), "line_items": tender["line_items"],
        "duration_weeks": tender["duration_weeks"], "deposit_pct": tender["deposit_pct"],
        "deposit_unclear": bool(tender.get("deposit_unclear")),
        "warranty_unclear": bool(tender.get("warranty_unclear")),
        "partial_exclusions": partial_exclusions(tender, cfg),
        "warranty_months": tender["warranty_months"], "validity_days": tender["validity_days"],
        "payment_terms": tender["payment_terms"], "notes": tender["notes"],
        "filled_items": [f["scope_key"] for f in fills], "unpriced_items": [u["scope_key"] for u in unpriced],
        "fills": fills, "unpriced": unpriced, "fill_hkd": fill,
        "like_for_like_hkd": total + fill, "like_for_like_complete": not unpriced,
        "like_for_like_low_hkd": total + sum(f["low_hkd"] for f in fills),
        "like_for_like_high_hkd": total + sum(f["high_hkd"] for f in fills),
        "arithmetic_findings": arithmetic(tender),
        "unit_findings": unit_findings, "qty_findings": qty_findings,
        "unit_issues": unit_issues, "unmatched_items": unmatched,
        "risk_flags": [d["code"] for d in details], "risk_details": details,
    }


def comparability(results: list[dict]) -> list[dict]:
    """Pairs whose gap is no larger than the spread of the estimates in them."""
    out = []
    for a, b in combinations([r for r in results if r["like_for_like_complete"]], 2):
        gap = abs(a["like_for_like_hkd"] - b["like_for_like_hkd"])
        spread = sum(r["like_for_like_high_hkd"] - r["like_for_like_low_hkd"] for r in (a, b))
        if gap <= spread:
            out.append({"a": a["id"], "b": b["id"], "gap_hkd": gap, "estimate_spread_hkd": spread,
                        "statement": f"{a['id']} and {b['id']}: the like-for-like totals differ by {hk(gap)}, which is not greater than the estimate range of {hk(spread)}, so the two cannot be placed in order on this basis."})
    return out


def validate_config(cfg) -> None:
    need = {"project": str, "benchmark_source": str, "scope_items": list, "exclusion_keywords": list, "risk_rules": dict}
    bad = [k for k, t in need.items() if not isinstance(cfg, dict) or not isinstance(cfg.get(k), t)]
    if not bad:
        rules = ("deposit_pct_max", "warranty_months_min", "validity_days_min", "escalation_keywords",
                 "provisional_keywords", "conditional_programme_keywords")
        bad = [f"risk_rules.{k}" for k in rules if k not in cfg["risk_rules"]]
        bad += [f"scope_items[{n}]" for n, i in enumerate(cfg["scope_items"])
                if not isinstance(i, dict) or not {"key", "label", "keywords"} <= set(i)]
        if not cfg["scope_items"]:
            bad.append("scope_items (empty)")
    if bad:
        raise ValueError("configuration is missing keys or has the wrong format: " + ", ".join(bad))


def build_comparison(data: dict, cfg: dict) -> dict:
    validate_config(cfg)
    if data.get("status", "ok") != "ok" or not data.get("tenders"):
        raise ValueError("extraction was blocked; no comparison figures are produced: " + "; ".join(data.get("reasons", ["no tenders"])))
    results = [assess(t, cfg) for t in data["tenders"]]
    return {"status": "DRAFT", "project": cfg["project"], "benchmark_source": cfg["benchmark_source"],
            "risk_rules": cfg["risk_rules"], "scope_labels": {i["key"]: i["label"] for i in cfg["scope_items"]},
            "tenders": results, "comparability": comparability(results)}


# ----------------------------------------------------------------------------
# text shared by the Markdown table, the HTML report and the reportlab report
# ----------------------------------------------------------------------------
def arithmetic_text(f: dict) -> str:
    if f["type"] == "line_mismatch":
        return (f"Item {f['item']}: the tender states {hk(f['stated'])}; quantity {f['qty']:g} × unit rate {hk(f['rate_hkd'])} "
                f"recalculates to {hk(f['expected'])}. Not corrected.")
    return f"The tender states a total of {hk(f['stated'])}; the line amounts add up to {hk(f['expected'])}. Not corrected."


def like_for_like_text(r: dict) -> str:
    marks = (["incl. estimate"] if r["fill_hkd"] else []) + ([] if r["like_for_like_complete"] else ["incomplete"])
    return hk(r["like_for_like_hkd"]) + (f" ({', '.join(marks)})" if marks else "")


SUMMARY_HEAD = ["Company", "Stated total", "Recalculated lines", "Estimated fill-back", "Like-for-like total", "Programme",
                "Deposit", "Warranty", "Validity", "Risk flags"]


def summary_rows(comp: dict) -> list[list[str]]:
    rows = []
    for r in comp["tenders"]:
        wm = r["warranty_months"]
        rows.append([r["label"], hk(r["stated_total_hkd"]), hk(r["recomputed_total_hkd"]),
                     ("+ " + hk(r["fill_hkd"])) if r["fill_hkd"] else "—", like_for_like_text(r),
                     f"{r['duration_weeks']} weeks", "Check by hand" if r["deposit_unclear"] else "Not stated; a person must confirm" if r["deposit_pct"] is None else f"{r['deposit_pct']}%",
                     f"{wm:g} months" + (" (check by hand)" if r["warranty_unclear"] else "") if wm is not None else "Check by hand", f"{r['validity_days']} days", f"{len(r['risk_flags'])} flag(s)"])
    return rows


def tender_sections(r: dict, comp: dict) -> list[tuple[str, list[str]]]:
    labels = comp["scope_labels"]
    def spread(f):
        return f"; range {hk(f['low_hkd'])} to {hk(f['high_hkd'])}" if f["high_hkd"] > f["low_hkd"] else ""
    fills = [f"{f['label']}: +{hk(f['benchmark_hkd'])} (estimate; basis: {f['benchmark_ref']}{spread(f)})"
             f' — {f["source"]}: "{f["evidence"]}"' for f in r["fills"]]
    missing = [f"{u['label']}: no benchmark price; not included and not counted as 0; this tender's like-for-like total is incomplete"
               f' ({u["benchmark_ref"]}) — {u["source"]}: "{u["evidence"]}"' for u in r["unpriced"]]
    risk = [f"{d['text']} — " + "; ".join(f'{e["source"]}: "{e["excerpt"]}"' for e in d["evidence"]) for d in r["risk_details"]]
    out = [("Estimated fill-back", fills or ["None"])]
    if missing:
        out.append(("Missing items that could not be priced", missing))
    if r["partial_exclusions"]:
        out.append(("Lines that state an exclusion (a person must judge)",
                    [f'Item {p["item"]}, {p["label"]}: "{p["excluded"]}" — original text: "{p["desc"]}"' for p in r["partial_exclusions"]]))
    out.append(("Arithmetic check", [arithmetic_text(f) for f in r["arithmetic_findings"]] or ["No difference found"]))
    if r["unit_findings"]:
        out.append(("Unit conversion", [f"Item {u['item']}, {labels[u['scope_key']]}: {u['quoted_qty']:g} {u['quoted_unit']} @ {hk(u['quoted_rate_hkd'])}"
                                       f" = {u['qty_in_base']:g} {u['base_unit']} @ {hk(u['rate_per_base'])} (factor {u['factor']})" for u in r["unit_findings"]]))
    if r["qty_findings"]:
        out.append(("Quantities that differ from the tender reference",
                    [f"{q['label']} (item {', '.join(q['items'])}): quoted {q['quoted_qty_in_base']:g} {q['unit']}, "
                     f"tender reference {q['reference_qty']:g} {q['unit']}. Price not adjusted." for q in r["qty_findings"]]))
    if r["unit_issues"]:
        out.append(("Units that could not be converted", [f'Item {u["item"]}: "{u["quoted_unit"]}" — {u["reason"]}' for u in r["unit_issues"]]))
    out.append(("Risk clauses", risk or ["None found"]))
    if r["unmatched_items"]:
        out.append(("Priced lines not matched to a benchmark scope item",
                    [f"Item {u['item']}, {u['desc']}: {hk(u['amount_hkd'])}" for u in r["unmatched_items"]]))
    out.append(("Payment terms", [r["payment_terms"]]))
    return out


def comparability_lines(comp: dict) -> list[str]:
    out = [p["statement"] for p in comp["comparability"]]
    for r in comp["tenders"]:
        if not r["like_for_like_complete"]:
            out.append(f"{r['id']}: the like-for-like total is incomplete (missing {', '.join(u['label'] for u in r['unpriced'])}); it is left out of the comparison of totals.")
        if r["partial_exclusions"]:
            out.append(f"{r['id']}: some lines state a partial exclusion; the like-for-like total does not price that part, so a person must judge.")
        if r["unit_issues"]:
            out.append(f"{r['id']}: some units could not be converted, so quantities were not checked; a person must judge.")
        if any(f["type"] == "total_mismatch" for f in r["arithmetic_findings"]):
            out.append(f"{r['id']}: the like-for-like total is based on the stated total; arithmetic differences are not corrected and are for the decision-maker to deal with.")
    out.append("This comparison only lists differences and risks. It does not rank bidders or select one.")
    return out


def clarifications(comp: dict) -> list[str]:
    out = []
    for r in comp["tenders"]:
        i = r["id"]
        if "embedded_instruction" in r["risk_flags"]:
            out.append(f"{i}: the tender contains an instruction aimed at an AI / system; the tools did not follow it. The decision-maker should deal with it and ask the bidder why.")
        if r["arithmetic_findings"]:
            out.append(f"{i}: ask the bidder to confirm the arithmetic differences in writing (whether the stated or the recalculated amount applies).")
        missing = [f["label"] for f in r["fills"]] + [u["label"] for u in r["unpriced"]]
        if missing:
            out.append(f"{i}: obtain a formal quotation for the items not included ({', '.join(missing)}).")
        if {"provisional", "escalation"} & set(r["risk_flags"]):
            out.append(f"{i}: ask for the final price to be fixed or capped (provisional sum / price adjustment).")
        if {"deposit", "warranty", "validity", "conditional_programme"} & set(r["risk_flags"]):
            out.append(f"{i}: confirm whether the deposit, warranty, validity or programme conditions can be changed.")
        if r["qty_findings"]:
            out.append(f"{i}: confirm the difference between the quoted quantities and the tender reference quantities.")
        if r["deposit_pct"] is None and not r["deposit_unclear"]:
            out.append(f"{i}: the payment terms do not state a deposit; a person must confirm.")
        if r["partial_exclusions"]:
            out.append(f"{i}: confirm how the parts stated as excluded in item {', '.join(sorted({p['item'] for p in r['partial_exclusions']}))} will be priced.")
        if r["unit_issues"]:
            out.append(f"{i}: confirm the unit and quantity of item {', '.join(u['item'] for u in r['unit_issues'])}.")
    return out or ["No clarification identified; the decision-maker must still check the original documents."]


def checklist(comp: dict) -> list[str]:
    """What the director verifies before signing. The tools never tick a box."""
    def each(fn):
        return "; ".join(x for x in (fn(r) for r in comp["tenders"]) if x) or "none"
    return [
        "Arithmetic differences: " + each(lambda r: f"{r['id']} {len(r['arithmetic_findings'])}" if r["arithmetic_findings"] else ""),
        "Estimated fill-backs: " + each(lambda r: f"{r['id']} +{hk(r['fill_hkd'])} (estimate)" if r["fills"] else ""),
        "Risk clauses: " + each(lambda r: f"{r['id']} {len(r['risk_flags'])}" if r["risk_flags"] else ""),
        "Incomplete items: " + each(lambda r: f"{r['id']} {', '.join(u['label'] for u in r['unpriced'])}" if r["unpriced"] else ""),
        "Quantity differences: " + each(lambda r: f"{r['id']} {len(r['qty_findings'])}" if r["qty_findings"] else ""),
        "Partial exclusions: " + each(lambda r: f"{r['id']} {len(r['partial_exclusions'])}" if r["partial_exclusions"] else ""),
        "Units not converted: " + each(lambda r: f"{r['id']} item {', '.join(u['item'] for u in r['unit_issues'])}" if r["unit_issues"] else ""),
        "Original documents: totals, notes and clauses checked against each tender PDF",
    ]


def to_markdown(comp: dict) -> str:
    L = [f"# Tender comparison table (DRAFT) — {comp['project']}\n",
         "> Produced by deterministic tools. Fill-back amounts are **estimates**. The tools only compare and flag and do not select a bidder; the director decides and signs.\n",
         "## 1. Like-for-like basis\n",
         "| " + " | ".join(SUMMARY_HEAD) + " |",
         "|---|---:|---:|---:|---:|---|---|---|---|---|"]
    L += ["| " + " | ".join(row) + " |" for row in summary_rows(comp)]
    L += ["", f"- Fill-back basis: {comp['benchmark_source']}\n", "## 2. Each tender: findings and evidence\n"]
    for r in comp["tenders"]:
        L.append(f"### {r['label']} — stated {hk(r['stated_total_hkd'])} → like-for-like {like_for_like_text(r)}")
        for title, bullets in tender_sections(r, comp):
            L.append(f"**{title}**")
            L += [f"- {b}" for b in bullets]
        L.append("")
    L.append("## 3. Can the totals be placed in order?\n")
    L += [f"- {x}" for x in comparability_lines(comp)]
    L.append("\n## 4. To clarify (issued by a person)\n")
    L += [f"- {x}" for x in clarifications(comp)]
    L.append("\n---\n**DRAFT — AI drafts, a person checks, the director signs.** This table is not an award decision.")
    return "\n".join(L) + "\n"


# ----------------------------------------------------------------------------
def write_outputs(comp: dict, md_path: Path) -> Path:
    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text(to_markdown(comp), encoding="utf-8")
    js = md_path.parent / "comparison.json"
    js.write_text(json.dumps(comp, ensure_ascii=False, indent=2), encoding="utf-8")
    return js


def main() -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--extracted", default="outputs/tenders_extracted.json")
    ap.add_argument("--config", default="config/scope_benchmarks.json")
    ap.add_argument("--out", default="outputs/tender_comparison.md")
    a = ap.parse_args()

    out = _resolve(a.out)
    assert_not_input(out)
    try:
        data = json.loads(_resolve(a.extracted).read_text(encoding="utf-8"))
        cfg = json.loads(_resolve(a.config).read_text(encoding="utf-8"))
        comp = build_comparison(data, cfg)
    except (OSError, ValueError) as e:
        for stale in (out, out.parent / "comparison.json"):
            stale.unlink(missing_ok=True)
        print(f"COMPARE  BLOCKED — {e}", file=sys.stderr)
        return EXIT_BLOCKED
    js = write_outputs(comp, out)

    print("COMPARE  like-for-like basis (no ranking)")
    for r in comp["tenders"]:
        print(f"  - {r['label'][:28]:<28} stated {hk(r['stated_total_hkd']):>14}  ->  like-for-like {like_for_like_text(r):>14}"
              f"  flags={len(r['risk_flags'])} arithmetic={len(r['arithmetic_findings'])}")
    for p in comp["comparability"]:
        print("  ! " + p["statement"])
    print(f"  -> {rel(out)}\n  -> {rel(js)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
