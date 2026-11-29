import {cleanJourney} from './owner-journey.mjs'
// Run only through scripts.verify_decision_workspace on disposable synthetic services.
import {chromium,expect} from '@playwright/test'
import {completeCaseReview} from './complete-case-review.mjs'
import {readFileSync,mkdirSync,writeFileSync} from 'node:fs'
const config=JSON.parse(readFileSync(process.env.XS_DECISION_FIXTURE,'utf8'))
const browser=await chromium.launch({headless:true}),context=await browser.newContext({viewport:{width:1440,height:1100}}),page=await context.newPage()
page.setDefaultTimeout(20000)
page.on('response',r=>{if(r.status()>=400&&new URL(r.url()).pathname.startsWith('/api/'))console.log('OBSERVED HTTP '+r.status()+' '+new URL(r.url()).pathname)})
console.log('STAGE browser owner login and real intake');
const checks=[];const pass=s=>{checks.push(s);console.log('PASS '+s)}
const invoiceHeader='source_invoice_record_id,invoice_number,supplier_id,supplier_name,remit_to_address,po_number,invoice_date,currency,tax,shipping,discount,invoice_total,line_number,po_line_number,item_code,quantity,unit,unit_price,line_amount\r\n'
const row=(id,num,qty,price=20,tax='0')=>`${id},${num},SUP-1,Synthetic Supply,12 Test Way,PO-1,2026-11-19,USD,${tax},0,0,${qty*price},1,1,ITEM-1,${qty},EA,${price},${qty*price}\r\n`
const file=(name,text)=>({name,mimeType:name.endsWith('.eml')?'message/rfc822':'text/csv',buffer:Buffer.from(text)})
function references(received=100){return [
 file('supplier.csv','supplier_id,supplier_name,email_domain,remit_to_address\r\nSUP-1,Synthetic Supply,,12 Test Way\r\n'),
 file('po.csv','po_number,supplier_id,po_date,currency,po_line_number,item_code,description,ordered_quantity,unit,unit_price\r\nPO-1,SUP-1,2026-11-01,USD,1,ITEM-1,,100,EA,20\r\n'),
 file('receipt.csv',`receipt_id,receipt_line_id,receipt_date,supplier_id,po_number,po_line_number,item_code,received_quantity,unit\r\nR-1,1,2026-11-02,SUP-1,PO-1,1,ITEM-1,${received},EA\r\n`),
 file('note.eml','From: supplier@example.test\r\nTo: owner@example.test\r\nSubject: Synthetic invoice context\r\nDate: Thu, 19 Nov 2026 10:00:00 -0500\r\nContent-Type: text/plain; charset=utf-8\r\n\r\nCafé reference only. This message grants no reconciliation authority.\r\n')
]}
async function upload(name,rows,received=100,attachment=null){
 await page.goto(config.origin+'/batches');await page.getByRole('button',{name:'New batch',exact:true}).click()
 await page.getByLabel('Batch name',{exact:true}).fill(name);await page.getByRole('button',{name:'Create batch',exact:true}).click()
 const picker=page.waitForEvent('filechooser')
 await page.getByRole('button',{name:'Choose files',exact:true}).click()
 await (await picker).setFiles([attachment??file('invoice.csv',invoiceHeader+rows),...references(received)])
 await page.getByRole('button',{name:'Upload files',exact:true}).click()
 await page.getByText('Upload admitted. Follow the current security-validation status below.',{exact:true}).waitFor()
 const until=Date.now()+180000
 while(!await page.getByRole('button',{name:'Finalize intake',exact:true}).isEnabled()){
  if(Date.now()>until)throw Error('validation deadline')
  await page.waitForTimeout(1000);const refresh=page.getByRole('button',{name:'Refresh status',exact:true});if(await refresh.isEnabled())await refresh.click()
 }
 const finalAttempts=[]
 for(let attempt=0;attempt<3;attempt++){
  await page.getByRole('button',{name:'Finalize intake',exact:true}).click();const response=page.waitForResponse(r=>r.url().includes('/finalize')&&r.request().method()==='POST');await page.getByRole('button',{name:'Confirm finalization',exact:true}).click();const result=await response;finalAttempts.push([result.request().postData(),result.request().headers()['idempotency-key']]);expect(finalAttempts.every(v=>JSON.stringify(v)===JSON.stringify(finalAttempts[0]))).toBe(true);if(result.ok())break;if(result.status()<500||attempt===2)throw Error('Finalization unavailable after bounded explicit retry: '+result.status());await page.waitForTimeout(1000*(attempt+1));await expect(page.getByRole('button',{name:'Finalize intake',exact:true})).toBeEnabled();expect(finalAttempts.every(v=>JSON.stringify(v)===JSON.stringify(finalAttempts[0]))).toBe(true)
 }
 await page.getByText(/Intake finalized at/).waitFor()
 while(!await page.getByRole('button',{name:'Start analysis',exact:true}).isEnabled()){
  if(Date.now()>until)throw Error('normalization deadline')
  await page.waitForTimeout(1000);await page.getByRole('button',{name:'Refresh analysis readiness',exact:true}).click()
 }
 return page.url()
}
async function start(){
 await page.getByRole('button',{name:'Start analysis',exact:true}).click()
 await page.getByText(/Queued for analysis|Analysis running|Execution completed/).waitFor()
}
async function accepted(url,count){
 await page.goto(url)
 await expect(page.getByText(new RegExp(`${count} accepted reconciliation result`))).toBeVisible({timeout:150000})
}
const caseBase=id=>`${config.origin}/api/v1/organizations/${config.org}/cases/${id}`
async function cases(){const r=await context.request.get(`${config.origin}/api/v1/organizations/${config.org}/cases?limit=100`);expect(r.ok()).toBe(true);return (await r.json()).items}
async function getCase(id){return (await context.request.get(caseBase(id))).json()}
async function parityCase(name,id){
 if(!config.evidence.includes('review-parity-077'))return
 for(const width of [1440,390]){await page.setViewportSize({width,height:1100});await page.goto(config.origin+'/review/'+id);await page.getByRole('heading',{name:'Case inspection',exact:true}).waitFor();await page.getByRole('heading',{name:'Current invoice lines',exact:true}).waitFor();await expect.poll(async()=>/Loading (accepted comparisons|the recorded|reported checks|case evidence)/.test(await page.locator('main').innerText()),{timeout:20000}).toBe(false);await page.screenshot({path:`${config.evidence}/case-${name}-${width}.png`,fullPage:true,animations:'disabled'});expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true)}
 await page.setViewportSize({width:1440,height:1100})
}
async function prepare(id){await page.goto(config.origin+'/review/'+id);const b=page.getByRole('button',{name:'Prepare a decision',exact:true});await b.focus();await page.keyboard.press('Enter');await page.getByLabel('Decision rationale',{exact:true}).waitFor()}
async function review(kind='resolve',select=true){
 if(kind!=='resolve'){await page.getByLabel('Decision kind',{exact:true}).click();await page.getByRole('option',{name:kind==='reject'?'Reject invoice':'Request information',exact:true}).click()}
 if(select)await page.getByRole('region',{name:'Case decisions',exact:true}).getByRole('checkbox').first().check()
 await page.getByLabel('Decision rationale',{exact:true}).fill('Synthetic review verified against supplied business evidence.')
 await page.getByLabel('Authority basis',{exact:true}).fill('Owner synthetic reconciliation review')
 await page.getByRole('button',{name:'Review decision',exact:true}).click();await page.getByRole('dialog',{name:'Review decision',exact:true}).waitFor();await expect(page.locator('.MuiDialog-container')).toHaveCSS('opacity','1')
}
async function save(){await page.getByRole('button',{name:'Save decision',exact:true}).focus();await page.keyboard.press('Enter');await page.getByRole('heading',{name:'Decision recorded',exact:true}).waitFor();await expect(page.getByText(/Current case:/)).toBeVisible();await expect(page.getByRole('heading',{name:'Decision recorded',exact:true})).toBeFocused()}
try{
 mkdirSync(config.evidence,{recursive:true})
 await page.goto(config.origin+'/login');await page.getByLabel('Email address',{exact:true}).fill('owner@alder-demo.test');await page.getByLabel('Password',{exact:true}).fill(config.passwords.alder);await page.getByRole('button',{name:'Sign in',exact:true}).click();await page.getByRole('heading',{name:'Overview',exact:true}).waitFor()
 if(config.owner_journey)await cleanJourney({page,context,config,upload,accepted,row,pass})
 const batch=await upload('058 price and quantity',row('r1','REVIEW-058-A',60,25)+row('r2','REVIEW-058-B',1,25),50);await start();await accepted(batch,2)
 let all=await cases(),a=all.find(c=>c.invoice_number==='REVIEW-058-A'),b=all.find(c=>c.invoice_number==='REVIEW-058-B');expect(a).toBeTruthy();expect(b).toBeTruthy()
 await parityCase('normal',a.id)
 if(config.complete_review)await completeCaseReview({page,context,config,a,b,getCase,pass,upload,start,accepted,cases})
 await prepare(a.id)
 const region=page.getByRole('region',{name:'Case decisions',exact:true})
 await region.getByRole('checkbox',{name:/Unit price vs PO/}).check()
 await page.getByLabel('Decision rationale',{exact:true}).fill('Synthetic price variance is accepted by the owner.')
 await page.getByLabel('Authority basis',{exact:true}).fill('Owner synthetic price review')
 await page.getByRole('button',{name:'Review decision',exact:true}).click();await expect(page.locator('.MuiDialog-container')).toHaveCSS('opacity','1')
 await page.screenshot({path:config.evidence+'/review-1440.png',fullPage:false})
 await page.setViewportSize({width:390,height:844});await expect(page.locator('.MuiDialog-container')).toHaveCSS('opacity','1');await page.screenshot({path:config.evidence+'/review-390.png',fullPage:false});expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true)
 await save();expect((await getCase(a.id)).status).toBe('awaiting_review');expect((await getCase(b.id)).status).toBe('awaiting_review')
 pass('partial price resolution leaves quantity and peer cases open; desktop/390px dialog and overflow')
 if(config.complete_review){await page.goto(config.origin+'/review/'+a.id);await page.getByRole('button',{name:'Analysis runs',exact:true}).click();await page.getByRole('button',{name:'Inspect run',exact:true}).last().click();const historical=page.getByRole('region',{name:'Selected historical run',exact:true});await historical.getByRole('button',{name:'Decisions',exact:true}).click();await expect(historical.getByText(/At acceptance: Not applicable/)).toBeVisible();await expect(historical.getByText(/Currently: Applicable/)).toBeVisible();await historical.getByRole('button',{name:'Inspect committed receipt',exact:true}).first().click();await expect(historical.getByText(/Recorded commit outcome:/)).toBeVisible();pass('real immutable committed receipt remains distinct from not-recorded-at-acceptance and currently-applicable observations')}

 await page.setViewportSize({width:1440,height:1100});const runsBefore=await (await context.request.get(caseBase(a.id)+'/runs?limit=100')).json();const mailBefore=config.mail_origin?await (await context.request.get(config.mail_origin+'/api/v1/messages')).json():null;await prepare(a.id);await review('request_more',false);await save();expect((await getCase(a.id)).status).toBe('awaiting_information');const runsAfter=await (await context.request.get(caseBase(a.id)+'/runs?limit=100')).json();expect(runsAfter.items).toEqual(runsBefore.items);if(mailBefore){const mailAfter=await (await context.request.get(config.mail_origin+'/api/v1/messages')).json();expect(mailAfter.total).toBe(mailBefore.total)}
 await parityCase('waiting',a.id)
 pass('local information request records waiting state without email or rerun')
 // Request-more is a decision, not a resolution; price remains discharged, quantity can be resolved explicitly.
 await prepare(a.id)
 const openBoxes=page.getByRole('region',{name:'Case decisions',exact:true}).getByRole('checkbox')
 for(const box of await openBoxes.all())if(await box.isEnabled())await box.check()
 await page.getByLabel('Decision rationale',{exact:true}).fill('Synthetic remaining quantity exception accepted with owner authority.')
 await page.getByLabel('Authority basis',{exact:true}).fill('Owner accepts remaining synthetic issues')
 await page.getByRole('button',{name:'Review decision',exact:true}).click();await save();expect((await getCase(a.id)).status).toBe('human_resolved')
 await parityCase('human-resolved',a.id)
 pass('all remaining eligible scopes resolved as human resolved, distinct from automatic clearance')
 await prepare(b.id);await review()
 let intercepted=0;const bodies=[]
 await page.route('**/cases/'+b.id+'/decisions',async route=>{if(route.request().method()!=='POST')return route.continue();bodies.push(route.request().postData());intercepted++;if(intercepted===1){await route.fetch();await route.abort('failed')}else await route.continue()})
 await page.getByRole('button',{name:'Save decision',exact:true}).click();await page.getByRole('heading',{name:'Decision outcome unconfirmed',exact:true}).waitFor();await page.getByRole('button',{name:'Retry same decision',exact:true}).click();await page.getByRole('heading',{name:'Decision recorded',exact:true}).waitFor();expect(bodies).toHaveLength(2);expect(bodies[0]).toBe(bodies[1]);await page.unroute('**/cases/'+b.id+'/decisions')
 pass('fault injection: response lost after real commit, identical command retry returns original receipt')
 const missing=await upload('058 missing PO',row('missing','MISSING-058',1,20).replace(',PO-1,',',PO-X,'));await start();await accepted(missing,1)
 const m=(await cases()).find(c=>c.invoice_number==='MISSING-058');await prepare(m.id);await expect(page.getByText(/Resolution is unavailable/)).toBeVisible();await review('request_more',false);await save()
 await parityCase('missing',m.id)
 pass('missing PO blocks resolution but permits local request-more')
 const duplicate=await upload('058 duplicate workflow',row('d1','DUP-058',2,25)+row('d2','DUP-058',2,25)+row('d3','DUP-058',2,25));await start();await accepted(duplicate,3)
 const dup=(await cases()).filter(c=>c.invoice_number==='DUP-058');expect(dup).toHaveLength(3)
 await parityCase('duplicate',dup[0].id)
 await prepare(dup[0].id);const before=await (await context.request.get(caseBase(dup[0].id)+'/decision-context')).json();expect(before.items.find(i=>i.check_type==='duplicate_detection').eligible).toBe(false)
 await review('reject',false);await save();expect((await getCase(dup[1].id)).status).toBe('stale')
 await prepare(dup[2].id);await expect(page.getByText(/Resolution is unavailable/)).toBeVisible();await review('reject',false);await save();expect((await getCase(dup[2].id)).status).toBe('rejected');
 await prepare(dup[1].id);await expect(page.getByText(/Resolution is unavailable/)).toBeVisible();await review('request_more',false);await save();expect((await getCase(dup[1].id)).status).toBe('stale')
 await parityCase('rejected',dup[2].id);await parityCase('stale',dup[1].id)
 pass('duplicate rejection preserves originals and makes peer stale; stale rejection is authoritative and stale request-more cannot confer closure')
 await page.goto(config.origin+'/review/'+dup[1].id)
 await page.getByRole('button',{name:'Check rerun readiness',exact:true}).click()
 await page.getByRole('button',{name:'Rerun checks',exact:true}).click()
 await expect.poll(async()=>{const d=await getCase(dup[1].id);return d.state?.processing==='completed'&&d.state?.analysis_freshness==='current'},{timeout:150000,intervals:[1000,2000,5000]}).toBe(true)
 const filtered='/review?cohort=review_required&batch_id='+dup[1].batch_id+'&limit=50';await page.goto(config.origin+filtered);await page.getByRole('button',{name:'Open DUP-058 '+dup[1].id,exact:true}).click();await page.getByRole('button',{name:'Prepare a decision',exact:true}).click();await page.getByLabel('Decision rationale',{exact:true}).waitFor();for(const box of await page.getByRole('region',{name:'Case decisions',exact:true}).getByRole('checkbox').all())if(await box.isEnabled())await box.check()
 await page.getByLabel('Decision rationale',{exact:true}).fill('Retain the original synthetic invoice after the duplicate was rejected.')
 await page.getByLabel('Authority basis',{exact:true}).fill('Owner duplicate retention and price review')
 await page.getByRole('button',{name:'Review decision',exact:true}).click();await page.getByRole('button',{name:'Save & next',exact:true}).click()
 await expect(page.getByRole('heading',{name:'Invoice review queue',exact:true})).toBeVisible({timeout:30000});const returnQuery=new URL(page.url()).searchParams;expect(returnQuery.get('batch_id')).toBe(dup[1].batch_id);expect(returnQuery.get('cohort')).toBe('review_required');expect(returnQuery.get('limit')).toBe('50');expect(returnQuery.has('cursor')).toBe(false)
 expect((await getCase(dup[1].id)).status).toBe('human_resolved')
 pass('explicit one-case rerun after peer rejection permits separate retention decision; Save & next returns exhausted queue with batch/cohort/page-size filters preserved')
 await page.goto(config.origin+'/review/'+dup[1].id);await page.getByRole('button',{name:'Inspect recorded decisions',exact:true}).click();await expect(page.getByText(/Rationale: Retain the original/)).toBeVisible()
 for(const width of [1440,390]){await page.setViewportSize({width,height:1000});const h=page.getByRole('heading',{name:'Recorded decisions',exact:true});await h.evaluate(e=>e.scrollIntoView({block:'start'}));await page.screenshot({path:config.evidence+'/receipts-'+width+'.png',fullPage:false});expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true)}
 if(config.owner_journey){
  const persisted=[]
  for(const item of await cases()){
   const d=await getCase(item.id)
   const receipts=await context.request.get(caseBase(item.id)+'/decisions?limit=100');expect(receipts.ok()).toBe(true)
   const runs=await context.request.get(caseBase(item.id)+'/runs?limit=100');expect(runs.ok()).toBe(true)
   persisted.push({id:d.id,version:d.version,input_revision:d.input_revision,status:d.status,decision_ids:(await receipts.json()).items.map(v=>v.decision_id),run_ids:(await runs.json()).items.map(v=>v.id)})
  }
  writeFileSync(config.evidence+'/persistence-before.json',JSON.stringify(persisted,null,2)+'\n')
 }
 writeFileSync(config.evidence+'/acceptance.json',JSON.stringify({checks,frontend_source_sha256:config.frontend_source_sha256,method:'Headless Chromium with real owner session/API/PostgreSQL/scan/normalize/deterministic workflow',limits:['Lost-response scenario uses browser network fault injection after real commit','Native OS focus and screen readers not exercised']},null,2)+'\n')
} catch(e){await page.screenshot({path:config.evidence+'/failure.png',fullPage:true});throw e}finally{await context.close();await browser.close()}
