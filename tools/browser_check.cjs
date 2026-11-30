/* Optional QA: uses an existing Playwright package, never installs browsers. */
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const path = require('path');
(async()=>{
const out=path.resolve(process.argv[2]||'outputs/qa');
const browser=await chromium.launchPersistentContext(path.join(out,'browser-profile'),{executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true,viewport:{width:1440,height:1100},args:['--disable-background-networking','--disable-component-update','--no-first-run','--disable-sync']});
const page=await browser.newPage();const errors=[];const external=[];
page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(/^https?:/.test(r.url())&&!r.url().startsWith('http://127.0.0.1:8766/'))external.push(r.url());});
await page.goto('http://127.0.0.1:8766/');await page.locator('#metrics .metric').last().waitFor();
const data=await page.locator('#comparison-data').evaluate(e=>JSON.parse(e.textContent));
const key=t=>t.label.split(' · ')[0];const riskTender=[...data.tenders].sort((a,b)=>b.risk_count-a.risk_count)[0];const clearTender=data.tenders.find(t=>!t.risks.length&&!t.issues.length);const sourceTender=data.tenders.find(t=>t.numbered_notes.length)||data.tenders[0];
await page.evaluate(()=>window.scrollTo(0,0));await page.screenshot({path:path.join(out,'dashboard-desktop.png'),fullPage:true});
const tests=[];const check=(name,pass,detail)=>{tests.push({name,pass,detail});if(!pass)console.error('FAIL',name,detail);};
check('Overview includes all local bidders',await page.locator('#comparison-table tbody tr').count()===data.tenders.length);
for(const key of data.tenders.map(t=>t.label.split(' · ')[0])){await page.locator(`#comparison-table [data-bidder="${key}"]`).click();check('Bidder '+key+' detail',await page.locator('#bidder-dialog').isVisible());await page.keyboard.press('Escape');}
await page.locator('[data-view=scope]').click();await page.locator('#show-range').check();const rangeTender=data.tenders.find(t=>t.waste_sensitivity);check('Source range visible',rangeTender?(await page.locator('#sensitivity').innerText()).includes(Number(rangeTender.waste_sensitivity.low).toLocaleString('en-HK'))&&(await page.locator('#sensitivity').innerText()).includes(Number(rangeTender.waste_sensitivity.high).toLocaleString('en-HK')):(await page.locator('#sensitivity').innerText()).includes('No source range'));
await page.locator('[data-view=terms]').click();await page.locator('#risk-filter').selectOption(key(riskTender));check('Local flags and issues retained',await page.locator('#risk-register .risk-row').count()===riskTender.risks.length+riskTender.issues.length);if(clearTender){await page.locator('#risk-filter').selectOption(key(clearTender));check('No flag state',await page.locator('#risk-register .empty-state').count()===1);}await page.locator('#risk-filter').selectOption('all');
await page.locator('[data-view=evidence]').click();await page.locator('#source-bidder').selectOption(key(sourceTender));check('All numbered notes retained',await page.locator('#source-content .note-row').count()===sourceTender.numbered_notes.length);const query=sourceTender.numbered_notes.some(n=>n.includes('FS251'))?'FS251':sourceTender.numbered_notes[0]?.slice(0,5)||'no-matching-note';await page.locator('#source-search').fill(query);check('Evidence search',await page.locator('#source-content .note-row').count()===sourceTender.numbered_notes.filter(n=>n.toLowerCase().includes(query.toLowerCase())).length);await page.locator('#source-search').fill('');
const [sourceDownload]=await Promise.all([page.waitForEvent('download'),page.locator('#source-content a[download]').click()]);check('Original PDF download',sourceDownload.suggestedFilename()===sourceTender.file);
await page.locator('[data-view=review]').click();await page.locator('[data-check=scope]').check();await page.locator('#reviewer').fill('QA reviewer');await page.locator('#review-notes').fill('<script>window.__unsafe=1</script>');await page.reload();check('Draft persists',await page.locator('[data-check=scope]').isChecked());check('Notes remain literal',await page.locator('#review-notes').inputValue()==='<script>window.__unsafe=1</script>'&&await page.evaluate(()=>!window.__unsafe));
const [download]=await Promise.all([page.waitForEvent('download'),page.locator('#export-review').click()]);check('Draft export',download.suggestedFilename()==='tender_review_draft.json');
await page.evaluate(()=>localStorage.clear());await page.reload();
const overflow=[];const small=[];for(const w of [1440,768,390,320]){await page.setViewportSize({width:w,height:1100});for(const view of ['overview','scope','terms','evidence','review']){await page.locator(`[data-view=${view}]`).click();const measurements=await page.evaluate(()=>({overflow:document.documentElement.scrollWidth>innerWidth+1,controls:[...document.querySelectorAll('button,input,select,textarea')].filter(e=>e.getBoundingClientRect().width&&getComputedStyle(e).fontSize&&parseFloat(getComputedStyle(e).fontSize)<14).map(e=>e.textContent.trim().slice(0,30))}));if(measurements.overflow)overflow.push({w,view});if(measurements.controls.length)small.push({w,view,controls:measurements.controls});}if(w===390){await page.locator('[data-view=overview]').click();await page.evaluate(()=>window.scrollTo(0,0));await page.screenshot({path:path.join(out,'dashboard-mobile.png'),fullPage:true});}}
check('No page overflow at four viewports',!overflow.length,overflow);check('Controls at least 14px',!small.length,small);
await page.setViewportSize({width:1440,height:1100});await page.locator('[data-view=overview]').click();await page.evaluate(()=>window.scrollTo(0,0));await page.screenshot({path:path.join(out,'dashboard-desktop.png'),fullPage:true});
const contrastFailures=[];const headingFailures=[];
for(const view of ['overview','scope','terms','evidence','review']){
await page.locator(`[data-view=${view}]`).click();
const audit=await page.evaluate(()=>{
 const rgb=s=>(s.match(/[\d.]+/g)||[]).slice(0,3).map(Number);
 const luminance=c=>c.map(v=>{v/=255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4}).reduce((a,v,i)=>a+v*[.2126,.7152,.0722][i],0);
 const bg=e=>{for(let n=e;n;n=n.parentElement){const c=getComputedStyle(n).backgroundColor;if(c!=='rgba(0, 0, 0, 0)'&&c!=='transparent')return rgb(c);}return [255,255,255];};
 const failures=[];
 for(const e of document.querySelectorAll('body *')){
  if(['SCRIPT','STYLE','OPTION'].includes(e.tagName)||e.closest('[aria-hidden=true]'))continue;
  const r=e.getBoundingClientRect();if(!r.width||!r.height||!Array.from(e.childNodes).some(n=>n.nodeType===3&&n.textContent.trim()))continue;
  const st=getComputedStyle(e);const fg=rgb(st.color);if(fg.length!==3)continue;
  const f=luminance(fg),b=luminance(bg(e));const ratio=(Math.max(f,b)+.05)/(Math.min(f,b)+.05);const large=parseFloat(st.fontSize)>=24||(parseFloat(st.fontSize)>=18.66&&parseInt(st.fontWeight)>=700);
  if(ratio<(large?3:4.5))failures.push({text:e.textContent.trim().slice(0,50),ratio:+ratio.toFixed(2),color:st.color});
 }
 const headings=[...document.querySelectorAll('main h1, main h2, main h3')].filter(e=>e.getBoundingClientRect().width).map(e=>+e.tagName[1]);
 const skips=headings.filter((n,i)=>i&&n>headings[i-1]+1);
 return {failures,skips};
});
contrastFailures.push(...audit.failures.map(f=>({view,...f})));if(audit.skips.length)headingFailures.push(view);
}
check('Text contrast AA across all views',!contrastFailures.length,contrastFailures);
check('No skipped heading levels',!headingFailures.length,headingFailures);
await page.goto('about:blank');await page.goto('http://127.0.0.1:8766/');await page.keyboard.press('Tab');check('Keyboard skip link',await page.locator('.skip').evaluate(e=>e===document.activeElement));await page.keyboard.press('Enter');check('Skip reaches main',await page.evaluate(()=>document.activeElement.id==='main'));
await page.evaluate(()=>{document.activeElement.blur();window.scrollTo(0,0)});await page.screenshot({path:path.join(out,'dashboard-desktop.png'),fullPage:true});
check('No page errors',!errors.length,errors);check('No external requests',!external.length,external);
require('fs').writeFileSync(path.join(out,'browser-results.json'),JSON.stringify(tests,null,2));
await browser.close();console.log(JSON.stringify(tests,null,2));process.exitCode=tests.some(t=>!t.pass)?1:0;
})().catch(e=>{console.error(e);process.exitCode=1;});
