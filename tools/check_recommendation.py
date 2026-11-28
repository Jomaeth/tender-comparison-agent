#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""CHECK RECOMMENDATION — the limits on the model's draft, enforced in code.

Rules: at most 150 words (each Chinese character or English word counts 1,
numbers do not count); every line a "- " bullet; nothing that picks, ranks or
praises a bidder; a bullet naming a tender must state a finding (a figure, a
note, an item, a clause or a finding term);
every amount, percentage, month, day or week figure must appear in
comparison.json, written in digits; tender ids cited; 2–3 non-empty bullets that
start with 澄清 / Clarify.

The checker is a BACKSTOP, not a guarantee: wording it does not know can still
express a preference. A person reads every model-written note.

Also builds the program-generated fallback draft.

Usage:
    python tools/check_recommendation.py --recommendation outputs/tender_recommendation.md \
        --comparison outputs/comparison.json
exit 0 = passes · 1 = fails · 2 = files unreadable
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from extract_tenders import CJK, _resolve, utf8_console  # noqa: E402
from compare_tenders import hk  # noqa: E402

MAX_WORDS = 150
FALLBACK_MARK = "程式生成"
# innocent words that contain a banned character
INNOCENT = re.compile(r"簽約時|簽約後|應付|更動|統一|like[- ]for[- ]like|lead[- ]times?|windows?\b|significan\w*|approval block|比較|最終|最短|更正|更改|變更|供應|回應|相應|對應|反應|適用|事宜|選料|簽署欄|簽署前", re.I)
BANNED = re.compile(
    # ranking, comparison, praise
    r"最|較|更|優|勝|劣|佳|抵|好|便宜|昂貴|划算|吸引|理想|值得|可取|穩陣|可靠|信賴|放心|滿意|出色|突出|領先|超值|物有所值|性價比|"
    r"首選|第一|之選|排名|名次|[低高平貴少多]過|[低高平貴](?:於)\s*[A-Z](?![A-Za-z])|偏[低高]|冇得|無可比擬|"
    # choosing, advising, awarding
    r"中標|得標|推薦|推荐|委聘|委任|聘用|僱用|授標|決標|批給|批予|批准|通過.{0,4}標|發標|交予|交由|交給|給予.{0,4}合約|承造|承辦予|"
    r"簽約|簽訂|簽\s*[A-Z](?![A-Za-z])|訂立合約|建議|宜|應|考慮|傾向|傾|選|揀|採用|採納|接納|支持|看好|優先|拍板|合適|適合|可行之|"
    r"勝出|入圍|成交|落實由|啱|心水|心儀|屬意|鍾意|喜歡|穩|掂|正選|"
    r"\b(?:recommend\w*|award\w*|appoint\w*|best|better|winner|win\w*|prefer\w*|choose|chosen|choice|select\w*|cheap\w*|lower|lowest|"
    r"higher|highest|less|least|more|most|strong\w*|weak\w*|rank\w*|favou?r\w*|should|consider\w*|approv\w*|ideal|attractive|value|superior|"
    r"inferior|outperform\w*|beat\w*|top|lead\w*|suitab\w*|advis\w*|suggest\w*|propos\w*|accept\w*|proceed\w*|engage\w*|shortlist\w*|"
    r"good|great|solid|safe\w*|pick\w*|likes?|go\s+with|sign\w*|get\s+the|deserv\w*|competitive)\b", re.I)
# what a bullet about a tender must actually be about
ANCHOR = re.compile(
    r"HK\$|\d\s*(?:%|個月|天|日|週|星期)|附註|第\s*[P\d]+\s*項|條款|欄|風險|算術|差異|差距|不完整|估算|補回|所列|可比較|重算|合計|總價|金額|比較表|"
    r"訂金|保修|有效期|工期|施工期|付款|暫定|價格調整|最終價|加價|條件|前提|指示|單位|數量|範圍|報價|包括|缺|核對|基準|"
    r"\b(?:note|item|clause|risk|arithmetic|difference|gap|incomplete|estimate\w*|total|deposit|warranty|validity|programme|provisional|"
    r"escalation|condition\w*|instruction|unit|quantit\w*|scope|quot\w*|includ\w*|exclud\w*|missing|confirm\w*|benchmark|price)\b", re.I)
# a clarification may also be anchored by the question it asks
ASKING = re.compile(r"能否|可否|是否|原因|安排|詳情|如何|\\bwhether\\b|\\bwhy\\b|\\bhow\\b", re.I)
CN_FIGURE = re.compile(r"[零〇一二兩三四五六七八九十百千萬億半]+\s*(?:成|萬|億|個月|天|日(?!常)|個?星期|週|年|元|蚊|巴仙)|百分之|"
                       r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty|sixty|"
                       r"seventy|eighty|ninety|hundred|thousand|million|half)(?:[- ](?:one|two|three|four|five|six|seven|eight|nine|"
                       r"hundred|thousand|million|a))*[- ]+(?:per\s?cent|percent|months?|days?|weeks?|years?|dollars?|thousand|million)\b", re.I)
NUM = r"\d+(?:,\d{3})*(?:\.\d+)?"
CLARIFY = re.compile(r"^- [^::]{0,6}?(?:澄清|[Cc]larif\w*)\s*[::]?\s*(.*)$")


def squeeze(text: str) -> str:
    """Remove what hides a word from matching: zero-width characters, markup, spaces between ideographs."""
    t = "".join(c for c in unicodedata.normalize("NFKC", text) if unicodedata.category(c) not in ("Cf", "Mn"))
    return re.sub(rf"(?<=[{CJK}])[\s*_~`|.·・\-]+(?=[{CJK}])", "", t)


def count_words(text: str) -> int:
    t = unicodedata.normalize("NFKC", text)
    t = re.sub(rf"(?:HK)?\$\s*{NUM}|{NUM}%?", " ", t)
    return len(re.findall(rf"[{CJK}]", t)) + len(re.findall(r"[A-Za-z]+(?:['’-][A-Za-z]+)*", t))


def _val(s: str) -> float:
    return float(s.replace(",", ""))


def allowed_figures(comp: dict) -> dict[str, set[float]]:
    allowed: dict[str, set[float]] = {k: set() for k in ("money", "pct", "months", "days", "weeks")}

    def from_text(s: str):
        s = unicodedata.normalize("NFKC", s)
        for m in re.finditer(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?", s):
            allowed["money"].add(_val(m.group(0)))
        for key, unit in (("pct", "%"), ("months", r"\s*個月"), ("days", r"\s*(?:天|日)"), ("weeks", r"\s*(?:個?星期|週|周)")):
            for m in re.finditer(rf"({NUM}){unit}", s):
                allowed[key].add(_val(m.group(1)))

    def walk(node, key=""):
        if isinstance(node, dict):
            for k, v in node.items():
                walk(v, k)
        elif isinstance(node, list):
            for v in node:
                walk(v, key)
        elif isinstance(node, str):
            from_text(node)
        elif isinstance(node, (int, float)) and not isinstance(node, bool):
            if key.endswith("_hkd") or key in ("stated", "expected", "rate_per_base"):
                allowed["money"].add(float(node))
            elif key in ("deposit_pct", "deposit_pct_max"):
                allowed["pct"].add(float(node))
            elif key in ("warranty_months", "warranty_months_min"):
                allowed["months"].add(float(node))
            elif key in ("validity_days", "validity_days_min"):
                allowed["days"].add(float(node))
            elif key == "duration_weeks":
                allowed["weeks"].add(float(node))

    walk(comp)
    return allowed


def cited_figures(text: str) -> list[tuple[str, float, str]]:
    t = unicodedata.normalize("NFKC", text)
    out, taken = [], []

    def grab(kind, pattern, scale=lambda m: 1):
        for m in re.finditer(pattern, t):
            if any(a < m.end() and m.start() < b for a, b in taken):
                continue
            taken.append(m.span())
            out.append((kind, _val(m.group(1)) * scale(m), m.group(0)))

    mult = {"萬": 10_000, "百萬": 1_000_000, "億": 100_000_000, "k": 1_000, "K": 1_000, "m": 1_000_000, "M": 1_000_000, None: 1}
    grab("money", rf"(?:HKD?\s*\$?|\$)\s*({NUM})\s*(百萬|萬|億|[kKmM]\b)?", lambda m: mult[m.group(2)])
    grab("money", rf"({NUM})\s*(百萬|萬|億)", lambda m: mult[m.group(2)])
    grab("pct", rf"({NUM})\s*(?:%|巴仙|個百分點|per\s?cent\b|percent\b|pct\b)")
    grab("months", rf"({NUM})\s*(?:個月|[- ]?months?\b)")
    grab("days", rf"({NUM})\s*(?:天|日|[- ]?days?\b)")
    grab("weeks", rf"({NUM})\s*(?:個?星期|週|周|[- ]?weeks?\b)")
    grab("money", rf"({NUM})\s*(?:元|蚊)")
    grab("money", r"(?<![\w.,\-])(\d{1,3}(?:,\d{3})+|\d{4,}(?!\s*年))(?![\w,])")
    return out


def check(text: str, comp: dict) -> list[str]:
    """Return the list of problems; empty means the draft passes."""
    problems = []
    text = "".join(c for c in unicodedata.normalize("NFKC", text) if unicodedata.category(c) != "Cf")
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if not lines:
        return ["草稿是空白"]
    words = count_words(text)
    if words > MAX_WORDS:
        problems.append(f"超過 {MAX_WORDS} 字(現為 {words} 字)")
    if any(not l.startswith("- ") for l in lines):
        problems.append("每一行必須是「- 」項目符號(不可有標題或段落)")
    plain = INNOCENT.sub("＿", "\n".join(squeeze(l) for l in lines))
    banned = sorted({m.group(0) for m in BANNED.finditer(plain)})
    if banned:
        problems.append("含有評價、排名、指定或建議投標者的字句:" + "、".join(banned))
    ids = [r["id"] for r in comp["tenders"]]

    def names(line):
        return [i for i in ids if re.search(rf"(?<![A-Za-z0-9]){re.escape(i)}(?![A-Za-z0-9])", line)]

    # report line numbers only: a rejected draft's wording is never echoed into the report
    bare = [str(n) for n, l in enumerate(lines, 1)
            if names(l) and not ANCHOR.search(squeeze(l)) and not (CLARIFY.match(l) and ASKING.search(squeeze(l)))]
    if bare:
        problems.append(f"第 {'、'.join(bare)} 行提及標書但沒有述明任何發現(金額、附註、項目、條款等)")
    cn = sorted({m.group(0) for m in CN_FIGURE.finditer(plain)})
    if cn:
        problems.append("數字須用阿拉伯數字書寫,以便核對:" + "、".join(cn))
    allowed = allowed_figures(comp)
    bad = [raw for kind, value, raw in cited_figures(text) if not any(abs(value - a) < 0.005 for a in allowed[kind])]
    if bad:
        problems.append("以下數字不在比較結果內:" + "、".join(bad))
    if not names(text):
        problems.append("沒有引用任何標書代號(" + "、".join(ids) + ")")
    asks = [m for m in (CLARIFY.match(l) for l in lines) if m]
    full = [m for m in asks if len(re.findall(rf"[{CJK}]|[A-Za-z]{{3,}}", m.group(1))) >= 4]
    if not 2 <= len(full) <= 3 or len(full) != len(asks):
        problems.append(f"須有 2–3 項以「- 澄清:」開首並寫明內容的澄清事項(現有 {len(full)} 項有內容)")
    return problems


def fallback(comp: dict) -> str:
    """A draft written by the program from comparison.json — for when the model is unavailable."""
    head = [f"- 【{FALLBACK_MARK}】後備草稿,非模型撰寫。"]
    money, notes = [], []
    for r in comp["tenders"]:
        marks = (["含估算"] if r["fill_hkd"] else []) + ([] if r["like_for_like_complete"] else ["不完整"])
        tail = f",可比較 {hk(r['like_for_like_hkd'])}" + (f"({'、'.join(marks)})" if marks else "")
        money.append(f"- {r['id']}:所列 {hk(r['stated_total_hkd'])}{tail}。")
        bits = []
        if r["risk_flags"]:
            bits.append(f"風險 {len(r['risk_flags'])} 項({cite(r)})")
        if r["arithmetic_findings"]:
            bits.append(f"算術差異 {len(r['arithmetic_findings'])} 項")
        if bits:
            notes.append(f"- {r['id']}:{';'.join(bits)}。")
    close = ["- 部分差距在估算幅度內,不能分高低。"] if comp["comparability"] else []

    def ids(pred):
        return "、".join(r["id"] for r in comp["tenders"] if pred(r))

    topics = []
    for who, what in (
        (ids(lambda r: "embedded_instruction" in r["risk_flags"]), "標書內夾 AI 指示的原因"),
        (ids(lambda r: r["arithmetic_findings"]), "算術差異"),
        (ids(lambda r: r["fills"] or r["unpriced"] or r["partial_exclusions"]), "未包括範圍的報價"),
        (ids(lambda r: {"provisional", "escalation"} & set(r["risk_flags"])), "能否鎖定最終價"),
        (ids(lambda r: {"deposit", "warranty", "validity", "conditional_programme"} & set(r["risk_flags"])), "付款、保修、有效期或工期條件"),
        (ids(lambda r: r["qty_findings"] or r["unit_issues"]), "數量及單位"),
    ):
        if who:
            topics.append(f"{who} {what}")
    everyone = "、".join(r["id"] for r in comp["tenders"])
    for generic in (f"各標書({everyone})的範圍是否齊全", "各標書的有效期能否配合審批時間"):
        if len(topics) < 2:
            topics.append(generic)
    # never drop a topic: share them among at most three bullets
    size = -(-len(topics) // 3)
    asks = [f"- 澄清:{';'.join(topics[i:i + size])}。" for i in range(0, len(topics), size)]
    if len(asks) < 2:
        asks.append("- 澄清:各標書的有效期能否配合審批時間。")
    for keep_notes in range(len(notes), -1, -1):
        text = "\n".join(head + money + notes[:keep_notes] + close + asks) + "\n"
        if count_words(text) <= MAX_WORDS:
            return text
    # very many tenders: point to the table rather than break the limit
    return "\n".join(head + [f"- 各標書({everyone})金額及風險見比較表。"] + close + asks) + "\n"


def cite(r: dict) -> str:
    """Every source of every flag: notes, clauses and items."""
    seen = [e["source"] for d in r["risk_details"] for e in d["evidence"]]
    note_nos = sorted({s.split()[1] for s in seen if s.startswith("附註 ")})
    clauses = sorted({s[3:-1] for s in seen if s.startswith("條款「")})
    items = sorted({s.split()[1] for s in seen if s.startswith("第 ")})
    parts = []
    if note_nos:
        parts.append("附註 " + "、".join(note_nos))
    if clauses:
        parts.append("、".join(clauses) + "欄")
    if items:
        parts.append("第 " + "、".join(items) + " 項")
    if "標書內文" in seen:
        parts.append("內文")
    return ";".join(parts)


def main() -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--recommendation", default="outputs/tender_recommendation.md")
    ap.add_argument("--comparison", default="outputs/comparison.json")
    a = ap.parse_args()
    try:
        text = _resolve(a.recommendation).read_text(encoding="utf-8-sig")
        comp = json.loads(_resolve(a.comparison).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"RECOMMENDATION  cannot read: {e}", file=sys.stderr)
        return 2
    problems = check(text, comp)
    if problems:
        print("RECOMMENDATION  FAIL")
        for p in problems:
            print("  - " + p)
        return 1
    print(f"RECOMMENDATION  PASS ({count_words(text)} words)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
