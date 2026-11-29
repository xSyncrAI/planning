// Harness-owned real services; deterministic references require no paid calls.
import {chromium} from '@playwright/test'
import {readFileSync,mkdirSync,writeFileSync} from 'node:fs'
const cfg=JSON.parse(readFileSync(process.env.XS_ANALYSIS_FIXTURE,'utf8'))
const browser=await chromium.launch({headless:true})
const context=await browser.newContext({viewport:{width:1440,height:1100}})
let page=await context.newPage();page.setDefaultTimeout(20000)
page.on('response',r=>{if(r.status()>=400&&new URL(r.url()).pathname.startsWith('/api/'))console.log('CSV browser API status:',r.status(),new URL(r.url()).pathname)})
let stage='login'
async function upload(name,files){
 await page.goto(cfg.origin+'/batches')
 await page.getByRole('button',{name:'New batch',exact:true}).click()
 await page.getByLabel('Batch name',{exact:true}).fill(name)
 await page.getByRole('button',{name:'Create batch',exact:true}).click()
 const picker=page.waitForEvent('filechooser')
 await page.getByRole('button',{name:'Choose files',exact:true}).click()
 await (await picker).setFiles(files)
 await page.getByRole('button',{name:'Upload files',exact:true}).click()
 await page.getByText('Upload admitted. Follow the current security-validation status below.',{exact:true}).waitFor()
 const until=Date.now()+180000
 while(!await page.getByRole('button',{name:'Finalize intake',exact:true}).isEnabled()){
  if(Date.now()>until)throw Error('validation deadline')
  await page.waitForTimeout(1000)
  const refresh=page.getByRole('button',{name:'Refresh status',exact:true})
  if(await refresh.isEnabled())await refresh.click()
 }
 // Security may finish before normalization releases its publication locks.
 // Retry only the documented transient response, using the UI's retained key.
 for(let attempt=0;attempt<3;attempt++){
  await page.getByRole('button',{name:'Finalize intake',exact:true}).click()
  const response=page.waitForResponse(r=>r.url().endsWith('/finalize')&&r.request().method()==='POST')
  await page.getByRole('button',{name:'Confirm finalization',exact:true}).click()
  const result=await response
  if(result.ok())break
  console.log('Intake finalization response:',result.status(),(await result.json()).error?.code)
  if(result.status()!==503||attempt===2)throw Error('intake finalization refused')
  await page.waitForTimeout(3000)
  await page.getByRole('button',{name:'Refresh status',exact:true}).click()
 }
 await page.getByText(/Intake finalized at/).waitFor()
 return {url:page.url(),until}
}
try{
 mkdirSync(cfg.evidence,{recursive:true})
 await page.goto(cfg.origin+'/login')
 await page.getByLabel('Email address',{exact:true}).fill('owner@alder-demo.test')
 await page.getByLabel('Password',{exact:true}).fill(cfg.passwords.alder)
 await page.getByRole('button',{name:'Sign in',exact:true}).click()
 await page.getByRole('link',{name:'Batches',exact:true}).waitFor()
 let batchUrl,until
 if(cfg.resumeBatchUrl){
  stage='recover retained batch in a fresh browser'
  batchUrl=cfg.resumeBatchUrl
  const readiness=page.waitForResponse(r=>r.url().endsWith('/analysis-readiness')&&r.request().method()==='GET')
  await page.goto(batchUrl)
  const response=await readiness
  if(!response.ok())throw Error('retained batch readiness read failed: '+response.status())
  await page.screenshot({path:cfg.evidence+'/large-resumed-desktop.png',fullPage:true})
 }else{
  stage='upload four generated CSV files'
  const prepared=await upload('Large CSV acceptance 100 invoices',cfg.files)
  until=prepared.until
  while(!await page.getByRole('button',{name:'Start analysis',exact:true}).isEnabled()){
   if(Date.now()>until)throw Error('normalization/capability deadline')
   await page.waitForTimeout(1000)
   await page.getByRole('button',{name:'Refresh analysis readiness',exact:true}).click()
  }
  batchUrl=page.url()
  stage='start and persisted progress'
  await page.getByRole('button',{name:'Start analysis',exact:true}).click()
  await page.getByText(/Queued for analysis|Analysis running|Execution completed/).waitFor()
  await page.screenshot({path:cfg.evidence+'/large-queued-desktop.png',fullPage:true})
  await page.close();page=await context.newPage();page.setDefaultTimeout(20000)
  await page.goto(batchUrl)
 }
 // Total batch publication is separate from the unchanged 180-second child
 // execution limit. Keep the verifier finite on the four-GB local stack.
 until=Date.now()+3600000
 while(!await page.getByText('100 accepted reconciliation results · 0 awaiting outcome',{exact:true}).isVisible()){
  if(Date.now()>until)throw Error('accepted outcome deadline')
  if(await page.getByText(/Analysis has failures ·/).isVisible()||await page.getByText('Analysis could not finish for every case.',{exact:false}).isVisible())throw Error('case execution failure')
  await page.waitForTimeout(3000)
 }
 stage='desktop and mobile readback'
 await page.screenshot({path:cfg.evidence+'/large-completed-desktop.png',fullPage:true})
 await page.setViewportSize({width:390,height:844})
 if(!await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))throw Error('mobile overflow')
 await page.screenshot({path:cfg.evidence+'/large-completed-mobile.png',fullPage:false})
 await page.setViewportSize({width:1440,height:1100})
 await page.getByRole('link',{name:'View cases',exact:true}).click()
 const outcomes=page.waitForResponse(r=>r.url().endsWith('/check-outcomes')&&r.request().method()==='GET')
 await page.getByRole('button',{name:/Open .* /}).first().click()
 const outcomeResponse=await outcomes
 if(!outcomeResponse.ok())throw Error('case outcomes read failed: '+outcomeResponse.status())
 const outcomeData=await outcomeResponse.json()
 if(!outcomeData.coverage_available||!outcomeData.items.length||outcomeData.items.some(item=>item.sentence===null))throw Error('accepted case explanation coverage unavailable')
 await page.getByRole('region',{name:'Review next',exact:true}).waitFor()
 await page.screenshot({path:cfg.evidence+'/large-case-desktop.png',fullPage:true})
 await page.setViewportSize({width:390,height:844})
 if(!await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))throw Error('case mobile overflow')
 await page.screenshot({path:cfg.evidence+'/large-case-mobile.png',fullPage:false})
 stage='retained CSV run history'
 await page.setViewportSize({width:1440,height:1100})
 await page.getByRole('button',{name:'Analysis runs',exact:true}).click()
 await page.getByRole('button',{name:'Inspect run',exact:true}).first().click()
 const history=page.getByRole('region',{name:'Selected historical run',exact:true})
 await history.getByRole('button',{name:'Inputs',exact:true}).click()
 await history.getByRole('heading',{name:'Submitted input',exact:true}).waitFor()
 await page.screenshot({path:cfg.evidence+'/large-history-desktop.png',fullPage:false})
 stage='101 and 1000 invoice capacity boundaries'
 for(const count of [101,1000]){
  const originals=cfg.boundaryFiles
  const files=count===1000?originals:originals.map(path=>({
   name:path.split('/').pop(),mimeType:'text/csv',buffer:path.endsWith('/invoice.csv')?Buffer.from(readFileSync(path,'utf8').split(/\r?\n/).slice(0,102).join('\n')+'\n'):readFileSync(path)
  }))
  const uploaded=await upload(`Capacity boundary ${count}`,files)
  const batch=new URL(uploaded.url).pathname.split('/').pop()
  const base=`/api/v1/organizations/${cfg.organization}/batches/${batch}`
  let ready
  while(true){
   if(Date.now()>uploaded.until)throw Error('boundary normalization deadline')
   const observed=await page.evaluate(async url=>{const r=await fetch(url);return {status:r.status,value:await r.json()}},base+'/analysis-readiness')
   if([429,500,502,503,504].includes(observed.status)){await page.waitForTimeout(1000);continue}
   if(observed.status!==200||!Array.isArray(observed.value.reason_codes))throw Error('invalid boundary readiness')
   ready=observed.value
   if(ready.reason_codes.every(code=>['analysis_capacity_exceeded','csv_reference_capacity_exceeded','csv_byte_capacity_exceeded'].includes(code)))break
   await page.waitForTimeout(1000)
  }
  if(ready.allowed||ready.invoice_count!==count||ready.invoice_limit!==100)throw Error('incorrect boundary capacity')
  await page.getByRole('button',{name:'Refresh analysis readiness',exact:true}).click()
  await page.getByText(`This batch has ${count} invoices. Current analysis supports up to 100 invoices per batch. Your files are retained.`,{exact:true}).waitFor()
  if(await page.getByRole('button',{name:'Start analysis',exact:true}).isEnabled())throw Error('oversized Start enabled')
  const rejected=await page.evaluate(async ({base,ready})=>{
   const proof=await (await fetch('/api/v1/auth/csrf',{method:'POST'})).json()
   const response=await fetch(base+'/analysis',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':proof.csrf_token,'Idempotency-Key':crypto.randomUUID()},body:JSON.stringify({...ready.configuration,expected_context_generation:ready.expected_context_generation})})
   return {status:response.status,value:await response.json()}
  },{base,ready})
  if(rejected.status!==409||!['batch_not_ready','analysis_capacity_exceeded'].includes(rejected.value.error?.code))throw Error('oversized submission was not refused')
  await page.screenshot({path:cfg.evidence+`/boundary-${count}.png`,fullPage:true})
 }
 writeFileSync(cfg.evidence+'/large-browser-result.json',JSON.stringify({batchUrl,accepted:100,providerCalls:0,rejectedInvoiceCounts:[101,1000]}))
 console.log('PASS browser: real 100-invoice upload, normalization, finalized admission, closed-page recovery and desktop/mobile accepted readback')
}catch(error){
 await page.screenshot({path:cfg.evidence+'/failure.png',fullPage:true}).catch(()=>{})
 writeFileSync(cfg.evidence+'/failure-stage.txt',stage)
 console.error('Large CSV browser failed at stage:',stage,error.message)
 throw error
}finally{await browser.close()}
