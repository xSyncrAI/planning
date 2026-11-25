// Production-build visual review; synthetic API fixtures, no provider calls.
import {chromium,expect} from '@playwright/test'
import {readFileSync,mkdirSync,writeFileSync} from 'node:fs'
const origin='http://127.0.0.1:5192',out='../tasks/evidence/xSyncrAI-073';mkdirSync(out,{recursive:true})
const org='20000000-0000-4000-8000-000000000001',id='30000000-0000-4000-8000-000000000001'
const profile={user:{id,display_name:'Synthetic Owner',email:'owner@example.test'},expires_at:'2099-01-01T00:00:00Z',memberships:[{organization_id:org,organization_name:'Synthetic organization',role:'owner'}]}
const row={id,organization_id:org,batch_id:id,source_record_id:id,document_id:id,created_at:'2026-11-24T00:00:00Z',business_pack_id:'procure_to_pay',pack_version:'1',input_revision:'1',version:'1',status:'pending',invoice_number:'INV-1',supplier_id:'SUP-1',supplier_name:'Synthetic supplier',po_number:'PO-1',invoice_total:'1500',currency:'USD',discrepancy:null,state:{processing:'not_started',analysis_freshness:null,current_outcome:'pending',last_accepted_outcome:null,can_close:false}}
const doc={id,filename:'synthetic-invoice.csv',ordinal:0,byte_count:100,state:'validated',failure_code:null,validation:{state:'succeeded',detected_profile:'csv',reason:null},normalization:{state:'succeeded',reason:null}}
const summary=JSON.parse(readFileSync('contracts/releases/9.2.1/examples/summary.json','utf8')).find(e=>e.name==='empty-organization').value;summary.scope.organization_id=org
const browser=await chromium.launch({headless:true});const results=[]
try{for(const width of [1440,390]){
 const context=await browser.newContext({viewport:{width,height:1000},reducedMotion:'reduce'}),page=await context.newPage();page.setDefaultTimeout(8000);let signedIn=false,outage=false
 await page.route('**/api/**',async route=>{
  const p=new URL(route.request().url()).pathname;let value={items:[],next_cursor:null,next_url:null},status=200
  if(p.endsWith('/auth/me')){value=signedIn?profile:{error:{code:'unauthenticated'}};status=signedIn?200:401}
  else if(p.endsWith('/auth/csrf'))value={csrf_token:'a'.repeat(43)}
  else if(outage){status=503;value={}}
  else if(p.endsWith('/summary'))value=summary
  else if(p.endsWith('/cases/'+id))value={...row,accepted_analysis:{id:'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',current:true,graph_version:'business-pipeline-v1'}}
  else if(p.endsWith('/explanation'))value={organization_id:org,case_id:id,analysis_id:'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',current:true,items:[{id:'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',check_type:'receipt_coverage',scope:'line',result:'unable_to_evaluate',compared:{eligible_receipts:null},incomplete:false,sentence:'Receipt coverage could not be evaluated. '+('Required evidence must be inspected before recording a decision. '.repeat(8)),sentence_url:`/api/v1/organizations/${org}/cases/${id}/values/explanations/bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb`}],next_url:null}
  else if(p.endsWith('/lines'))value={context:{input_revision:'1',case_version:'1',accepted_result_id:'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',analysis_current:true},items:[{id,line_id:id,line_number:1,po_line_number:1,item_code:'SYNTHETIC-ITEM',quantity:'30',unit:'EA',unit_price:'50',line_amount:'1500'}],next_cursor:null,next_url:null}
  else if(p.endsWith('/content')){await route.fulfill({status:200,contentType:'text/csv',headers:{'Content-Disposition':'attachment; filename="synthetic.csv"','Content-Length':String(Buffer.byteLength('invoice_number,quantity\nINV-SYNTHETIC,30\n'))},body:'invoice_number,quantity\nINV-SYNTHETIC,30\n'});return}
  else if(p.endsWith('/cases'))value={items:[row],next_cursor:null,next_url:null}
  else if(p.endsWith('/documents'))value={items:[{...doc,organization_id:org,batch_id:id,batch_name:'Synthetic batch',created_at:row.created_at,disposition:'unfinalized'}],next_cursor:null}
  else if(p.endsWith('/batches/'+id))value={id,organization_id:org,name:'Synthetic batch',state:'staging',intakes:[{id,state:'admitted',documents:[doc],attempts:[]}],finalization:null}
  else if(p.endsWith('/batches'))value={items:[],next_cursor:null}
  else {status=404;value={}}
  await route.fulfill({status,contentType:'application/json',body:JSON.stringify(value)})
 })
 async function capture(name){await page.evaluate(()=>scrollTo(0,0));await page.screenshot({animations:'disabled',path:`${out}/${name}-${width}.png`,fullPage:true});const fits=await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth);expect(fits,`${name} overflow`).toBe(true);results.push({name,width,noPageOverflow:fits,computed:await page.evaluate(()=>({canvas:getComputedStyle(document.body).backgroundColor,controls:[...document.querySelectorAll('button')].slice(0,8).map(el=>({label:el.textContent,color:getComputedStyle(el).color,background:getComputedStyle(el).backgroundColor,outline:getComputedStyle(el).outlineColor}))}))})}
 await page.goto(origin+'/login');await page.getByLabel('Email address',{exact:true}).waitFor();await page.getByRole('button',{name:'Sign in',exact:true}).focus();await capture('login-focus')
 await page.goto(origin+'/reset-password');await page.getByRole('alert').first().waitFor();await capture('account-feedback');signedIn=true
 for(const [path,name,ready] of [['/overview','overview','Where attention is needed'],['/evaluation','evaluation','Evaluation'],['/evidence','evidence','Evidence library'],['/review','queue','Review queue'],['/batches/'+id,'batch','Batch files'],['/review/'+id,'case','Case inspection']]){
  await page.goto(origin+path);await page.getByRole('heading',{name:ready,exact:true}).first().waitFor();await page.locator('main [aria-busy="false"]').first().waitFor({timeout:1000}).catch(()=>{});await capture(name)
  if(name==='case'){
   await page.getByRole('button',{name:'Reconciliation checks',exact:true}).click()
   await page.getByRole('button',{name:'Technical details: Goods received check',exact:true}).last().click()
   await capture('case-explanation');await page.getByRole('button',{name:'Prepare a correction',exact:true}).click();await capture('case-correction')
  }
 }
 await page.goto(origin+'/batches');await page.getByRole('button',{name:'New batch',exact:true}).click();await page.getByRole('dialog').waitFor();await capture('create-dialog');await page.keyboard.press('Escape');await expect(page.getByRole('dialog')).toHaveCount(0)
 if(width===390){await page.getByRole('button',{name:'Open navigation menu'}).click();await page.getByRole('button',{name:'Close navigation menu'}).focus();await capture('navigation-focus');await page.keyboard.press('Escape');await expect(page.getByRole('button',{name:'Close navigation menu'})).toHaveCount(0)}
 outage=true;await page.goto(origin+'/overview');await page.getByRole('alert').first().waitFor();await capture('overview-error');outage=false;await page.goto(origin+'/theme-preview/acceptance/theme-preview.html');await page.getByRole('dialog').waitFor();await capture('processing-component-preview');await page.goto(origin+'/theme-preview/acceptance/theme-preview.html?source');await page.getByRole('dialog').waitFor();await page.getByRole('table').waitFor();await capture('source-component-preview')
 await context.close()
}writeFileSync(out+'/browser-results.json',JSON.stringify(results,null,2)+'\n');console.log(`Passed ${results.length} fixture visual states.`)}finally{await browser.close()}
