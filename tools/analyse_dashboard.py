#!/usr/bin/env python3
"""Deterministic audit enrichment. No model, contact, network or invented rate."""
import argparse
import datetime as dt
import json
import re
from pathlib import Path
from compare_tenders import assess

SCOPE_NAMES = {'aircon': 'Air conditioning', 'fire': 'Fire services & FS251', 'acoustic': 'Meeting room acoustics', 'waste': 'Waste disposal'}

def analyse(data, cfg, as_of):
    date = dt.date.fromisoformat(as_of)
    result = {'schema_version': 2, 'as_of': date.isoformat(), 'project': cfg['project'], 'reference': cfg.get('reference') or (re.search(r'\b[A-Z][A-Z0-9]*-\d{4}-\d+\b', cfg['project']).group(0) if re.search(r'\b[A-Z][A-Z0-9]*-\d{4}-\d+\b', cfg['project']) else 'Tender review'), 'currency': 'HKD',
              'status': 'DRAFT · Human review required', 'scope_basis': 'Four configured scope checks; no deduction for additional services.',
              'tenders': [], 'benchmark_issues': [], 'review_items': [
                  {'id': 'scope', 'label': 'Confirm the common scope and all excluded work.'},
                  {'id': 'waste', 'label': 'Approve the waste allowance and resolve the benchmark discrepancy.'},
                  {'id': 'commercial', 'label': 'Review deposit, warranty, price certainty and programme conditions.'},
                  {'id': 'validity', 'label': 'Confirm current quotation validity with the project team.'},
                  {'id': 'sources', 'label': 'Check figures and evidence against the original quotations.'}
              ]}
    for t in data['tenders']:
        if t['total_source'] != 'stated' or not t['line_items'] or t['total_hkd'] != t['line_items_sum_hkd']:
            raise ValueError('Cannot compare an unreconciled or unstated total: ' + t['file'])
        a = assess(t, cfg)
        flat = '\n'.join(p['text'] for p in t['source_pages'])
        numbered = [n for n in t['notes'] if re.match(r'^\d+\.', n)]
        risks = []
        candidates = [
            (t['deposit_pct'] is not None and t['deposit_pct'] > cfg['risk_rules']['deposit_pct_max'], 'High advance payment', f"{t['deposit_pct']}% deposit", 'Payment and programme', 'Payment'),
            (t['warranty_months'] is not None and t['warranty_months'] < cfg['risk_rules']['warranty_months_min'], 'Short warranty', f"{t['warranty_months']:g} months", 'Payment and programme', 'Warranty'),
            (t['validity_days'] is not None and t['validity_days'] < cfg['risk_rules']['validity_days_min'], 'Short validity', f"{t['validity_days']} days", 'Payment and programme', 'Validity'),
        ]
        for active, title, detail, ref, key in candidates:
            if active:
                risks.append({'title': title, 'detail': detail, 'ref': ref, 'page': 1, 'evidence': t['payment_terms'] if key == 'Payment' else next((l for l in flat.splitlines() if ('保修' if key == 'Warranty' else '有效期') in l), detail)})
        for title, keywords in [('Material escalation', cfg['risk_rules']['escalation_keywords']), ('Provisional glazing', cfg['risk_rules']['provisional_keywords']), ('Conditional programme', cfg['risk_rules']['conditional_programme_keywords'])]:
            evidence = next((n for n in numbered if any(k in n for k in keywords)), None)
            if evidence:
                risks.append({'title': title, 'detail': {'Material escalation': 'Material movements above the stated trigger may change the price.', 'Provisional glazing': 'Final selection and measurement determine the amount.', 'Conditional programme': 'The advertised duration depends on building management approval.'}[title], 'ref': 'Note ' + evidence.split('.')[0], 'page': 1, 'evidence': evidence})
        scope = []
        for item in cfg['scope_items']:
            fill = next((f for f in a['fills'] if f['label'] == item['label']), None)
            matched = [x for x in t['line_items'] if any(k in x['desc'] for k in item['keywords']) and not any(k in x['desc'] for k in ('不含', '不包括', '不包', '另行', '見附註'))]
            note = next((n for n in numbered if any(k in n for k in item['keywords']) and any(k in n for k in cfg['exclusion_keywords'])), None)
            scope.append({'key': item['key'], 'label': SCOPE_NAMES.get(item['key'], item['label']), 'status': 'Estimated add-back' if fill else 'Priced',
                          'amount': fill['benchmark_hkd'] if fill else 0, 'benchmark_ref': item['benchmark_ref'],
                          'ref': 'Note ' + note.split('.')[0] if note else 'Item ' + ', '.join(x['no'] for x in matched),
                          'evidence': note or '; '.join(x['desc'] for x in matched)})
        issues = []
        if any('9.' == n[:2] and '不包括' in n for n in numbered):
            issues.append({'title': 'Other exclusions remain unpriced', 'ref': 'Note 9', 'detail': next(n for n in numbered if n.startswith('9.'))})
        if t['validity_days'] and t['date']:
            match = re.match(r'(\d+)/(\d+)/(\d+)', t['date'])
            if match:
                quoted = dt.date(int(match[3]), int(match[2]), int(match[1]))
                if (date - quoted).days > t['validity_days']:
                    issues.append({'title': 'Current validity needs confirmation', 'ref': 'Quotation date / validity', 'detail': 'If validity runs from the quotation date, the quoted period has elapsed as of ' + as_of + '. No opening date has been supplied.'})
        if any('WR1' in x['desc'] for x in data['tenders'][0]['line_items']) and 'WR1' not in flat:
            issues.append({'title': 'Testing scope needs confirmation', 'ref': 'Electrical scope', 'detail': 'WR1 certification is explicit in Tender A item 5, but is not explicit in this quotation. No approved rate exists for an add-back.'})
        extras = [it for it in t['line_items'] if any(k in it['desc'] for k in ['BIM', '3D'])]
        enhanced = next((x for x in flat.splitlines() if '24 個月' in x), None)
        t = dict(t, risks=risks, risk_count=len(risks), issues=issues, scope=scope, fills=a['fills'], like_for_like_hkd=a['like_for_like_hkd'],
                 add_back_hkd=sum(f['benchmark_hkd'] for f in a['fills']), numbered_notes=numbered, extras=extras, enhanced_warranty=enhanced,
                 reconciliation={'stated': t['total_hkd'], 'items_sum': t['line_items_sum_hkd'], 'status': 'Reconciled'})
        # All sensitivity endpoints come from the bidder's stated range; no market estimates.
        m = re.search(r'HK\$([\d,]+)[–-]([\d,]+)', flat)
        waste = next((s for s in scope if s['key'] == 'waste' and s['amount']), None)
        if m and waste:
            lo, hi = int(m[1].replace(',', '')), int(m[2].replace(',', ''))
            midpoint = (lo + hi) / 2
            t['waste_sensitivity'] = {'low': a['like_for_like_hkd'] - waste['amount'] + lo, 'high': a['like_for_like_hkd'] - waste['amount'] + hi, 'ref': 'Note 3', 'allowance': waste['amount'], 'source_low': lo, 'source_high': hi, 'midpoint': midpoint}
            if waste['amount'] != midpoint:
                result['benchmark_issues'].append({'title': 'Waste allowance needs approval', 'bidder': t['label'], 'configured': waste['amount'], 'range_low': lo, 'range_high': hi, 'midpoint': midpoint, 'ref': t['label'] + ' · Note 3', 'detail': 'The original configuration called this allowance a midpoint. It is not the arithmetic midpoint. The configured rate is retained; the misleading description is corrected. No benchmark price has been changed.'})
        result['tenders'].append(t)
    result['summary'] = {'tender_count': len(result['tenders']), 'line_item_count': sum(len(t['line_items']) for t in result['tenders']), 'flag_count': sum(t['risk_count'] for t in result['tenders']), 'scope_checks': len(cfg['scope_items']), 'add_back_count': sum(len(t['fills']) for t in result['tenders'])}
    return result

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--extracted', required=True); p.add_argument('--config', required=True); p.add_argument('--out', required=True); p.add_argument('--as-of', required=True)
    a = p.parse_args()
    result = analyse(json.loads(Path(a.extracted).read_text()), json.loads(Path(a.config).read_text()), a.as_of)
    Path(a.out).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f"ANALYSE  {result['summary']} -> {a.out}")
if __name__ == '__main__':
    main()
