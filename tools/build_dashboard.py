#!/usr/bin/env python3
"""Render a standalone, offline dashboard from deterministic comparison data."""
import argparse
import base64
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def safe_json(data):
    return json.dumps(data, ensure_ascii=False).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')

def build(data_path, input_dir, output):
    data = json.loads(Path(data_path).read_text())
    docs = {}
    for t in data['tenders']:
        pdf = Path(input_dir) / t['file']
        docs[t['label'].split(' · ')[0]] = 'data:application/pdf;base64,' + base64.b64encode(pdf.read_bytes()).decode()
    source = ROOT / 'dashboard'
    html = (source/'index.html').read_text()
    # Insert untrusted evidence last, so template token text in a tender cannot change the template.
    replacements = {'/*__TOKENS__*/': (ROOT/'brand_assets/odd-tokens.css').read_text(),
                    '/*__STYLE__*/': (source/'style.css').read_text(), '/*__SCRIPT__*/': (source/'app.js').read_text(),
                    '__LOGO__': 'data:image/png;base64,'+base64.b64encode((ROOT/'brand_assets/ODD Logo.png').read_bytes()).decode()}
    for key, value in replacements.items():
        html = html.replace(key, value)
    html = html.replace('__DOCUMENTS__', safe_json(docs)).replace('__DATA__', safe_json(data))
    Path(output).write_text(html, encoding='utf-8')
    print(f'DASHBOARD -> {output} (offline; sources embedded)')

if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--data',required=True);p.add_argument('--input',required=True);p.add_argument('--out',required=True);a=p.parse_args();build(a.data,a.input,a.out)
