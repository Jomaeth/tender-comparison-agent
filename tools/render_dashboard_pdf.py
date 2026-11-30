#!/usr/bin/env python3
"""Print the local dashboard through an installed browser. Never downloads a browser."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def render(html_path, out):
    out=Path(out).resolve();html_path=Path(html_path).resolve()
    candidates=[os.environ.get('CHROME_PATH'),'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome','/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',shutil.which('google-chrome'),shutil.which('chromium'),shutil.which('msedge')]
    chrome=next((c for c in candidates if c and Path(c).is_file()),None)
    if not chrome:
        raise RuntimeError('No installed Chrome/Edge found. Open index.html and use Print / save PDF. Do not install anything.')
    # The fresh profile and browser scratch state stay under the chosen output folder.
    with tempfile.TemporaryDirectory(prefix='.pdf-profile-',dir=out.parent) as profile:
        cmd=[chrome,'--headless=new','--disable-gpu','--no-first-run','--no-default-browser-check','--disable-background-networking','--disable-sync','--disable-component-update',f'--user-data-dir={profile}',f'--crash-dumps-dir={profile}','--no-pdf-header-footer','--timeout=10000','--virtual-time-budget=3000',f'--print-to-pdf={out}',html_path.as_uri()]
        result=subprocess.run(cmd,capture_output=True,text=True,timeout=50)
        if result.returncode or not out.exists() or out.stat().st_size<1000:
            raise RuntimeError('Installed browser could not print the dashboard. Use its Print / save PDF action; no packages were installed.')
    print(f'PDF -> {out} (installed browser, A4, DRAFT)')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--html',required=True);p.add_argument('--out',required=True);a=p.parse_args();render(a.html,a.out)
