// Real owner/browser/services. Provider mode is explicit; labels never enter inputs.
import {chromium,expect} from '@playwright/test'
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs'
import {execFileSync} from 'node:child_process'
const config=JSON.parse(readFileSync(process.env.XS_EXTRACTION_FIXTURE,'utf8'))
const browser=await chromium.launch({headless:true})
const context=await browser.newContext({viewport:{width:1440,height:1100}})
let page=await context.newPage();page.setDefaultTimeout(25000)
let stage='login';const checks=[]
const csv=(name,text)=>({name,mimeType:'text/csv',buffer:Buffer.from(text)})
const references=()=>[
 csv('suppliers.csv','supplier_id,supplier_name,email_domain,remit_to_address\r\nSUP-1,Synthetic Supply,,12 Test Way\r\n'),
 csv('orders.csv','po_number,supplier_id,po_date,currency,po_line_number,item_code,description,ordered_quantity,unit,unit_price\r\n'+Array.from({length:5},(_,i)=>`PO-1,SUP-1,2026-10-01,USD,${i+1},IT${i+1},Synthetic component,100,EA,10\r\n`).join('')),
 csv('receipts.csv','receipt_id,receipt_line_id,receipt_date,supplier_id,po_number,po_line_number,item_code,received_quantity,unit\r\n'+Array.from({length:5},(_,i)=>`R-1,${i+1},2026-10-02,SUP-1,PO-1,${i+1},IT${i+1},100,EA\r\n`).join('')),
]
const invoice=()=>csv('invoice.csv','source_invoice_record_id,invoice_number,supplier_id,supplier_name,remit_to_address,po_number,invoice_date,currency,tax,shipping,discount,invoice_total,line_number,po_line_number,item_code,quantity,unit,unit_price,line_amount\r\ncsv-1,INV-CSV,SUP-1,Synthetic Supply,12 Test Way,PO-1,2026-10-01,USD,0,0,0,20,1,1,IT1,2,EA,10,20\r\n')
const docker=(...args)=>execFileSync('docker',args,{stdio:'pipe',timeout:20000})
async function upload(name,filename,{mixed=false,lost=false,pending=false}={}){
 await page.goto(config.origin+'/batches');await page.getByRole('button',{name:'New batch',exact:true}).click()
 await page.getByLabel('Batch name',{exact:true}).fill(name);await page.getByRole('button',{name:'Create batch',exact:true}).click()
 const picker=page.waitForEvent('filechooser');await page.getByRole('button',{name:'Choose files',exact:true}).click()
 await(await picker).setFiles([{name:'invoice.pdf',mimeType:'application/pdf',buffer:readFileSync(config.pdfs+'/'+filename)},...(mixed?[invoice()]:[]),...references()])
 await page.getByRole('button',{name:'Upload files',exact:true}).click();await page.getByText('Upload admitted. Follow the current security-validation status below.',{exact:true}).waitFor()
 const until=Date.now()+180000
 while(!await page.getByRole('button',{name:'Finalize intake',exact:true}).isEnabled()){
  if(Date.now()>until)throw Error('validation deadline')
  await page.waitForTimeout(1000);const refresh=page.getByRole('button',{name:'Refresh status',exact:true});if(await refresh.isEnabled())await refresh.click()
 }
 await page.getByRole('button',{name:'Finalize intake',exact:true}).click();await page.getByRole('button',{name:'Confirm finalization',exact:true}).click();await page.getByText(/Intake finalized at/).waitFor()
 while(!await page.getByRole('button',{name:'Start analysis',exact:true}).isEnabled()){
  if(Date.now()>until)throw Error('preparation/capability deadline')
  await page.waitForTimeout(1000);await page.getByRole('button',{name:'Refresh analysis readiness',exact:true}).click()
 }
 const url=page.url();let sent=0
 if(pending)docker('pause',config.worker)
 if(lost)await page.route('**/api/v1/organizations/*/batches/*/analysis',async route=>{sent++;await route.fetch();await route.abort('failed')})
 try{
  await page.getByRole('button',{name:'Start analysis',exact:true}).click()
  if(lost){await page.getByText(/response was not confirmed|outcome is unconfirmed|could not be confirmed|uncertain|unconfirmed/i).first().waitFor();await page.unroute('**/api/v1/organizations/*/batches/*/analysis');await page.reload()}
  await page.getByText(/Queued for analysis|Analysis running|Execution completed/).first().waitFor()
  if(pending){
   await page.getByRole('link',{name:'View cases',exact:true}).click()
   const pendingCase=page.getByRole('button',{name:/Open case /i}).first()
   await pendingCase.focus();await page.keyboard.press('Enter')
   await expect(page).toHaveURL(/\/review\/[0-9a-f-]+$/)
   await expect(page.getByText('Invoice fields are unknown until analysis finishes.',{exact:true})).toBeVisible()
   await page.screenshot({path:config.evidence+'/pending.png',fullPage:true})
  }
 }finally{if(pending)docker('unpause',config.worker)}
 if(lost&&sent!==1)throw Error('lost response minted another Start command')
 return url
}
async function accepted(url,count){await page.goto(url);await expect(page.getByText(new RegExp(`${count} accepted reconciliation result`))).toBeVisible({timeout:180000})}
async function inspect(url,count,unknown=false){
 await accepted(url,count);await page.getByRole('link',{name:'View cases',exact:true}).click()
 const response=page.waitForResponse(r=>/\/api\/v1\/organizations\/[^/]+\/cases\/[^/?]+$/.test(r.url())&&r.request().method()==='GET')
 await page.getByRole('button',{name:unknown?/Open case /i:/Open INV-1 /}).first().click()
 const detail=await(await response).json();await page.getByRole('heading',{name:'PDF extraction',exact:true}).waitFor()
 const source=await context.request.get(config.origin+detail.extraction_url+'?limit=100');if(!source.ok())throw Error('extraction read '+source.status())
 const extraction=await source.json()
 checks.push({case_id:detail.id,input_revision:detail.input_revision,status:detail.status,metadata:extraction.metadata})
 return {detail,extraction,url:page.url()}
}
async function rerun(current){
 const before=current.detail.accepted_analysis.id
 await page.goto(current.url);await page.getByRole('button',{name:'Check rerun readiness',exact:true}).click();await page.getByRole('button',{name:'Rerun checks',exact:true}).click()
 await expect(page.getByText(/queued|Queued/).first()).toBeVisible()
 let detail;const end=Date.now()+180000
 do{const response=await context.request.get(`${config.origin}/api/v1/organizations/${current.detail.organization_id}/cases/${current.detail.id}`);detail=await response.json();if(detail.accepted_analysis?.current&&detail.accepted_analysis.id!==before)break;await page.waitForTimeout(1000)}while(Date.now()<end)
 if(!detail.accepted_analysis?.current||detail.accepted_analysis.id===before)throw Error('rerun acceptance deadline')
 await page.reload();const extraction=await(await context.request.get(config.origin+detail.extraction_url+'?limit=100')).json()
 return {detail,extraction,url:page.url()}
}
try{
 mkdirSync(config.evidence,{recursive:true})
 await page.goto(config.origin+'/login');await page.getByLabel('Email address',{exact:true}).fill('owner@alder-demo.test');await page.getByLabel('Password',{exact:true}).fill(config.passwords.alder);await page.getByRole('button',{name:'Sign in',exact:true}).click();await page.getByRole('link',{name:'Batches',exact:true}).waitFor()
 if(!config.outageOnly){
  stage='mixed PDF/CSV Start and lost-response recovery'
  const batch=await upload('072 mixed PDF and CSV','classic.pdf',{mixed:true,lost:true,pending:true})
  const clean=await inspect(batch,2)
  if(clean.extraction.metadata.state!=='completed'||clean.detail.status!=='auto_cleared')throw Error('clean mixed PDF not independently cleared')
  const number=clean.extraction.items.find(f=>f.field_path==='header.invoice_number')
  if(number.original_value!=='INV-1'||number.value!=='INV-1'||number.citations[0].page!==1)throw Error('untrusted original field')
  const quote=page.getByRole('button',{name:/Page 1 quote:.*invoice number/i}).first();await quote.focus();await page.keyboard.press('Enter');await expect(page.getByRole('dialog',{name:'Exact PDF source quote'})).toBeVisible();await expect(page.getByRole('dialog').getByText('INV-1',{exact:true})).toBeVisible();await page.getByRole('button',{name:'Close quote',exact:true}).click()
  await page.getByRole('button',{name:'View original PDF',exact:true}).click();await expect(page.getByTitle('Original PDF evidence')).toBeVisible();await page.getByRole('button',{name:'Close PDF',exact:true}).click()
  await page.screenshot({path:config.evidence+'/completed.png',fullPage:true})
  stage='worker restart and cached rerun'
  docker('restart',config.worker);const cached=await rerun(clean)
  if(cached.extraction.metadata.extraction_id!==clean.extraction.metadata.extraction_id||cached.detail.input_revision!==clean.detail.input_revision)throw Error('cached extraction identity changed')
  checks.push({control:'restart-cached-rerun',extraction_id:cached.extraction.metadata.extraction_id,analysis_id:cached.detail.accepted_analysis.id})
  stage='missing tax and five stable lines'
  const missing=await inspect(await upload('072 missing tax','five-missing-tax.pdf'),1)
  const tax=missing.extraction.items.find(f=>f.field_path==='header.tax')
  if(missing.detail.status!=='awaiting_review'||tax.value!==null||tax.original_classification!=='missing'||missing.detail.lines.items.length!==5)throw Error('missing tax fabricated or lines omitted')
  await page.screenshot({path:config.evidence+'/missing-tax.png',fullPage:true})
 }
 stage='controlled provider outage'
 if(config.live)docker('exec','-u','0',config.worker,'python','-c',"open('/etc/hosts','a').write(chr(10)+'127.0.0.1 api.openai.com'+chr(10))")
 else docker('exec',config.worker,'touch','/tmp/extraction-offline-outage')
 const outage=await inspect(await upload('072 controlled provider outage','classic.pdf'),1,true)
 if(outage.extraction.metadata.state!=='transient_failed'||outage.detail.status!=='awaiting_review'||outage.detail.invoice_number!==null)throw Error('outage did not retain unknown fields')
 await expect(page.getByText(/temporary service failure/)).toBeVisible();await page.screenshot({path:config.evidence+'/outage.png',fullPage:true})
 if(!config.live){
  stage='explicit owner transient recovery'
  docker('exec',config.worker,'rm','/tmp/extraction-offline-outage');const recovered=await rerun(outage)
  if(recovered.extraction.metadata.state!=='completed'||recovered.extraction.metadata.extraction_id===outage.extraction.metadata.extraction_id)throw Error('owner transient generation not recovered')
  checks.push({control:'explicit-owner-transient-recovery',original:outage.extraction.metadata.extraction_id,recovered:recovered.extraction.metadata.extraction_id})
  stage='crash after reserved SDK dispatch'
  docker('exec',config.worker,'touch','/tmp/extraction-offline-indeterminate')
  const crashBatch=await upload('072 indeterminate dispatch','classic.pdf')
  const deadline=Date.now()+45000
  while(true){try{docker('exec',config.worker,'test','-f','/tmp/extraction-offline-dispatched');break}catch{if(Date.now()>deadline)throw Error('dispatch marker deadline');await page.waitForTimeout(300)}}
  docker('kill','--signal','KILL',config.worker);docker('start',config.worker)
  const uncertain=await inspect(crashBatch,1,true)
  if(uncertain.extraction.metadata.state!=='indeterminate'||uncertain.detail.invoice_number!==null)throw Error('crashed dispatch redispatched or misrepresented')
  const held=await rerun(uncertain)
  if(held.extraction.metadata.extraction_id!==uncertain.extraction.metadata.extraction_id||held.extraction.metadata.state!=='indeterminate')throw Error('owner rerun repeated indeterminate call')
  await expect(page.getByText('A dispatched call has no confirmed result. It is retained for explicit recovery and will not be sent again automatically.',{exact:true})).toBeVisible()
  await page.screenshot({path:config.evidence+'/indeterminate.png',fullPage:true})
  checks.push({control:'indeterminate-no-redispatch',extraction_id:held.extraction.metadata.extraction_id})
 }
 writeFileSync(config.evidence+'/browser-summary.json',JSON.stringify({mode:config.live?'live':'offline-sdk-mock',checks,outage:config.live?'controlled provider DNS/connectivity failure; not a provider service incident':'injected SDK 503; no paid calls',payment_authority:false},null,2)+'\n')
 console.log('PASS 072 '+(config.live?'LIVE':'OFFLINE SDK mock')+' real browser, guarded PDF persistence, sources and recovery')
}catch(error){console.error('072 browser stage failed:',stage);try{await page.screenshot({path:config.evidence+'/failure.png',fullPage:true})}catch{}throw error}
finally{await browser.close()}
