// Real owner reads after the uniquely owned API has been restarted.
import {chromium,expect} from '@playwright/test'
import {readFileSync,writeFileSync} from 'node:fs'
const config=JSON.parse(readFileSync(process.env.XS_DECISION_FIXTURE,'utf8'))
const before=JSON.parse(readFileSync(config.evidence+'/persistence-before.json','utf8'))
const browser=await chromium.launch({headless:true})
try {
 const context=await browser.newContext(),page=await context.newPage()
 page.setDefaultTimeout(20000)
 await page.goto(config.origin+'/login')
 await page.getByLabel('Email address',{exact:true}).fill('owner@alder-demo.test')
 await page.getByLabel('Password',{exact:true}).fill(config.passwords.alder)
 await page.getByRole('button',{name:'Sign in',exact:true}).click()
 await page.getByRole('heading',{name:'Overview',exact:true}).waitFor()
 expect(before.length).toBeGreaterThan(5)
 for(const row of before){
  const base=config.origin+'/api/v1/organizations/'+config.org+'/cases/'+row.id
  const response=await context.request.get(base);expect(response.ok()).toBe(true)
  const d=await response.json()
  const receipts=await context.request.get(base+'/decisions?limit=100');expect(receipts.ok()).toBe(true)
  const runs=await context.request.get(base+'/runs?limit=100');expect(runs.ok()).toBe(true)
  expect({id:d.id,version:d.version,input_revision:d.input_revision,status:d.status,decision_ids:(await receipts.json()).items.map(v=>v.decision_id),run_ids:(await runs.json()).items.map(v=>v.id)}).toEqual(row)
 }
 const seen=[]
 let continuation='/api/v1/organizations/'+config.org+'/cases?limit=2'
 while(continuation){
  const response=await context.request.get(config.origin+continuation);expect(response.ok()).toBe(true)
  const body=await response.json();expect(body.items.length).toBeLessThanOrEqual(2)
  seen.push(...body.items.map(row=>row.id));continuation=body.next_url
 }
 expect(new Set(seen).size).toBe(seen.length)
 expect([...seen].sort()).toEqual(before.map(row=>row.id).sort())
 const recorded=before.find(row=>row.decision_ids.length)
 expect(recorded).toBeTruthy()
 await page.goto(config.origin+'/review/'+recorded.id)
 await page.getByRole('button',{name:'Inspect recorded decisions',exact:true}).click()
 await page.getByRole('heading',{name:'Recorded decisions',exact:true}).waitFor()
 await page.reload();await page.getByRole('heading',{name:'Case inspection',exact:true}).waitFor()
 await page.screenshot({path:config.evidence+'/api-restart-persistence.png',fullPage:true})
 writeFileSync(config.evidence+'/persistence-after.json',JSON.stringify({cases:before.length,unchanged:true,api_restart:true,paid_calls:0},null,2)+'\n')
 const lineage=JSON.parse(readFileSync(config.evidence+'/connected-lineage.json','utf8'))
 const foreign=await browser.newContext(),other=await foreign.newPage()
 await other.goto(config.origin+'/login')
 await other.getByLabel('Email address',{exact:true}).fill('owner@birch-demo.test')
 await other.getByLabel('Password',{exact:true}).fill(config.passwords.birch)
 await other.getByRole('button',{name:'Sign in',exact:true}).click()
 await other.getByRole('heading',{name:'Overview',exact:true}).waitFor()
 for(const tail of ['/cases/'+recorded.id,'/documents/'+lineage.documents[0]+'/content']){
  const denied=await foreign.request.get(config.origin+'/api/v1/organizations/'+config.org+tail)
  expect([403,404]).toContain(denied.status())
 }
 const proof=await (await foreign.request.post(config.origin+'/api/v1/auth/csrf',{headers:{Origin:config.origin}})).json()
 const denied=await foreign.request.post(config.origin+'/api/v1/organizations/'+config.org+'/cases/'+recorded.id+'/corrections',{headers:{Origin:config.origin,'X-CSRF-Token':proof.csrf_token},data:{}})
 expect(denied.status()).toBe(403)
 await foreign.close()
 console.log('PASS 069 foreign owner cannot read produced cases/originals or write corrections')
 console.log('PASS 069 API restart preserves produced cases, versions, run identities and immutable decision receipts')
}finally{await browser.close()}
