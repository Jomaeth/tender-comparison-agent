"""Regression gates against private local outputs; no quotation fixtures are committed. Run with existing Python only."""
import copy
import hashlib
import json
from pathlib import Path
import sys
import re
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from analyse_dashboard import analyse
from compare_tenders import assess
from extract_tenders import parse_tender
from build_dashboard import safe_json

class PipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.outputs=Path(sys.argv[1]).resolve() if len(sys.argv)>1 and not sys.argv[1].startswith('-') else ROOT/'outputs'
        cls.data=json.loads((cls.outputs/'tenders_extracted.json').read_text())
        cls.cfg=json.loads((ROOT/'config/scope_benchmarks.json').read_text())
        cls.actual=json.loads((cls.outputs/'comparison_data.json').read_text())
    def test_preservation_and_source_integrity(self):
        self.assertEqual(len(self.data['tenders']),len(self.actual['tenders']))
        self.assertTrue(self.data['tenders'])
        for original, compared in zip(self.data['tenders'],self.actual['tenders']):
            self.assertEqual(original['line_items'],compared['line_items'])
            self.assertTrue(original['source_pages'])
            self.assertEqual(original['total_hkd'],original['line_items_sum_hkd'])
            self.assertEqual(original['total_source'],'stated')
            self.assertEqual(len(original['sha256']),64)
            self.assertEqual(compared['numbered_notes'],[n for n in original['notes'] if re.match(r'^\d+\.',n)])
    def test_totals_flags_and_sourced_addbacks(self):
        for original, compared in zip(self.data['tenders'],self.actual['tenders']):
            self.assertEqual(compared['like_for_like_hkd'], original['total_hkd']+sum(f['benchmark_hkd'] for f in compared['fills']))
            self.assertEqual(compared['risk_count'],len(assess(original,self.cfg)['flags']))
            for scope in compared['scope']:
                if scope['amount']:
                    self.assertTrue(scope['ref']);self.assertTrue(scope['benchmark_ref'])
            if 'waste_sensitivity' in compared:
                r=compared['waste_sensitivity'];base=compared['like_for_like_hkd']-r['allowance']
                self.assertEqual(r['low'],base+r['source_low']);self.assertEqual(r['high'],base+r['source_high'])
                self.assertEqual(r['midpoint'],(r['source_low']+r['source_high'])/2)
        # Synthetic arithmetic fixture, unrelated to any supplier quotation.
        synthetic={'line_items':[],'notes':[],'total_hkd':1000,'payment_terms':'','deposit_pct':None,'warranty_months':None,'validity_days':None}
        cfg=dict(self.cfg,scope_items=[{'label':'Synthetic scope','keywords':['synthetic'],'benchmark_hkd':17,'benchmark_ref':'Synthetic unit-test fixture'}])
        self.assertEqual(assess(synthetic,cfg)['like_for_like_hkd'],1017)
    def test_unreconciled_or_missing_totals_stop(self):
        for invalid in [None,0,1]:
            data=copy.deepcopy(self.data);data['tenders'][0]['total_hkd']=invalid
            with self.assertRaises(ValueError):
                analyse(data,self.cfg,self.actual['as_of'])
        data=copy.deepcopy(self.data);data['tenders'][0]['total_source']='sum_of_items'
        with self.assertRaises(ValueError):
            analyse(data,self.cfg,self.actual['as_of'])
        with patch('extract_tenders.read_pdf_variants',return_value=iter([(['no readable priced items'],'test')])):
            with self.assertRaises(ValueError):parse_tender(Path('unreadable.pdf'))
    def test_no_payment_field_bleed(self):
        for t in self.data['tenders']:
            self.assertNotIn('保固金',t['payment_terms']);self.assertNotIn('保修',t['payment_terms'])
    def test_untrusted_text_is_json_escaped(self):
        attack='</script><script>alert(1)</script>& __DATA__'
        serialized=safe_json({'text':attack})
        self.assertNotIn('<',serialized);self.assertNotIn('&',serialized)
        self.assertEqual(json.loads(serialized)['text'],attack)
    def test_deterministic_analysis(self):
        self.assertEqual(analyse(self.data,self.cfg,self.actual['as_of']),self.actual)
        self.assertEqual(analyse(self.data,self.cfg,self.actual['as_of']),analyse(self.data,self.cfg,self.actual['as_of']))
    def test_no_external_dashboard_dependencies(self):
        html=(self.outputs/'index.html').read_text()
        self.assertNotIn('src="https:',html);self.assertNotIn('href="https:',html)
        self.assertIn('data:application/pdf;base64,',html)
        for view in ['overview','scope','terms','evidence','review']:
            self.assertIn(f'id="{view}"',html)

if __name__=='__main__':
    # Keep the explicit output-folder argument out of unittest's own argument parser.
    unittest.main(argv=[sys.argv[0]],verbosity=2)
