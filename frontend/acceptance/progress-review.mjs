// Synthetic API observations against the production build; zero provider calls.
import {chromium,expect} from '@playwright/test'
import {mkdirSync,writeFileSync} from 'node:fs'
const origin=process.env.XS_PROGRESS_ORIGIN??'http://127.0.0.1:5192',out=process.env.XS_PROGRESS_EVIDENCE??'../tasks/evidence/xSyncrAI-074';mkdirSync(out,{recursive:true})
const org='20000000-0000-4000-8000-000000000001',batch='30000000-0000-4000-8000-000000000001',id='40000000-0000-4000-8000-000000000001'
const ids=['readiness','extraction','matching','reconciliation','outcomes'],labels=['Validate evidence','Extract invoice fields','Match supporting records','Run reconciliation checks','Prepare outcomes']
const profile={user:{id,display_name:'Synthetic Owner',email:'owner@example.test'},expires_at:'2099-01-01T00:00:00Z',memberships:[{organization_id:org,organization_name:'Synthetic organization',role:'owner'}]}
let rev=1
function fixture(index=2){return {progress_version:'batch-progress-v1',organization_id:org,batch_id:batch,submission_id:id,revision:rev++,observed_at:'2026-11-25T12:00:00Z',last_progress_at:'2026-11-25T11:59:59Z',observation:'available',processing:'running',active_stage:ids[index],files:{included:3,excluded:1,ready:3,pending:0,failed:0},execution:{total:20,pending:5,running:10,completed:4,failed:1,superseded:0,outcome_pending:0,accepted:4,historical:0,invalid:0,sync_available:true,reason_codes:[]},stages:ids.map((stage,i)=>({stage,state:i<index?'completed':i===index?'running':'queued',unit:i===0?'files':'requests',total:i===0?3:20,completed:i<index?(i===0?3:20):0,running:i===index?(i===0?1:10):0,failed:0,queued:i<index?0:i===index?(i===0?2:10):(i===0?3:20)}))}}
const browser=await chromium.launch({headless:true}),results=[]
try{for(const width of [1440,390]){
 let current=fixture(),outage=false
 const context=await browser.newContext({viewport:{width,height:1000}}),page=await context.newPage(),errors=[]
 page.on('pageerror',e=>errors.push(e.message));page.setDefaultTimeout(20000)
 await page.route('**/api/**',async route=>{
  const p=new URL(route.request().url()).pathname;let v={items:[],next_cursor:null},status=200
  if(p.endsWith('/auth/me'))v=profile
  else if(p.includes('/analysis-progress'))v={items:[current],next_cursor:null}
  else if(p.endsWith('/progress/v2')||p.endsWith('/progress/outcomes')){v={};status=404}
  else if(p.endsWith('/progress')||p.endsWith('/execution')){v=p.endsWith('/execution')?current.execution:current;if(outage){v={};status=503}}
  else if(p.endsWith('/analysis-readiness'))v={allowed:false,owner_eligible:true,reason_codes:[],expected_context_generation:'1',configuration:null,submission:{id,batch_id:batch,request_count:20}}
  else if(p.endsWith('/batches/'+batch))v={id:batch,organization_id:org,name:'Synthetic batch '+('long name '.repeat(20)),state:'ready',intakes:[],finalization:{id,batch_id:batch,user_id:id,state:'ready',created_at:'2026-11-25T12:00:00Z',included_document_ids:[id],excluded_document_ids:[]}}
  await route.fulfill({status,contentType:'application/json',body:JSON.stringify(v)})
 })
 const refresh=()=>page.waitForResponse(r=>new URL(r.url()).pathname.endsWith('/progress'),{timeout:15000})
 const open=()=>page.getByRole('button',{name:'View progress',exact:true}).first().click()
 await page.goto(origin+'/batches/'+batch);await open()
 const dialog=page.getByRole('dialog',{name:'Batch processing'})
 for(let i=0;i<5;i++){
  current=fixture(i);await refresh();await expect(dialog.getByRole('heading',{name:labels[i],exact:true})).toBeVisible()
  await expect(dialog.locator('[aria-current="step"]')).toContainText(labels[i])
  expect(await dialog.locator('[aria-current="step"]').evaluate(e=>getComputedStyle(e).transitionDuration)).toContain('1.4s')
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true)
  await page.screenshot({path:`${out}/${ids[i]}-${width}.png`,animations:'disabled',fullPage:true})
 }
 await page.keyboard.press('Escape');await expect(dialog).toHaveCount(0);await expect(page.getByRole('button',{name:'View progress',exact:true}).first()).toBeFocused()
 await page.goto(origin+'/evaluation');await open();await expect(dialog).toBeVisible()
 await page.getByRole('button',{name:'Continue browsing',exact:true}).click()
 if(width===390)await page.getByRole('button',{name:'Open navigation menu'}).click()
 await page.getByRole('link',{name:'Evidence library',exact:true}).click();await open()
 outage=true;await refresh();await expect(dialog.getByText(/Stage progress could not be refreshed/)).toBeVisible()
 outage=false;current={...fixture(2),observation:'stalled'};await refresh();await expect(page.getByRole('alert').filter({hasText:/No recent stage advancement/})).toBeVisible()
 await page.emulateMedia({reducedMotion:'reduce'});await expect.poll(()=>dialog.locator('[aria-current="step"]').evaluate(e=>getComputedStyle(e).transitionDuration)).toBe('0s')
 expect(await dialog.locator('[aria-current="step"] > div').evaluate(e=>getComputedStyle(e).animationName)).toBe('none')
 await page.screenshot({path:`${out}/stalled-reduced-${width}.png`,animations:'disabled',fullPage:true})
 current={...fixture(4),processing:'partial_failure',execution:{...current.execution,pending:0,running:0,completed:19,failed:1,accepted:17,historical:1,invalid:1,superseded:1}}
 await refresh();await expect(dialog.getByRole('heading',{name:'Processing completed with failures'})).toBeVisible({timeout:15000})
 await page.screenshot({path:`${out}/partial-failure-${width}.png`,animations:'disabled',fullPage:true})
 // A batch already completed before opening must still visit all five stages.
 current={...fixture(4),processing:'completed',execution:{...current.execution,pending:0,running:0,failed:0,completed:20,accepted:20,historical:0,invalid:0,superseded:0}}
 current.stages=current.stages.map(s=>({...s,state:'completed',completed:s.total,running:0,queued:0,failed:0}))
 await page.goto(origin+'/evaluation');await open()
 const recap=[]
 for(let i=0;i<5;i++){
  await expect(dialog.locator('[aria-current="step"]')).toContainText(labels[i])
  recap.push({stage:ids[i],at:Date.now()})
  if(i<4){await expect(dialog.getByText('Completed.',{exact:true})).toBeVisible();await expect(dialog.getByText('Processing finished · Reviewing stage results')).toBeVisible()}
  if(i===1)await page.screenshot({path:`${out}/completed-recap-${width}.png`,animations:'disabled',fullPage:true})
 }
 for(let i=1;i<recap.length;i++)expect(recap[i].at-recap[i-1].at).toBeGreaterThanOrEqual(2000)
 await expect(dialog.getByRole('heading',{name:'Processing completed',exact:true})).toBeVisible()
 expect(errors).toEqual([]);results.push({width,stages:5,reloadDiscovery:true,backgroundNavigation:true,keyboardDismissAndFocus:true,disconnectReconnect:true,reducedMotion:true,partialFailure:true,noPageOverflow:true,completedRecap:recap,pageErrors:errors});await context.close()
}writeFileSync(out+'/browser-results.json',JSON.stringify({kind:'synthetic API browser acceptance',paidProviderCalls:0,results},null,2)+'\n');console.log('PASS five-stage desktop/narrow browser review, navigation/reload/reconnect, focus and reduced motion')}
finally{await browser.close()}
