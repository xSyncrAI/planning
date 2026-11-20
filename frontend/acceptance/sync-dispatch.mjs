// Invoked only by the disposable 038 harness; no credentials or raw responses logged.
import {chromium,expect} from '@playwright/test'
import {readFileSync,mkdirSync} from 'node:fs'
import {execFileSync} from 'node:child_process'
const config=JSON.parse(readFileSync(process.env.XS_ANALYSIS_FIXTURE,'utf8'))
const browser=await chromium.launch({headless:true})
let context=await browser.newContext({viewport:{width:1440,height:1100}})
let page=await context.newPage();page.setDefaultTimeout(15000)
let stage='login'
const pass=s=>process.stdout.write('PASS '+s+'\n')
async function upload(name,files){
 await page.goto(config.origin+'/batches');await page.getByRole('button',{name:'New batch',exact:true}).click()
 await page.getByLabel('Batch name',{exact:true}).fill(name);await page.getByRole('button',{name:'Create batch',exact:true}).click()
 await page.getByRole('heading',{level:1,name:'Batch files',exact:true}).waitFor()
 await page.getByLabel('Choose evidence files').setInputFiles(files)
 await page.getByRole('button',{name:'Upload files',exact:true}).click()
 await page.getByText('Upload admitted. Follow the current security-validation status below.',{exact:true}).waitFor()
 const deadline=Date.now()+150000
 while(!await page.getByRole('button',{name:'Finalize intake',exact:true}).isEnabled()){
  if(Date.now()>deadline)throw Error('validation deadline')
  await page.waitForTimeout(1000);const refresh=page.getByRole('button',{name:'Refresh status',exact:true});if(await refresh.isEnabled())await refresh.click()
 }
 await page.getByRole('button',{name:'Finalize intake',exact:true}).click();await page.getByRole('button',{name:'Confirm finalization',exact:true}).click()
 await page.getByText(/Intake finalized at/).waitFor()
 return page.url().split('/').at(-1)
}
async function login(){
 await page.goto(config.origin+'/login');await page.getByLabel('Email address',{exact:true}).fill('owner@alder-demo.test');await page.getByLabel('Password',{exact:true}).fill(config.passwords.alder)
 await page.getByRole('button',{name:'Sign in',exact:true}).click();await page.getByRole('link',{name:'Batches',exact:true}).waitFor()
}
try{
 await login()
 stage='real owner CSV intake'
 const header='source_invoice_record_id,invoice_number,supplier_id,supplier_name,remit_to_address,po_number,invoice_date,currency,tax,shipping,discount,invoice_total,line_number,po_line_number,item_code,quantity,unit,unit_price,line_amount\r\n'
 const count=config.mode==='peer'?3:1
 const invoice=header+Array.from({length:count},(_,i)=>`record-${i+1},INV-${i+1},SUP-1,Synthetic,,PO-1,2026-11-19,USD,,,,40.00,1,1,ITEM-1,2,EA,20.00,40.00\r\n`).join('')
 const supplier='supplier_id,supplier_name,email_domain,remit_to_address\r\nSUP-1,Synthetic,,\r\n'
 const batch=await upload('Synthetic dispatch 039 '+config.mode,[{name:'invoice.csv',mimeType:'text/csv',buffer:Buffer.from(invoice)},{name:'supplier.csv',mimeType:'text/csv',buffer:Buffer.from(supplier)}])
 const deadline=Date.now()+90000
 while(!await page.getByRole('button',{name:'Start analysis',exact:true}).isEnabled()){
  if(Date.now()>deadline)throw Error('normalization readiness deadline')
  await page.waitForTimeout(1000);await page.getByRole('button',{name:'Refresh analysis readiness',exact:true}).click()
 }
 await page.getByRole('button',{name:'Start analysis',exact:true}).click()
 await page.getByRole('link',{name:'View cases',exact:true}).waitFor()
 if(config.mode==='peer'){
  stage='running state and restart'
  await page.getByText(/Analysis running/).waitFor({timeout:60000})
  mkdirSync(config.evidence,{recursive:true});await page.screenshot({path:config.evidence+'/running-desktop.png',fullPage:true})
  execFileSync('docker',['restart',config.sync,config.peer],{stdio:'pipe',timeout:60000})
 }
 stage='browser closed during processing'
 await context.close()
 await new Promise(resolve=>setTimeout(resolve,3000))
 context=await browser.newContext({viewport:{width:1440,height:1100}});page=await context.newPage();page.setDefaultTimeout(15000)
 await login();await page.goto(config.origin+'/batches/'+batch)
 if(config.mode==='unavailable'){
  await page.getByText(/Analysis is unavailable for this batch/).waitFor({timeout:60000})
 }else{
  await page.getByText(/0 pending · 0 running · 2 failed · 1 completed/).waitFor({timeout:100000})
  await page.getByText(/1 completed result\(s\) await an accepted business outcome/).waitFor()
 }
 await expect(page.getByRole('link',{name:'View cases',exact:true})).toHaveAttribute('href','/review?batch_id='+batch)
 mkdirSync(config.evidence,{recursive:true});await page.screenshot({path:config.evidence+'/'+config.mode+'-desktop.png',fullPage:true})
 await page.setViewportSize({width:390,height:844});await page.screenshot({path:config.evidence+'/'+config.mode+'-mobile.png',fullPage:true})
 if(!await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))throw Error('mobile overflow')
 pass('039 '+config.mode+' actual persisted processing, browser-close independence and scoped navigation')
}catch{throw Error('039 browser acceptance failed at '+stage)}finally{await context.close();await browser.close()}
