#!/usr/bin/env python3
"""One local command: tender PDFs -> validated data -> dashboard. No network/install."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--pdf',action='store_true',help='Print the dashboard with installed Chrome/Edge; no install')
    p.add_argument('--input',type=Path,default=ROOT/'input/tenders');p.add_argument('--out',type=Path,default=ROOT/'outputs');p.add_argument('--as-of',default=dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date().isoformat());p.add_argument('--config',type=Path,default=ROOT/'config/scope_benchmarks.json')
    a=p.parse_args();dt.date.fromisoformat(a.as_of);out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1')
    def run(tool,*args):
        subprocess.run([sys.executable,str(ROOT/'tools'/tool),*map(str,args)],check=True,env=env)
    run('extract_tenders.py','--input',a.input.resolve(),'--out',out/'tenders_extracted.json')
    run('compare_tenders.py','--extracted',out/'tenders_extracted.json','--config',a.config.resolve(),'--out',out/'tender_comparison.md')
    run('analyse_dashboard.py','--extracted',out/'tenders_extracted.json','--config',a.config.resolve(),'--out',out/'comparison_data.json','--as-of',a.as_of)
    run('build_dashboard.py','--data',out/'comparison_data.json','--input',a.input.resolve(),'--out',out/'index.html')
    if a.pdf:
        run('render_dashboard_pdf.py','--html',out/'index.html','--out',out/'tender_comparison_dashboard.pdf')
    (out/'run_manifest.json').write_text(json.dumps({'status':'DRAFT · Human-IN gate','as_of':a.as_of,'input_folder':str(a.input.resolve()),'configuration':str(a.config.resolve()),'dashboard':str(out/'index.html'),'tools':['extract_tenders.py','compare_tenders.py','analyse_dashboard.py','build_dashboard.py'],'network':False,'bidder_contact':False,'award_decision':False},ensure_ascii=False,indent=2))
    print('STOP · Human-IN. Confirm assumptions and sources; a person decides and signs.')
if __name__=='__main__':
    main()
