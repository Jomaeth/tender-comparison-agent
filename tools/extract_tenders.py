#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""EXTRACT — read every tender PDF in a folder and write structured JSON.

Deterministic: a strict grammar over the PDF text layer. No model, no network,
nothing to install — whichever reader is already present is used:
PyMuPDF (fitz), pypdf, pdfminer.six, `pdftotext -raw`.
Force one with TENDER_PDF_BACKEND=fitz|pypdf|pdfminer|pdftotext.

FAIL CLOSED. A reader's result is accepted only when every line of the price
table belongs to a numbered row, the numbering is unbroken, the total sits on
its label and each key term is found inside its own cell. When no reader passes,
or two accepted readers disagree on any figure, the run stops with exit code 2
and no figures are written.

Usage:
    python tools/extract_tenders.py --input input/tenders --out outputs/tenders_extracted.json
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXIT_BLOCKED = 2
CJK = r"㐀-鿿"  # CJK ideograph range: the input tenders are Chinese


class Unreliable(Exception):
    """This text layer cannot be turned into figures with confidence."""


# ----------------------------------------------------------------------------
# text layer — one function per reader
# ----------------------------------------------------------------------------
def normalise(line: str) -> str:
    """NFKC folds Kangxi-radical glyph variants and full-width punctuation that
    some readers emit. Letter-spaced headings (one ideograph, space, one ideograph, ...) are closed up;
    a single space between words is kept, because it separates table cells."""
    s = unicodedata.normalize("NFKC", line)
    s = re.sub(rf"(?<![{CJK}])(?:[{CJK}] ){{2,}}[{CJK}](?![{CJK}])", lambda m: m.group(0).replace(" ", ""), s)
    return re.sub(r"\s+", " ", s).strip()


def to_lines(text: str) -> list[str]:
    return [x for x in (normalise(l) for l in text.splitlines()) if x]


def _read_fitz(pdf: Path) -> str:
    import fitz  # PyMuPDF
    with fitz.open(pdf) as doc:
        return "\n".join(p.get_text() for p in doc)


def _read_pypdf(pdf: Path) -> str:
    from pypdf import PdfReader
    return "\n".join((pg.extract_text() or "") for pg in PdfReader(str(pdf)).pages)


def _read_pdfminer(pdf: Path) -> str:
    from pdfminer.high_level import extract_text
    from pdfminer.layout import LAParams
    logging.getLogger("pdfminer").setLevel(logging.ERROR)
    return extract_text(str(pdf), laparams=LAParams(boxes_flow=None))


def _read_pdftotext(pdf: Path) -> str:
    exe = shutil.which("pdftotext")
    if not exe:
        raise ImportError("pdftotext not on PATH")
    # -raw keeps content-stream (row) order; -layout mispairs columns on these files.
    r = subprocess.run([exe, "-raw", "-enc", "UTF-8", str(pdf), "-"], capture_output=True, timeout=60, check=True)
    return r.stdout.decode("utf-8", errors="replace")


BACKENDS = [("fitz", _read_fitz), ("pypdf", _read_pypdf), ("pdfminer", _read_pdfminer), ("pdftotext", _read_pdftotext)]


def available_backends() -> list[str]:
    out = []
    for name, mod in (("fitz", "fitz"), ("pypdf", "pypdf"), ("pdfminer", "pdfminer")):
        try:
            __import__(mod)
            out.append(name)
        except Exception:
            pass
    if shutil.which("pdftotext"):
        out.append("pdftotext")
    return out


# ----------------------------------------------------------------------------
# grammar
# The labels and patterns below match Chinese tender text and must stay in Chinese.
# ----------------------------------------------------------------------------
TOTAL_LABEL = re.compile(r"^(?:投標總價|總價)\s*(?:\([^)]*\)\s*)*(?:HK\$)?\s*[::]?\s*(.*)$")
GROUPED = r"\d{1,3}(?:,\d{3})+"
NUMBER = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
ROW3 = re.compile(rf"^(.*\D.*?)\s+({GROUPED})$")
ROW6 = re.compile(rf"^(.+?)\s+(\S{{1,6}})\s+({NUMBER})\s+({NUMBER})\s+({NUMBER})$")
ITEM_START = re.compile(r"^(P?)(\d{1,2})(?:\s+(.*))?$")

CELL_LABELS = {
    "duration": ("施工期",),
    "payment": ("付款條款", "付款辦法"),
    "warranty": ("保修期", "保修承諾", "保修"),
    "validity": ("標書有效期", "報價有效期", "有效期"),
}
OTHER_LABELS = ("保固金", "保險")
SECTION = re.compile(r"^(?:[一二三四五六七八九十]+、|附註|[A-Z]{3,}(?:\s|$)|此致|祝|承董事會|_{3,})")
NOTE_START = re.compile(r"^(\d{1,2})\s*[.、](?!\d)\s*(.*)$")
PAREN_NOTE = re.compile(r"^\((\d{1,2})\)\s*(.*)$")


def _int(s: str) -> int:
    return int(Decimal(s.replace(",", "")).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _dec(s: str):
    d = Decimal(s.replace(",", ""))
    return int(d) if d == d.to_integral_value() else float(d)


def join_cell(parts: list[str]) -> str:
    """Join wrapped lines; keep a space only between two Latin/number runs."""
    out = ""
    for p in parts:
        if out and re.match(r"[A-Za-z0-9]", p) and re.search(r"[A-Za-z0-9,%]$", out):
            out += " "
        out += p
    return normalise(out)


def find_total(lines: list[str]) -> tuple[int, int, int]:
    """(index of the label line, total, index of the first line after the total)."""
    for i, l in enumerate(lines):
        m = TOTAL_LABEL.match(l)
        if not m:
            continue
        rest, after = m.group(1).strip(), i + 1
        if not rest and i + 1 < len(lines):
            rest, after = lines[i + 1], i + 2
        if re.fullmatch(GROUPED, rest):
            return i, _int(rest), after
    raise Unreliable('could not find the total label "投標總價" / "總價" with its amount (same line or the next line)')


def parse_items(lines: list[str], end: int) -> list[dict]:
    """Strict state machine over the price table lines[?:end]."""
    head = None
    start = None
    for i in range(end):
        m = ITEM_START.match(lines[i])
        if m and int(m.group(2)) == 1 and any(("HK$" in x or "金額" in x) for x in lines[max(0, i - 8):i]):
            start, head = i, " ".join(lines[max(0, i - 8):i])
            break
    if start is None:
        raise Unreliable("could not find the price table (item 1 after the table header)")
    six = all(k in head for k in ("單位", "數量", "單價"))
    prefix = ITEM_START.match(lines[start]).group(1)
    row_re = ROW6 if six else ROW3

    items, i, n = [], start, 1
    while i < end:
        m = ITEM_START.match(lines[i])
        if not m or m.group(1) != prefix or int(m.group(2)) != n:
            raise Unreliable(f'the price table has content that belongs to no item: "{lines[i][:30]}" (expected item {prefix}{n})')
        no, buf = f"{prefix}{n}", (m.group(3) or "")
        i += 1
        while True:
            hit = row_re.match(buf)
            if hit and not (six and not re.search(r"[^\d.,]", hit.group(2))):
                break
            nxt = ITEM_START.match(lines[i]) if i < end else None
            # A bare number can be a quantity cell; a following item has the next number *and* is not one.
            next_item = nxt and nxt.group(1) == prefix and int(nxt.group(2)) == n + 1 and (nxt.group(3) or not six)
            if i >= end or next_item or len(buf) > 300:
                raise Unreliable(f"item {no} is incomplete: its description and amount cannot be paired")
            buf = f"{buf} {lines[i]}".strip()
            i += 1
        desc = re.sub(rf"(?<=[{CJK}])\s+(?=[{CJK}])", "", join_cell([hit.group(1)]))  # wrapped cell
        if re.match(rf"^{GROUPED}(\s|$)", desc):
            raise Unreliable(f"item {no}: description and amount are out of order")
        if six:
            items.append({"no": no, "desc": desc, "unit": hit.group(2), "qty": _dec(hit.group(3)),
                          "rate_hkd": _dec(hit.group(4)), "amount_hkd": _int(hit.group(5))})
        else:
            items.append({"no": no, "desc": desc, "unit": None, "qty": None, "rate_hkd": None,
                          "amount_hkd": _int(hit.group(2))})
        n += 1
    if not items:
        raise Unreliable("no price items could be extracted")
    if six:
        bad = sum(1 for it in items if abs(line_value(it) - it["amount_hkd"]) >= 1)
        if bad * 2 > len(items):
            raise Unreliable("in more than half of the items quantity × rate does not match the amount; columns are probably misaligned")
    return items


def line_value(item: dict) -> int:
    """qty × rate rounded to the dollar; the stated amount when either is absent."""
    if item.get("qty") is None or item.get("rate_hkd") is None:
        return item["amount_hkd"]
    return int((Decimal(str(item["qty"])) * Decimal(str(item["rate_hkd"]))).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _label_of(line: str) -> str | None:
    for labels in list(CELL_LABELS.values()) + [OTHER_LABELS]:
        for lab in labels:
            if line == lab or line.startswith(lab):
                return lab
    return None


def parse_cells(lines: list[str], begin: int) -> dict:
    """{key: {label, text}} for each term cell after the price table."""
    cells, i, n = {}, begin, len(lines)
    while i < n:
        if NOTE_START.match(lines[i]):
            break
        lab = _label_of(lines[i])
        key = next((k for k, labs in CELL_LABELS.items() if lab in labs), None) if lab else None
        if not key or key in cells:
            i += 1
            continue
        parts = [lines[i][len(lab):].lstrip(" ::")]
        j = i + 1
        while j < n and j <= i + 6 and not _label_of(lines[j]) and not SECTION.match(lines[j]) and not NOTE_START.match(lines[j]):
            parts.append(lines[j])
            j += 1
        cells[key] = {"label": lab, "text": join_cell([p for p in parts if p])}
        i = j
    return cells


def parse_notes(lines: list[str], begin: int) -> list[dict]:
    """Every line numbered "n." or "(n)" starts a note; the numbering need not be tidy."""
    notes, i, n, seen = [], begin, len(lines), set()
    while i < n:
        m = NOTE_START.match(lines[i]) or PAREN_NOTE.match(lines[i])
        if not m:
            i += 1
            continue
        parts, j = [m.group(2)], i + 1
        while j < n and not (NOTE_START.match(lines[j]) or PAREN_NOTE.match(lines[j]) or SECTION.match(lines[j])
                             or parts[-1].rstrip(" )").endswith("。")):
            parts.append(lines[j])
            j += 1
        no = int(m.group(1))
        label = f"{no}" if no not in seen else f"{no} (duplicate number)"
        seen.add(no)
        notes.append({"no": label, "text": join_cell(parts)})
        i = j
    return notes


# ----------------------------------------------------------------------------
# terms: read the figure, or say a person must (Chinese wording and numerals as written in tenders)
# ----------------------------------------------------------------------------
CN_DIGIT = {"一": 1, "二": 2, "兩": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
DEPOSIT_WORD = r"訂金|定金|按金|首期|預付|訂洋|deposit|簽約(?:時|後)?(?:支付|繳付|付)|開工前(?:支付|繳付|付)"
NO_DEPOSIT = re.compile(r"(?i:no\s+deposit)|(?:訂金|定金|按金)\s*[::]\s*(?:無|零)|(?:毋須|無須|無需|不需|不設|不收取?|免收|免|不用|沒有)\s*(?:支付|繳付)?\s*(?:任何)?\s*(?:訂\s*金|定金|按金|預付款?|首期款?)")


def _percentages(text: str) -> list[int]:
    out = [int(m.group(1)) for m in re.finditer(r"(\d{1,3})\s*(?:%|巴仙)", text)]
    out += [CN_DIGIT[m.group(1)] * 10 + (5 if m.group(2) else 0) for m in re.finditer(r"([一二兩三四五六七八九])成(半)?", text)]
    out += [int(m.group(1)) for m in re.finditer(r"百分之\s*(\d{1,3})", text)]
    return out


def read_deposit(payment: str) -> tuple[int | None, bool]:
    """(percentage or None, True when a person must read the clause)."""
    values, worded = [], False
    for clause in re.split(r"[,,;;。]", payment):
        rest = NO_DEPOSIT.sub("", clause)
        if re.search(DEPOSIT_WORD, rest, re.I):
            found = _percentages(rest)
            values += found
            worded = worded or not found
    if values and not worded:
        return max(values), False
    if worded:
        return (max(values) if values else None), True
    if NO_DEPOSIT.search(payment):
        return 0, False
    return None, False  # nothing said: shown as 'Not stated; a person must confirm', not counted as a risk


RESPONSE = re.compile(r"接獲|接到|收到|通知|到場|到達|回應|響應|報修")


def read_warranty(text: str) -> tuple[float | None, bool, bool]:
    """(months or None, several periods given, a person must read the cell).

    Response times are not periods of warranty. Where months or years are stated,
    a figure in days does not replace them; it marks the cell for a person."""
    long, days, responses = [], [], 0
    for clause in re.split(r"[,,;;。]", text):
        for m in re.finditer(r"(\d+)\s*(個月|年|天|日)", clause):
            v, unit = int(m.group(1)), m.group(2)
            if RESPONSE.search(clause):
                responses += 1
            elif unit in ("個月", "年"):
                long.append(v if unit == "個月" else v * 12)
            else:
                days.append(round(v / 30, 1))
    if long:
        return min(long), len(set(long)) > 1, bool(days) and min(days) < min(long)
    if days:
        return min(days), len(set(days)) > 1, False
    if responses:
        return None, False, True
    raise Unreliable('no value readable in the "保修" (warranty) cell')


def read_validity(text: str) -> tuple[int, bool]:
    """Days; prefer the figure in the clause that speaks of validity."""
    def days(s):
        return [int(m.group(1)) for m in re.finditer(r"(\d+)\s*(?:天|日)", s)]

    everything = days(text)
    if not everything:
        raise Unreliable('no value readable in the "有效期" (validity) cell')
    if len(set(everything)) == 1:
        return everything[0], False
    near = [v for clause in re.split(r"[,,;;。]", text) if "有效" in clause for v in days(clause)]
    if len(set(near)) == 1:
        return near[0], False
    return min(everything), True


def parse_terms(cells: dict) -> dict:
    missing = [f"{k} ({CELL_LABELS[k][0]})" for k in CELL_LABELS if k not in cells]
    if missing:
        raise Unreliable("term cells not found: " + ", ".join(missing))
    pay = cells["payment"]["text"]
    if not pay:
        raise Unreliable('the "付款條款" (payment terms) cell is empty')
    weeks = re.search(r"(\d+)\s*個?\s*(?:星期|週|周)", cells["duration"]["text"])
    if not weeks:
        raise Unreliable('no value readable in the "施工期" (programme) cell')
    deposit, deposit_unclear = read_deposit(pay)
    months, warranty_mixed, warranty_unclear = read_warranty(cells["warranty"]["text"])
    validity, validity_unclear = read_validity(cells["validity"]["text"])
    return {"duration_weeks": int(weeks.group(1)), "deposit_pct": deposit, "payment_terms": pay,
            "warranty_months": months, "validity_days": validity, "deposit_unclear": deposit_unclear,
            "warranty_mixed": warranty_mixed, "warranty_unclear": warranty_unclear, "validity_unclear": validity_unclear}


def parse_lines(lines: list[str], stem: str) -> dict:
    """Parse one tender from normalised text lines. Raises Unreliable."""
    if not lines:
        raise Unreliable("no readable text layer (possibly a scanned image)")
    total_at, total, after = find_total(lines)
    items = parse_items(lines, total_at)
    table_at = next(i for i in range(total_at) if (ITEM_START.match(lines[i]) and any(
        ("HK$" in x or "金額" in x) for x in lines[max(0, i - 8):i]) and int(ITEM_START.match(lines[i]).group(2)) == 1))
    cells = parse_cells(lines, after)
    terms = parse_terms(cells)
    notes = parse_notes(lines, after)
    m = re.match(r"Tender_([A-Za-z0-9]+)_(.+)$", stem)
    flat = " ".join(lines)
    date = re.search(r"日期\s*[::]\s*(\d{1,2}/\d{1,2}/\d{4}|\d{4}\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日)", flat)
    return {
        "id": m.group(1) if m else None,
        "label": f"{m.group(1)} · {m.group(2)}" if m else stem,
        "company": lines[0],
        "date": date.group(1) if date else None,
        "total_hkd": total,
        "total_source": "stated",
        "line_items": items,
        "line_items_sum_hkd": sum(it["amount_hkd"] for it in items),
        **terms,
        "term_cells": cells,
        "notes": [f"{x['no']}. {x['text']}" for x in notes],
        "text_lines": lines,
        "outside_table": lines[:table_at] + lines[after:],
    }


def signature(t: dict) -> tuple:
    """The figures two readers must agree on."""
    return (t["total_hkd"], t["duration_weeks"], t["deposit_pct"], t["warranty_months"], t["validity_days"], len(t["notes"]),
            tuple((i["no"], i["amount_hkd"], i["unit"], i["qty"], i["rate_hkd"]) for i in t["line_items"]))


def parse_tender(pdf: Path) -> dict:
    forced = os.environ.get("TENDER_PDF_BACKEND")
    chain = [b for b in BACKENDS if not forced or b[0] == forced]
    if not chain:
        raise Unreliable(f"unknown reader: {forced}")
    accepted, reasons = [], []
    for name, fn in chain:
        try:
            lines = to_lines(fn(pdf))
        except ImportError:
            reasons.append(f"{name}: not installed")
            continue
        except Exception as e:  # unreadable file for this reader
            reasons.append(f"{name}: read failed ({e.__class__.__name__})")
            continue
        try:
            t = parse_lines(lines, pdf.stem)
        except Unreliable as e:
            reasons.append(f"{name}: {e}")
            continue
        t["pdf_reader"] = name
        accepted.append(t)
    if not accepted:
        raise Unreliable("; ".join(reasons) or "no PDF reader available")
    first = accepted[0]
    for other in accepted[1:]:
        if signature(other) != signature(first):
            raise Unreliable(f"two readers give different figures ({first['pdf_reader']} and {other['pdf_reader']}); a person must check")
    first["file"] = pdf.name
    first["readers_agreed"] = [t["pdf_reader"] for t in accepted]
    return first


def extract_folder(folder: Path) -> dict:
    """{"status": "ok", "tenders": [...]} or {"status": "blocked", "reasons": [...]}."""
    pdfs = sorted(folder.glob("*.pdf"))
    if not pdfs:
        return {"status": "blocked", "source_folder": rel(folder), "reasons": [f"no PDF in {rel(folder)}"], "tenders": []}
    tenders, reasons = [], []
    for p in pdfs:
        try:
            tenders.append(parse_tender(p))
        except Unreliable as e:
            reasons.append(f"{p.name}: {e}")
    used = {t["id"] for t in tenders if t["id"]}
    spare = (c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if c not in used)
    for t in tenders:
        t["id"] = t["id"] or next(spare)
    ids = [t["id"] for t in tenders]
    if len(ids) != len(set(ids)):
        reasons.append("two tenders use the same id: " + ", ".join(ids))
    if reasons:
        return {"status": "blocked", "source_folder": rel(folder), "reasons": reasons, "tenders": []}
    return {"status": "ok", "source_folder": rel(folder), "tenders": tenders}


# ----------------------------------------------------------------------------
def _resolve(p: str) -> Path:
    """Relative paths: the current folder first, then the folder that holds the tools."""
    path = Path(p)
    if path.is_absolute():
        return path
    if (Path.cwd() / path).exists() or not (ROOT / path).exists():
        return Path.cwd() / path
    return ROOT / path


def rel(path) -> str:
    """A path safe to write into outputs: relative to the repo or the current folder, never absolute."""
    resolved = Path(path).resolve()
    for base in (ROOT.resolve(), Path.cwd().resolve()):
        try:
            return resolved.relative_to(base).as_posix() or "."
        except ValueError:
            continue
    return resolved.name


TENDER_FILE = re.compile(r"^Tender_[A-Za-z0-9]+_.+\.pdf$")


def assert_not_input(path: Path, tender_folder: Path | None = None) -> None:
    """Tools never write inside input/, the tender folder given, or any folder holding tender PDFs."""
    r = path.resolve()
    banned = [(ROOT / "input").resolve()] + ([tender_folder.resolve()] if tender_folder else [])
    # case-sensitive on purpose: Windows globbing would also match our own tender_comparison_report.pdf
    holder = next((p for p in [r, *r.parents][:3] if p.is_dir() and any(TENDER_FILE.match(f.name) for f in p.iterdir())), None)
    if holder or any(r == b or b in r.parents for b in banned):
        sys.exit(f"refused: {rel(path)} is inside a tender folder (read-only)")


def utf8_console() -> None:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def main() -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", default="input/tenders", help="folder containing tender PDFs")
    ap.add_argument("--out", default="outputs/tenders_extracted.json")
    a = ap.parse_args()

    folder, out = _resolve(a.input), _resolve(a.out)
    assert_not_input(out, folder)
    data = extract_folder(folder)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    if data["status"] != "ok":
        for stale in ("comparison.json", "tender_comparison.md", "tender_comparison_report.html", "tender_comparison_report.pdf"):
            (out.parent / stale).unlink(missing_ok=True)  # an earlier run must not look current
        print("EXTRACT  BLOCKED — extraction is not reliable; no comparison figures are produced:", file=sys.stderr)
        for r in data["reasons"]:
            print("  - " + r, file=sys.stderr)
        return EXIT_BLOCKED
    print(f"EXTRACT  {len(data['tenders'])} tender(s) from {rel(folder)}")
    for t in data["tenders"]:
        chk = "OK" if t["total_hkd"] == t["line_items_sum_hkd"] else "line items do not add up to the total (listed as an arithmetic finding)"
        print(f"  - {t['label']:<18} total HK${t['total_hkd']:,}  items={len(t['line_items'])} sum={t['line_items_sum_hkd']:,} [{chk}]"
              f"  notes={len(t['notes'])}  reader={'/'.join(t['readers_agreed'])}")
    print(f"  -> {rel(out)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
