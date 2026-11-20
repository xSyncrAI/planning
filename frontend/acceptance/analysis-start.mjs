// Invoked only by the disposable 038 harness; no credentials or raw responses logged.
import {chromium,expect} from '@playwright/test'
import {readFileSync,mkdirSync} from 'node:fs'
import {execFileSync} from 'node:child_process'
const config=JSON.parse(readFileSync(process.env.XS_ANALYSIS_FIXTURE,'utf8'))
const browser=await chromium.launch({headless:true})
const context=await browser.newContext({viewport:{width:1440,height:1100}})
const page=await context.newPage();page.setDefaultTimeout(15000)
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
try{
 await page.goto(config.origin+'/login');await page.getByLabel('Email address',{exact:true}).fill('owner@alder-demo.test');await page.getByLabel('Password',{exact:true}).fill(config.passwords.alder)
 await page.getByRole('button',{name:'Sign in',exact:true}).click();await page.getByRole('link',{name:'Batches',exact:true}).waitFor()
 stage='real CSV upload and finalization'
 const invoice='source_invoice_record_id,invoice_number,supplier_id,supplier_name,remit_to_address,po_number,invoice_date,currency,tax,shipping,discount,invoice_total,line_number,po_line_number,item_code,quantity,unit,unit_price,line_amount\r\nrecord-1,INV-1,SUP-1,Synthetic,,PO-1,2026-11-19,USD,,,,40.00,1,1,ITEM-1,2,EA,20.00,40.00\r\n'
 const supplier='supplier_id,supplier_name,email_domain,remit_to_address\r\nSUP-1,Synthetic,,\r\n'
 const batch=await upload('Synthetic analysis 038',[{name:'invoice.csv',mimeType:'text/csv',buffer:Buffer.from(invoice)},{name:'supplier.csv',mimeType:'text/csv',buffer:Buffer.from(supplier)}])
 const deadline=Date.now()+90000
 while(!await page.getByRole('button',{name:'Start analysis',exact:true}).isEnabled()){
  if(Date.now()>deadline)throw Error('normalization readiness deadline')
  await page.waitForTimeout(1000);await page.getByRole('button',{name:'Refresh analysis readiness',exact:true}).click()
 }
 stage='response loss and receipt recovery'
 let calls=0
 await page.route('**/batches/*/analysis',async route=>{calls++;const response=await route.fetch();if(calls===1)await route.abort('failed');else await route.fulfill({response})})
 await page.getByRole('button',{name:'Start analysis',exact:true}).click();await page.getByText(/Queued for analysis/).waitFor()
 stage='API restart and receipt recovery'
 execFileSync('docker',['restart',config.api],{stdio:'pipe',timeout:60000})
 const recoveryDeadline=Date.now()+45000
 while(true){try{if((await context.request.get(config.origin+'/api/v1/auth/me')).status()===200)break}catch{}if(Date.now()>recoveryDeadline)throw Error('API recovery deadline');await page.waitForTimeout(500)}
 await page.reload();await page.getByText(/Queued for analysis/).waitFor();if(calls!==1)throw Error('duplicate browser submission')
 await expect(page.getByRole('link',{name:'View cases',exact:true})).toHaveAttribute('href','/review?batch_id='+batch)
 await page.getByRole('link',{name:'View cases',exact:true}).click();await page.getByRole('button',{name:/Open INV-1/}).waitFor();await page.goBack();await page.getByText(/Queued for analysis/).waitFor()
 mkdirSync(config.evidence,{recursive:true});await page.screenshot({path:config.evidence+'/queued-desktop.png',fullPage:true})
 await page.setViewportSize({width:390,height:844});await page.screenshot({path:config.evidence+'/queued-mobile.png',fullPage:true})
 if(!await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))throw Error('mobile overflow')
 pass('real normalized CSV start, response-loss/refresh recovery, scoped View cases and 390px layout')
 stage='deferred PDF readiness'
 await upload('Deferred PDF 038',[{name:'deferred.pdf',mimeType:'application/pdf',buffer:readFileSync(config.pdf)}])
 await page.getByText(/PDF extraction and TXT interpretation/).waitFor();await expect(page.getByRole('button',{name:'Start analysis',exact:true})).toBeDisabled()
 await page.screenshot({path:config.evidence+'/deferred-pdf.png',fullPage:true});pass('real deferred PDF blocks analysis without omission')
}catch{throw Error('038 browser acceptance failed at '+stage)}finally{await context.close();await browser.close()}
