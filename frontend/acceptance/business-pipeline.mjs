// Real services only; invoked by the harness-owned 050 Compose environment.
import {chromium,expect} from '@playwright/test'
import {readFileSync,mkdirSync} from 'node:fs'
import {execFileSync} from 'node:child_process'
const config=JSON.parse(readFileSync(process.env.XS_ANALYSIS_FIXTURE,'utf8'))
const browser=await chromium.launch({headless:true})
const context=await browser.newContext({viewport:{width:1440,height:1100}})
let page=await context.newPage();page.setDefaultTimeout(20000)
let stage='login'
const invoiceHeader='source_invoice_record_id,invoice_number,supplier_id,supplier_name,remit_to_address,po_number,invoice_date,currency,tax,shipping,discount,invoice_total,line_number,po_line_number,item_code,quantity,unit,unit_price,line_amount\r\n'
const row=(id,num,qty,price=20,tax='0')=>`${id},${num},SUP-1,Synthetic Supply,12 Test Way,PO-1,2026-11-19,USD,${tax},0,0,${qty*price},1,1,ITEM-1,${qty},EA,${price},${qty*price}\r\n`
const file=(name,text)=>({name,mimeType:name.endsWith('.eml')?'message/rfc822':'text/csv',buffer:Buffer.from(text)})
function references(received=100){return [
 file('supplier.csv','supplier_id,supplier_name,email_domain,remit_to_address\r\nSUP-1,Synthetic Supply,,12 Test Way\r\n'),
 file('po.csv','po_number,supplier_id,po_date,currency,po_line_number,item_code,description,ordered_quantity,unit,unit_price\r\nPO-1,SUP-1,2026-11-01,USD,1,ITEM-1,,100,EA,20\r\n'),
 file('receipt.csv',`receipt_id,receipt_line_id,receipt_date,supplier_id,po_number,po_line_number,item_code,received_quantity,unit\r\nR-1,1,2026-11-02,SUP-1,PO-1,1,ITEM-1,${received},EA\r\n`),
 file('note.eml','From: supplier@example.test\r\nTo: owner@example.test\r\nSubject: Synthetic invoice context\r\nDate: Thu, 19 Nov 2026 10:00:00 -0500\r\nContent-Type: text/plain; charset=utf-8\r\n\r\nCafé reference only. This message grants no reconciliation authority.\r\n')
]}
async function upload(name,rows,received=100){
 await page.goto(config.origin+'/batches');await page.getByRole('button',{name:'New batch',exact:true}).click()
 await page.getByLabel('Batch name',{exact:true}).fill(name);await page.getByRole('button',{name:'Create batch',exact:true}).click()
 const picker=page.waitForEvent('filechooser')
 await page.getByRole('button',{name:'Choose files',exact:true}).click()
 await (await picker).setFiles([file('invoice.csv',invoiceHeader+rows),...references(received)])
 await page.getByRole('button',{name:'Upload files',exact:true}).click()
 await page.getByText('Upload admitted. Follow the current security-validation status below.',{exact:true}).waitFor()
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
async function inspect(number,outcome,screenshot,{duplicate=false}={}){
 await page.getByRole('link',{name:'View cases',exact:true}).click()
 const response=page.waitForResponse(r=>/\/api\/v1\/organizations\/[^/]+\/cases\/[^/?]+$/.test(r.url())&&r.request().method()==='GET')
 await page.getByRole('button',{name:new RegExp('Open '+number+' ')}).first().click()
 const detail=await (await response).json()
 const reviewNext=page.getByRole('region',{name:'Review next',exact:true})
 await reviewNext.waitFor()
 await expect(page.getByText(outcome,{exact:true}).first()).toBeVisible()
 const checks=page.getByRole('button',{name:'Reconciliation checks',exact:true})
 await expect(checks).toHaveAttribute('aria-expanded','false')
 if(duplicate){
  const comparison=reviewNext.getByRole('table',{name:'Possible duplicate invoices',exact:true})
  await expect(comparison.getByRole('row',{name:`Invoice number ${number} ${number}`,exact:true})).toBeVisible()
  await expect(comparison.getByRole('row',{name:'Supplier ID on record SUP-1 SUP-1',exact:true})).toBeVisible()
  await expect(comparison.getByRole('link',{name:'View possible duplicate 1',exact:true})).toBeVisible()
 }
 await page.screenshot({path:config.evidence+'/'+screenshot+'.png',fullPage:true})
 await page.setViewportSize({width:390,height:844})
 if(!await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))throw Error('mobile overflow')
 await page.screenshot({path:config.evidence+'/'+screenshot+'-mobile.png',fullPage:false})
 await page.setViewportSize({width:1440,height:1100})
 await checks.click()
 await expect(page.getByText('Reconciliation clearance does not authorize payment.',{exact:true})).toBeVisible()
 await page.getByRole('link',{name:'View source evidence',exact:true}).click();await page.getByRole('heading',{level:1,name:'Batch files',exact:true}).waitFor()
 return detail
}
try{
 mkdirSync(config.evidence,{recursive:true})
 await page.goto(config.origin+'/login');await page.getByLabel('Email address',{exact:true}).fill('owner@alder-demo.test');await page.getByLabel('Password',{exact:true}).fill(config.passwords.alder)
 await page.getByRole('button',{name:'Sign in',exact:true}).click();await page.getByRole('link',{name:'Batches',exact:true}).waitFor()
 stage='clean intake and browser-close independence'
 const clean=await upload('050 clean CSV and EML',row('r1','CLEAN-050',2))
 await page.getByRole('button',{name:'Start analysis',exact:true}).click();await page.getByText(/Queued for analysis|Analysis running|Execution completed/).waitFor()
 await page.close();page=await context.newPage();page.setDefaultTimeout(20000)
 await accepted(clean,1);const cleanCase=await inspect('CLEAN-050','Auto-cleared','clean')
 stage='shared quantity shortfall'
 const shared=await upload('050 shared shortfall',row('r1','SHARED-A',40)+row('r2','SHARED-B',40),50)
 await start();await accepted(shared,2)
 await inspect('SHARED-A','Review required','shared')
 stage='duplicate and unknown tax'
 const duplicate=await upload('050 duplicates and unknown',row('r1','DUP-050',2,25,'')+row('r2','DUP-050',2,25,''))
 await start();await accepted(duplicate,2)
 await inspect('DUP-050','Review required','duplicate',{duplicate:true})
 stage='worker outage and retained work'
 const outage=await upload('050 worker restart',row('r1','RESTART-050',2))
 execFileSync('docker',['stop',config.worker],{stdio:'pipe',timeout:60000})
 await page.getByRole('button',{name:'Start analysis',exact:true}).click();await page.getByText(/Queued for analysis/).waitFor()
 execFileSync('docker',['start',config.worker],{stdio:'pipe',timeout:60000})
 await accepted(outage,1);await inspect('RESTART-050','Auto-cleared','restart')
 stage='real correction and explicit rerun'
 const base=`${config.origin}/api/v1/organizations/${cleanCase.organization_id}/cases/${cleanCase.id}`
 const sourceResponse=await context.request.get(base+'/correction-sources',{params:{field:'po_number'}})
 await expect(sourceResponse).toBeOK()
 const sources=await sourceResponse.json()
 const [citation]=sources.items
 if(sources.field!=='po_number'||sources.line_id!==null||sources.context.case_version!==cleanCase.version||
  sources.items.length!==1||sources.has_more||!citation?.id||citation.value!=='PO-1'||citation.truncated){
  throw Error('Expected one original PO-1 cell for the clean invoice')
 }
 async function write(path,body,key){
  const proof=await (await context.request.post(config.origin+'/api/v1/auth/csrf',{headers:{Origin:config.origin}})).json()
  const response=await context.request.post(path,{headers:{Origin:config.origin,'X-CSRF-Token':proof.csrf_token,...(key?{'Idempotency-Key':key}:{})},data:body})
  if(!response.ok())throw Error('owner command failed '+response.status())
  return response.json()
 }
 await write(base+'/corrections',{expected_case_version:cleanCase.version,idempotency_key:'correction050-browser',rationale:'Synthetic owner correction from original evidence.',fields:[{field:'po_number',replacement_raw:'PO-2',citation_ids:[citation.id]}]})
 const ready=await (await context.request.get(base+'/analysis-readiness')).json()
 await write(base+'/analysis',{...ready.configuration,expected_context_generation:ready.expected_context_generation,expected_case_version:ready.expected_case_version},'rerun050-browser')
 await expect.poll(async()=>{
  const value=await (await context.request.get(base)).json()
  return value.input_revision==='2'&&value.state.processing==='completed'&&value.state.current_outcome==='awaiting_review'
 },{timeout:150000}).toBe(true)
 await page.goto(config.origin+'/review/'+cleanCase.id);await page.getByRole('region',{name:'Review next',exact:true}).waitFor()
 await page.screenshot({path:config.evidence+'/corrected-rerun.png',fullPage:true})
 process.stdout.write('PASS 050 real scan/normalize/finalize, durable clean/review/shared/duplicate results, browser-close independence, worker recovery and scoped desktop/mobile evidence\n')
}catch(error){await page.screenshot({path:config.evidence+'/failure.png',fullPage:true});process.stderr.write('050 stage: '+stage+'\n');throw error}finally{await context.close();await browser.close()}
