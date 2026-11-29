// 071 real intake/services/browser; provider mode is explicit in the fixture/report.
import {chromium,expect} from '@playwright/test'
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs'
import {execFileSync} from 'node:child_process'
const config=JSON.parse(readFileSync(process.env.XS_MATCHING_FIXTURE,'utf8'))
const browser=await chromium.launch({headless:true})
const context=await browser.newContext({viewport:{width:1440,height:1100}})
let page=await context.newPage();page.setDefaultTimeout(20000)
let stage='login';const checks=[]
const header='source_invoice_record_id,invoice_number,supplier_id,supplier_name,remit_to_address,po_number,invoice_date,currency,tax,shipping,discount,invoice_total,line_number,po_line_number,item_code,quantity,unit,unit_price,line_amount\r\n'
const row=(id,num,supplier,name,address,po='PO-1',poLine='1',item='ITEM-1')=>`${id},${num},${supplier},${name},${address},${po},2026-11-19,USD,0,0,0,40,1,${poLine},${item},2,EA,20,40\r\n`
const file=(name,text)=>({name,mimeType:'text/csv',buffer:Buffer.from(text)})
const references=()=>[
 file('supplier.csv','supplier_id,supplier_name,email_domain,remit_to_address\r\nSUP-1,Synthetic Supply,,12 Test Way\r\n'),
 file('po.csv','po_number,supplier_id,po_date,currency,po_line_number,item_code,description,ordered_quantity,unit,unit_price\r\nPO-1,SUP-1,2026-11-01,USD,1,ITEM-1,Synthetic component,100,EA,20\r\n'),
 file('receipt.csv','receipt_id,receipt_line_id,receipt_date,supplier_id,po_number,po_line_number,item_code,received_quantity,unit\r\nR-1,1,2026-11-02,SUP-1,PO-1,1,ITEM-1,100,EA\r\n')
]
async function upload(name,rows){
 await page.goto(config.origin+'/batches');await page.getByRole('button',{name:'New batch',exact:true}).click()
 await page.getByLabel('Batch name',{exact:true}).fill(name);await page.getByRole('button',{name:'Create batch',exact:true}).click()
 const picker=page.waitForEvent('filechooser')
 await page.getByRole('button',{name:'Choose files',exact:true}).click()
 await (await picker).setFiles([file('invoice.csv',header+rows),...references()])
 await page.getByRole('button',{name:'Upload files',exact:true}).click();await page.getByText('Upload admitted. Follow the current security-validation status below.',{exact:true}).waitFor()
 const until=Date.now()+180000
 while(!await page.getByRole('button',{name:'Finalize intake',exact:true}).isEnabled()){
  if(Date.now()>until)throw Error('validation deadline')
  await page.waitForTimeout(1000);const refresh=page.getByRole('button',{name:'Refresh status',exact:true});if(await refresh.isEnabled())await refresh.click()
 }
 await page.getByRole('button',{name:'Finalize intake',exact:true}).click();await page.getByRole('button',{name:'Confirm finalization',exact:true}).click()
 await page.getByText(/Intake finalized at/).waitFor()
 while(!await page.getByRole('button',{name:'Start analysis',exact:true}).isEnabled()){
  if(Date.now()>until)throw Error('normalization deadline')
  await page.waitForTimeout(1000);await page.getByRole('button',{name:'Refresh analysis readiness',exact:true}).click()
 }
 const url=page.url();await page.getByRole('button',{name:'Start analysis',exact:true}).click()
 await page.getByText(/Queued for analysis|Analysis running|Execution completed/).waitFor()
 return url
}
async function accepted(url,count){
 await page.goto(url);await expect(page.getByText(new RegExp(`${count} accepted reconciliation result`))).toBeVisible({timeout:150000})
}
async function inspect(batchUrl,number,state){
 await accepted(batchUrl,3);await page.getByRole('link',{name:'View cases',exact:true}).click()
 const next=page.waitForResponse(r=>/\/api\/v1\/organizations\/[^/]+\/cases\/[^/?]+$/.test(r.url())&&r.request().method()==='GET')
 await page.getByRole('button',{name:new RegExp('Open '+number+' ')}).first().click()
 const detail=await (await next).json()
 await page.getByRole('heading',{name:'Suggested matches',exact:true}).waitFor()
 const url=`${config.origin}/api/v1/organizations/${detail.organization_id}/cases/${detail.id}/matching-assistance`
 const assistance=await (await context.request.get(url)).json()
 if(assistance.state!==state)throw Error(number+' expected '+state+' observed '+assistance.state)
 if(state==='suggested'){
  const supplier=page.getByRole('article',{name:'Supplier',exact:true}).first()
  await expect(supplier.getByText('Unconfirmed',{exact:true})).toBeVisible()
  if(detail.state.current_outcome!=='awaiting_review')throw Error('suggestion changed outcome authority')
  const evidence=page.getByRole('table',{name:'Cited values by source'})
  await expect(evidence.getByRole('row',{name:/Supplier name .*Synthetic Supply/})).toBeVisible()
  const source=evidence.getByRole('link',{name:'Download CSV'}).first()
  const bytes=await context.request.get(config.origin+await source.getAttribute('href'))
  if(!bytes.ok())throw Error('authorized supporting evidence unavailable')
  await evidence.getByRole('button',{name:/^Quick look:/}).first().click()
  const preview=page.getByRole('dialog')
  await expect(preview.getByRole('table',{name:/All fields in CSV row/})).toBeVisible()
  await expect(preview.getByText('Cited field',{exact:true}).first()).toBeVisible()
  await preview.getByRole('button',{name:'Close',exact:true}).click()
 }
 if(state==='not_needed'&&assistance.call_count!==0)throw Error('exact control made a call')
 await page.reload();await page.getByRole('heading',{name:'Suggested matches',exact:true}).waitFor()
 await page.screenshot({path:config.evidence+'/'+number+'.png',fullPage:true})
 await page.getByTestId('matching-assistance').screenshot({path:config.evidence+'/'+number+'-assistance.png'})
 await page.setViewportSize({width:390,height:844})
 await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),{message:'mobile overflow',timeout:20000}).toBe(true)
 await page.getByRole('heading',{name:'Suggested matches',exact:true}).scrollIntoViewIfNeeded()
 await page.screenshot({path:config.evidence+'/'+number+'-mobile.png'});await page.setViewportSize({width:1440,height:1100})
 checks.push({number,state,case_id:detail.id,outcome:detail.state.current_outcome,call_count:assistance.call_count})
 return {detail,assistance,pageUrl:page.url()}
}
try{
 mkdirSync(config.evidence,{recursive:true})
 await page.goto(config.origin+'/login');await page.getByLabel('Email address',{exact:true}).fill('owner@alder-demo.test');await page.getByLabel('Password',{exact:true}).fill(config.passwords.alder)
 await page.getByRole('button',{name:'Sign in',exact:true}).click();await page.getByRole('link',{name:'Batches',exact:true}).waitFor()
 let alias=null
 if(!config.outageOnly){
 stage='three-case supported/insufficient/exact intake'
 const batch=await upload('071 matching investigation',row('r1','INV-7101','VEND-017','Synthetic Supply','12 Test Way')+row('r2','INV-7102','VEND-018','','','','','')+row('r3','INV-7103','SUP-1','Synthetic Supply','12 Test Way'))
 await page.close();page=await context.newPage();page.setDefaultTimeout(20000)
 await accepted(batch,3)
 stage='persisted supported suggestion';alias=await inspect(batch,'INV-7101','suggested')
 stage='persisted insufficient-evidence abstention';await inspect(batch,'INV-7102','abstained')
 stage='exact-match zero-call control';await inspect(batch,'INV-7103','not_needed')
 }
 stage='separate provider connection outage'
 if(config.live){
  // This owned worker alone loses provider DNS connectivity; database access remains.
  execFileSync('docker',['exec','-u','0',config.worker,'python','-c',"open('/etc/hosts','a').write(chr(10)+'127.0.0.1 api.openai.com'+chr(10))"],{stdio:'pipe',timeout:15000})
 }else{
  execFileSync('docker',['exec',config.worker,'touch','/tmp/matching-offline-outage'],{stdio:'pipe',timeout:15000})
 }
 const outage=await upload('071 provider connection outage',row('r1','INV-7104','VEND-019','Synthetic Supply','12 Test Way'))
 await accepted(outage,1);await page.getByRole('link',{name:'View cases',exact:true}).click();await page.getByRole('button',{name:/Open INV-7104 /}).first().click()
 await expect(page.getByText('AI matching failed. The rule-based results are still available.',{exact:true})).toBeVisible()
 await page.getByText('AI usage details',{exact:true}).click()
 await expect(page.getByText(/^Failure:/)).toBeVisible()
 await page.screenshot({path:config.evidence+'/outage.png',fullPage:true})
 if(alias){
 stage='historical advice after owner correction and scoped reads'
 const base=`${config.origin}/api/v1/organizations/${alias.detail.organization_id}/cases/${alias.detail.id}`
 const current=await (await context.request.get(base)).json()
 const sources=await context.request.get(base+'/correction-sources?field=po_number')
 if(!sources.ok())throw Error('correction source discovery failed '+sources.status())
 const citation=(await sources.json()).items.find(c=>c.document_id&&(c.location_kind??'csv')==='csv')
 if(!citation)throw Error('correction source citation unavailable')
 const proof=await(await context.request.post(config.origin+'/api/v1/auth/csrf',{headers:{Origin:config.origin}})).json()
 const corrected=await context.request.post(base+'/corrections',{headers:{Origin:config.origin,'X-CSRF-Token':proof.csrf_token},data:{expected_case_version:current.version,idempotency_key:'071-correction',rationale:'Synthetic correction from original evidence.',fields:[{field:'po_number',replacement_raw:'PO-2',citation_ids:[citation.id]}]}})
 if(!corrected.ok()){
  const result=await corrected.json().catch(()=>({}))
  writeFileSync(config.evidence+'/correction-failure.json',JSON.stringify({status:corrected.status(),code:result.error?.code??result.code??'unknown'})+'\n')
  throw Error('correction failed '+corrected.status())
 }
 const historical=await(await context.request.get(base+'/matching-assistance')).json()
 if(historical.current!==false||historical.state!=='suggested')throw Error('historical advice identity lost')
 await page.goto(alias.pageUrl);await expect(page.getByText('Historical suggestion. Changed evidence needs a new analysis.',{exact:true})).toBeVisible()
 await page.screenshot({path:config.evidence+'/historical.png',fullPage:true})
 const missing=await context.request.get(`${config.origin}/api/v1/organizations/${alias.detail.organization_id}/cases/00000000-0000-4000-8000-000000000099/matching-assistance`)
 if(missing.status()!==404)throw Error('missing case read was not scoped')
 const foreign=await context.request.get(`${config.origin}/api/v1/organizations/00000000-0000-4000-8000-000000000098/cases/${alias.detail.id}/matching-assistance`)
 if(![403,404].includes(foreign.status()))throw Error('foreign recommendation read was not denied')
 }
 writeFileSync(config.evidence+'/browser-summary.json',JSON.stringify({mode:config.live?'live':'offline-sdk-mock',model:config.model,checks,outage:'provider connection failure displayed',payment_authority:false},null,2)+'\n')
 console.log('PASS 071 '+(config.live?'LIVE':'OFFLINE SDK mock')+(config.outageOnly?' separate browser connectivity-outage control':' real browser/tool persistence, abstention, exact control, citations and outage'))
}catch(error){console.error('071 browser stage failed:',stage);try{await page.screenshot({path:config.evidence+'/failure.png',fullPage:true})}catch{}throw error}
finally{await browser.close()}
