#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""RENDER — build the OpenDeedigital-styled comparison report (HTML) and print it to PDF.

Deterministic: templating only. One document model feeds both writers, so the
two PDFs carry the same content. Headless Chrome / Edge if present (override
with CHROME_PATH), otherwise reportlab. Force one with
TENDER_PDF_WRITER=chrome|reportlab. No model, no network.

The recommendation draft is checked first (check_recommendation.py); a draft
that fails is not printed — the reasons are printed instead. With no draft
file, a program-generated draft is used and labelled as such.

No bidder is highlighted, ranked or picked. The approval fields stay blank.

Usage:
    python tools/render_comparison_pdf.py \
        --extracted outputs/tenders_extracted.json \
        --recommendation outputs/tender_recommendation.md \
        --out-pdf outputs/tender_comparison_report.pdf
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import html
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import compare_tenders as ct  # noqa: E402
import check_recommendation as cr  # noqa: E402
from extract_tenders import CJK, EXIT_BLOCKED, _resolve, assert_not_input, rel, utf8_console  # noqa: E402

DECIDER = "Director"
APPROVAL_FIELDS = ("Supplier selected", "Approved sum (HK$)", "Signature", "Date")
GATE_TEXT = ("This report is a draft and is not an award decision. The tools only compare and flag; they do not select a bidder. "
             "The decision-maker checks the items below, has a person send any clarification to the bidders, then fills in and "
             "signs personally. The tools leave the fields below blank.")
_WIDE = rf"[{CJK}「」、。]"


def fw(s: str) -> str:
    """Full-width punctuation inside Chinese text quoted from tenders. The report's own English
    punctuation (followed or preceded by a space) and thousands separators are untouched."""
    def wide(ch: str) -> str:
        return chr(ord(ch) + 0xFEE0)

    def pair(m):
        before = m.string[max(0, m.start() - 1):m.start()]
        return wide("(") + m.group(1) + wide(")") if re.search(_WIDE, before) else m.group(0)

    s = re.sub(r"\(([^()]*)\)", pair, str(s))
    return re.sub(rf"(?<={_WIDE})[,:;](?!\s)|[,:;](?={_WIDE})", lambda m: wide(m.group(0)), s)


# ----------------------------------------------------------------------------
# document model
# ----------------------------------------------------------------------------
def recommendation_block(comp: dict, recommendation_md: str | None) -> dict:
    if recommendation_md is None:
        text, origin = cr.fallback(comp), f"{cr.FALLBACK_MARK} fallback draft (no model draft)"
    else:
        text = recommendation_md
        if text.split() == cr.fallback(comp).split():
            origin = f"{cr.FALLBACK_MARK} fallback draft"
        else:
            origin = ("Drafted by the agent (model). The program check is only a backstop and may miss slanted wording: "
                      "a person must read it sentence by sentence and must not treat it as a recommendation")
    problems = cr.check(text, comp)
    if problems:
        return {"ok": False, "origin": "The draft failed the checks and is not printed", "bullets": problems}
    bullets = [l.strip()[2:].replace("**", "") for l in text.splitlines() if l.strip()]
    return {"ok": True, "origin": origin, "bullets": bullets}


def build_model(comp: dict, recommendation_md: str | None) -> dict:
    tenders = comp["tenders"]
    metric_names = ct.SUMMARY_HEAD[1:] + ["Arithmetic differences"]
    columns = [row[1:] + [f"{len(r['arithmetic_findings'])} difference(s)"] for row, r in zip(ct.summary_rows(comp), tenders)]
    tables = []
    for at in range(0, len(tenders), 4):
        group = range(at, min(at + 4, len(tenders)))
        rows = [["Item"] + [tenders[i]["label"] for i in group]]
        rows += [[name] + [columns[i][k] for i in group] for k, name in enumerate(metric_names)]
        tables.append(rows)
    return {
        "title": "Tender Comparison Report",
        "project": comp["project"],
        "mark": "DRAFT · Awaiting approval",
        "meta": f"Generated {dt.date.today():%Y-%m-%d} · by deterministic tools · fill-back amounts are estimates; basis: {comp['benchmark_source']}",
        "tables": tables,
        "comparability": ct.comparability_lines(comp),
        "tenders": [{"title": f"{r['label']} — stated {ct.hk(r['stated_total_hkd'])} → like-for-like {ct.like_for_like_text(r)}",
                     "company": r["company"], "sections": ct.tender_sections(r, comp)} for r in tenders],
        "recommendation": recommendation_block(comp, recommendation_md),
        "clarifications": ct.clarifications(comp),
        "checklist": ct.checklist(comp),
    }


HEADINGS = ("1. Like-for-like basis", "2. Each tender: findings and evidence", "3. Recommendation (first draft)",
            "4. To clarify (issued by a person)", "5. Pre-signature checks and approval")


# ----------------------------------------------------------------------------
# HTML → Chrome
# ----------------------------------------------------------------------------
def esc(s) -> str:
    return html.escape(fw(s))


def ul(items) -> str:
    return "<ul>" + "".join(f"<li>{esc(x)}</li>" for x in items) + "</ul>"


def build_html(model: dict, brand: dict, logo_b64: str | None) -> str:
    P, S, A, D, L = (brand[k] for k in ("primary_color", "secondary_color", "accent_color", "dark_color", "light_color"))
    tables = "".join(
        "<table class='sum'>" + "".join(
            "<tr>" + "".join(f"<{'th' if r == 0 else 'td'}>{esc(c)}</{'th' if r == 0 else 'td'}>" for c in row) + "</tr>"
            for r, row in enumerate(rows)) + "</table>"
        for rows in model["tables"])
    cards = "".join(
        f"<section class='card'><h3>{esc(t['title'])}</h3><p class='muted'>{esc(t['company'])}</p>"
        + "".join(f"<h4>{esc(title)}</h4>{ul(items)}" for title, items in t["sections"]) + "</section>"
        for t in model["tenders"])
    rec = model["recommendation"]
    logo_img = f'<img class="logo" src="data:image/png;base64,{logo_b64}" alt="{esc(brand["name"])}">' if logo_b64 else ""
    approval = "".join(f"<tr><th>{esc(f)}</th><td></td></tr>" for f in APPROVAL_FIELDS)
    check_items = "".join(f"<li>□ {esc(x)}</li>" for x in model["checklist"])
    h = [esc(x) for x in HEADINGS]
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>{esc(model['title'])} — {esc(model['project'])}</title>
<style>
  @page {{ size: A4; margin: 14mm 14mm 16mm; }}
  * {{ box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
  body {{ font-family: {brand['font_stack']}; color: {D}; margin: 0; font-size: 10pt; line-height: 1.45; overflow-wrap: anywhere; }}
  .band {{ background: linear-gradient(90deg, {S} 0%, {P} 100%); color: #fff; padding: 14px 18px; border-radius: 8px; display: flex; justify-content: space-between; align-items: center; }}
  .band h1 {{ margin: 0; font-size: 20pt; }}
  .logo {{ height: 34px; background: #fff; padding: 5px 9px; border-radius: 6px; }}
  .draft {{ display: inline-block; margin-top: 10px; background: {L}; color: {A}; border: 1.5px solid {A}; font-weight: 800; padding: 3px 10px; border-radius: 4px; letter-spacing: .12em; font-size: 9pt; }}
  h2 {{ color: {S}; font-size: 13pt; margin: 16px 0 8px; padding-left: 10px; border-left: 5px solid {P}; break-after: avoid; }}
  h3 {{ margin: 0; font-size: 11.5pt; break-after: avoid; }}
  h4 {{ margin: 8px 0 2px; font-size: 9.5pt; color: {S}; break-after: avoid; }}
  table {{ border-collapse: collapse; width: 100%; font-size: 9pt; margin-bottom: 8px; break-inside: avoid; }}
  .sum {{ table-layout: fixed; }}
  th {{ background: {S}; color: #fff; padding: 5px 7px; text-align: left; border: 1px solid {S}; }}
  td {{ padding: 5px 7px; border: 1px solid #D1D5DB; vertical-align: top; }}
  .card {{ border: 1px solid #D1D5DB; border-top: 4px solid {P}; border-radius: 8px; padding: 8px 12px; margin: 8px 0; break-inside: avoid; }}
  ul {{ margin: 2px 0; padding-left: 16px; }} li {{ margin-bottom: 2px; break-inside: avoid; }}
  .muted {{ color: #6B7280; font-size: 8.5pt; margin: 2px 0; }}
  .rec {{ border: 1px solid {P}; border-radius: 8px; padding: 8px 14px; break-inside: avoid; }}
  .gate {{ border: 1.5px dashed {S}; border-radius: 8px; padding: 10px 14px; break-inside: avoid; }}
  .gate h2 {{ margin-top: 0; }}
  .gate ul {{ list-style: none; padding-left: 0; }}
  .approval th {{ width: 32%; }} .approval td {{ height: 34px; }}
  .foot {{ margin-top: 12px; font-size: 8pt; color: #6B7280; display: flex; justify-content: space-between; border-top: 1px solid #E5E7EB; padding-top: 6px; }}
</style></head><body>
<div class="band"><div><h1>{esc(model['title'])}</h1><div>{esc(model['project'])}</div></div>{logo_img}</div>
<div class="draft">{esc(model['mark'])}</div>
<p class="muted">{esc(model['meta'])}</p>
<h2>{h[0]}</h2>
{tables}
{ul(model['comparability'])}
<h2>{h[1]}</h2>
{cards}
<h2>{h[2]}</h2>
<div class="rec"><b>{esc(rec['origin'])}</b>{ul(rec['bullets'])}</div>
<h2>{h[3]}</h2>
{ul(model['clarifications'])}
<div class="gate">
  <h2>{h[4]}</h2>
  <p><b>{esc("Decision-maker: " + DECIDER)}</b> · Human-IN</p>
  <p>{esc(GATE_TEXT)}</p>
  <ul>{check_items}</ul>
  <table class="approval">{approval}</table>
</div>
<div class="foot"><span>{esc(brand['name'])} · Tender Comparison Agent</span><span>{esc(brand.get('footer', ''))}</span></div>
</body></html>"""


def find_chrome() -> str | None:
    env = os.environ.get("CHROME_PATH")
    if env and Path(env).exists():
        return env
    cands: list[str] = []
    sysname = platform.system()
    if sysname == "Windows":
        for base in (os.environ.get("ProgramFiles", r"C:\Program Files"),
                     os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
                     os.environ.get("LocalAppData", "")):
            cands += [rf"{base}\Google\Chrome\Application\chrome.exe",
                      rf"{base}\Microsoft\Edge\Application\msedge.exe"]
    elif sysname == "Darwin":
        cands += ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                  "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"]
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "msedge"):
        p = shutil.which(name)
        if p:
            cands.append(p)
    return next((c for c in cands if c and Path(c).exists()), None)


def html_to_pdf(html_path: Path, pdf_path: Path) -> bool:
    chrome = find_chrome()
    if not chrome:
        return False
    url = html_path.resolve().as_uri()
    for headless in ("--headless=new", "--headless"):
        with tempfile.TemporaryDirectory(prefix="tca-chrome-", ignore_cleanup_errors=True) as profile:
            cmd = [chrome, headless, "--disable-gpu", "--no-pdf-header-footer", "--disable-background-networking",
                   "--no-first-run", f"--user-data-dir={profile}", f"--print-to-pdf={pdf_path.resolve()}", url]
            try:
                subprocess.run(cmd, capture_output=True, timeout=90)
            except Exception:
                continue
        if pdf_path.exists() and pdf_path.stat().st_size > 1000:
            return True
    return False


# ----------------------------------------------------------------------------
# reportlab
# ----------------------------------------------------------------------------
def _register_font() -> str:
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    from reportlab.pdfbase.ttfonts import TTFont
    windir = Path(os.environ.get("WINDIR", r"C:\Windows"))
    try:  # an installed Traditional Chinese TrueType font is embedded in the file
        pdfmetrics.registerFont(TTFont("TCFont", str(windir / "Fonts" / "msjh.ttc"), subfontIndex=0))
        return "TCFont"
    except Exception:
        pdfmetrics.registerFont(UnicodeCIDFont("MSung-Light"))  # built in, nothing to download
        return "MSung-Light"


def reportlab_pdf(model: dict, brand: dict, logo_path: Path | None, out: Path) -> bool:
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.platypus import CondPageBreak, Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    except Exception:
        return False
    F = _register_font()
    P, S, A, D = (colors.HexColor(brand[k]) for k in ("primary_color", "secondary_color", "accent_color", "dark_color"))
    grey = colors.HexColor("#D1D5DB")

    def style(name, size, color=D, **kw):
        return ParagraphStyle(name, fontName=F, fontSize=size, leading=size * 1.38, textColor=color, wordWrap="CJK", **kw)

    h1, sub = style("h1", 18, colors.white), style("sub", 9.5, colors.white)
    h2 = style("h2", 12.5, S, spaceBefore=10, spaceAfter=4, keepWithNext=1)
    h3 = style("h3", 10.5, D, spaceBefore=8, keepWithNext=1)
    h4 = style("h4", 9.5, S, spaceBefore=5, keepWithNext=1)
    body, cell, head = style("b", 8.8), style("c", 8.3), style("th", 8.3, colors.white)
    bullet = style("bl", 8.8, leftIndent=9, firstLineIndent=-7)
    small = style("s", 8, colors.HexColor("#6B7280"))
    mark = style("d", 10, A)

    def p(text, st=body):
        return Paragraph(html.escape(fw(text), quote=False), st)

    def grid(rows, widths, header_row=False, header_col=False, row_height=None):
        data = [[p(c, head if (header_row and i == 0) or (header_col and j == 0) else cell) for j, c in enumerate(row)]
                for i, row in enumerate(rows)]
        t = Table(data, colWidths=widths, repeatRows=1 if header_row else 0,
                  rowHeights=[row_height] * len(data) if row_height else None)
        ts = [("GRID", (0, 0), (-1, -1), 0.5, grey), ("VALIGN", (0, 0), (-1, -1), "TOP")]
        if header_row:
            ts.append(("BACKGROUND", (0, 0), (-1, 0), S))
        if header_col:
            ts.append(("BACKGROUND", (0, 0), (0, -1), S))
        t.setStyle(TableStyle(ts))
        return t

    width = 182 * mm
    doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=14 * mm,
                            bottomMargin=16 * mm, title=f"{model['title']} — {model['project']}", author=brand["name"])
    logo = ""
    if logo_path and logo_path.exists():
        try:
            logo = Image(str(logo_path), width=40 * mm, height=6.25 * mm)
        except Exception:
            logo = ""
    band = Table([[p(model["title"], h1), logo], [p(model["project"], sub), ""]], colWidths=[134 * mm, 48 * mm])
    band.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), S), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                              ("ALIGN", (1, 0), (1, 0), "CENTER"), ("SPAN", (1, 0), (1, 1)), ("BACKGROUND", (1, 0), (1, 1), colors.white)]))
    story = [band, Spacer(1, 4), p(model["mark"], mark), p(model["meta"], small), p(HEADINGS[0], h2)]
    for rows in model["tables"]:
        n = len(rows[0]) - 1
        story += [grid(rows, [38 * mm] + [(width - 38 * mm) / n] * n, header_row=True), Spacer(1, 4)]
    story += [p("• " + x, bullet) for x in model["comparability"]]
    story.append(p(HEADINGS[1], h2))
    for t in model["tenders"]:
        story += [p(t["title"], h3), p(t["company"], small)]
        for title, items in t["sections"]:
            story.append(p(title, h4))
            story += [p("• " + x, bullet) for x in items]
    rec = model["recommendation"]
    story += [p(HEADINGS[2], h2), p(rec["origin"], h4)] + [p("• " + x, bullet) for x in rec["bullets"]]
    story.append(p(HEADINGS[3], h2))
    story += [p("• " + x, bullet) for x in model["clarifications"]]
    approval = grid([[f, " "] for f in APPROVAL_FIELDS], [55 * mm, width - 55 * mm], header_col=True, row_height=10 * mm)
    gate = [p(HEADINGS[4], h2), p(f"Decision-maker: {DECIDER} · Human-IN", h4), p(GATE_TEXT)]
    gate += [p("□ " + x, bullet) for x in model["checklist"]] + [Spacer(1, 6), approval]
    gate += [Spacer(1, 6), p(f"{brand['name']} · Tender Comparison Agent · {brand.get('footer', '')}", small)]
    story += [CondPageBreak(60 * mm), KeepTogether(gate)]
    doc.build(story)
    return out.exists() and out.stat().st_size > 1000


# ----------------------------------------------------------------------------
def brand_file() -> Path:
    """config/brand.json in the repository, references/brand.json in the copyable skill folder."""
    first = ROOT / "config" / "brand.json"
    return first if first.is_file() else ROOT / "references" / "brand.json"


def render(comp: dict, brand: dict, recommendation_md: str | None, out_html: Path, out_pdf: Path) -> tuple[str | None, dict]:
    """Write the HTML and the PDF. Returns (writer used or None, document model)."""
    model = build_model(comp, recommendation_md)
    logo_path = _resolve(brand.get("logo_path", ""))
    logo_path = logo_path if logo_path.is_file() else None
    logo_b64 = base64.b64encode(logo_path.read_bytes()).decode() if logo_path else None
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(build_html(model, brand, logo_b64), encoding="utf-8")
    out_pdf.unlink(missing_ok=True)  # never leave an earlier report looking current
    force = os.environ.get("TENDER_PDF_WRITER")
    if force != "reportlab" and html_to_pdf(out_html, out_pdf):
        return "chrome", model
    if force != "chrome" and reportlab_pdf(model, brand, logo_path, out_pdf):
        return "reportlab", model
    return None, model


def main() -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--extracted", default="outputs/tenders_extracted.json")
    ap.add_argument("--config", default="config/scope_benchmarks.json")
    ap.add_argument("--brand", default=None)
    ap.add_argument("--recommendation", default="outputs/tender_recommendation.md")
    ap.add_argument("--out-html", default=None)
    ap.add_argument("--out-pdf", default="outputs/tender_comparison_report.pdf")
    a = ap.parse_args()

    out_pdf = _resolve(a.out_pdf)
    out_html = _resolve(a.out_html) if a.out_html else out_pdf.with_suffix(".html")
    assert_not_input(out_pdf)
    assert_not_input(out_html)
    try:
        data = json.loads(_resolve(a.extracted).read_text(encoding="utf-8"))
        cfg = json.loads(_resolve(a.config).read_text(encoding="utf-8"))
        brand = json.loads((_resolve(a.brand) if a.brand else brand_file()).read_text(encoding="utf-8"))
        comp = ct.build_comparison(data, cfg)
    except (OSError, ValueError) as e:
        for stale in (out_pdf, out_html):
            stale.unlink(missing_ok=True)
        print(f"RENDER   BLOCKED — {e}", file=sys.stderr)
        return EXIT_BLOCKED
    rec_path = _resolve(a.recommendation)
    rec_md = rec_path.read_text(encoding="utf-8-sig") if rec_path.is_file() else None

    writer, model = render(comp, brand, rec_md, out_html, out_pdf)
    print(f"RENDER   HTML -> {rel(out_html)}")
    if rec_md is None:
        print("         note: no recommendation file — the report carries the program-generated draft, labelled as such.")
    if not model["recommendation"]["ok"]:
        print("         WARNING: the recommendation draft FAILED its checks and was not printed:")
        for reason in model["recommendation"]["bullets"]:
            print("           - " + reason)
    if not writer:
        print("RENDER   PDF  -> not produced: neither Chrome/Edge nor reportlab is available. The HTML above is complete — "
              "open it and print to PDF. Do not install anything to work around this.")
        return 1
    print(f"RENDER   PDF  -> {rel(out_pdf)}  ({out_pdf.stat().st_size // 1024} KB, A4, via {writer})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
