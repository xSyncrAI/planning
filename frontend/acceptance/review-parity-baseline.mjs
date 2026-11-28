// Read-only baseline over the exclusively owned synthetic 077 environment.
import {chromium,expect} from '@playwright/test'
import {readFileSync,writeFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {execFileSync} from 'node:child_process'
import {pathToFileURL} from 'node:url'
import {resolve} from 'node:path'
const config=JSON.parse(readFileSync(process.env.XS_CASE_FIXTURE,'utf8'))
const browser=await chromium.launch({headless:true})
const observations=[]
try {
 const context=await browser.newContext({viewport:{width:1440,height:1100},reducedMotion:'reduce',deviceScaleFactor:1}),page=await context.newPage()
 await page.goto(config.origin+'/login')
 await page.getByLabel('Email address',{exact:true}).fill('owner@alder-demo.test')
 await page.getByLabel('Password',{exact:true}).fill(config.passwords.alder)
 await page.getByRole('button',{name:'Sign in',exact:true}).click()
 await page.waitForURL('**/overview')
 const response=await context.request.get(`${config.origin}/api/v1/organizations/${config.org}/cases?cohort=review_required&limit=25`)
 expect(response.status()).toBe(200)
 const rows=(await response.json()).items
 const chosen=rows.find(r=>r.invoice_total!==null&&r.currency==='USD')
 expect(chosen).toBeTruthy()
 const mock=await context.newPage()
 await mock.goto(pathToFileURL(resolve('../mocks/index.html')).href)
 await mock.evaluate(()=>enterMockWorkspace())
 await expect(mock.locator('.toast')).toHaveCount(0,{timeout:10000})
 for(const width of (config.delivery?[1440,1000,390]:[1440,390])) {
  await page.setViewportSize({width,height:1100});await mock.setViewportSize({width,height:1100})
  await page.goto(config.origin+'/review?cohort=review_required&limit=25')
  await page.getByRole('grid').waitFor()
  await expect(page.getByRole('button',{name:/^Review required/})).toHaveAttribute('aria-pressed','true')
  await mock.evaluate(()=>{selected=null;view='review';tab='review';render();scrollTo(0,0)})
  await page.screenshot({path:`${config.evidence}/app-queue-${width}.png`,fullPage:true,animations:'disabled'})
  await mock.screenshot({path:`${config.evidence}/mock-queue-${width}.png`,fullPage:true,animations:'disabled'})
  await page.goto(config.origin+'/review/'+chosen.id)
  await page.getByRole('heading',{name:'Case inspection',exact:true}).waitFor()
  await page.getByRole('heading',{name:'Case history',exact:true}).waitFor()
  await expect.poll(async()=>/Loading (the recorded|reported checks|case evidence|case…)/.test(await page.locator('main').innerText()),{timeout:20000}).toBe(false)
  await mock.evaluate(()=>{openCase(cases.find(c=>c.issue==='price').id);scrollTo(0,0)})
  await page.screenshot({path:`${config.evidence}/app-case-${width}.png`,fullPage:true,animations:'disabled'})
  await mock.screenshot({path:`${config.evidence}/mock-case-${width}.png`,fullPage:true,animations:'disabled'})
  observations.push({width,height:1100,appCase:chosen.id,appInvoice:chosen.invoice_number,appAmount:chosen.invoice_total,fonts:{app:await page.locator('body').evaluate(e=>getComputedStyle(e).fontFamily),mock:await mock.locator('body').evaluate(e=>getComputedStyle(e).fontFamily)},overflow:await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth)})
 }
 if(config.delivery){
  await page.setViewportSize({width:1440,height:1100});await page.goto(config.origin+'/review?cohort=review_required&limit=25')
  await page.getByText('Suggested next review',{exact:true}).waitFor()
  await page.getByText(/Suggested review’s batch/).waitFor()
  const contextResponse=await context.request.get(`${config.origin}/api/v1/organizations/${config.org}/cases/review-context?cohort=review_required`)
  expect(contextResponse.status()).toBe(200);const ctx=await contextResponse.json()
  expect(ctx.batch.basis).toBe('suggested_review_batch');expect(ctx.batch.id).toBe(ctx.candidate.batch_id)
  await expect(page.getByRole('columnheader',{name:'Reconciliation result',exact:true})).toBeVisible()
  const contrast=[]
  for(const selector of ['.queue-stat-top','.queue-stat-value','.queue-stat-help','.insight-copy','.focus-label','.queue-review-badge']){
   for(const el of await page.locator(selector).all()){
    const c=await el.evaluate(e=>{const s=getComputedStyle(e);let node=e,bg='';while(node){bg=getComputedStyle(node).backgroundColor;if(bg!=='rgba(0, 0, 0, 0)'&&bg!=='transparent')break;node=node.parentElement}return {fg:s.color,bg:bg||'rgb(233, 239, 245)',size:parseFloat(s.fontSize)}})
    const l=rgb=>{const a=rgb.match(/[\d.]+/g).slice(0,3).map(Number).map(v=>{v/=255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4});return .2126*a[0]+.7152*a[1]+.0722*a[2]}
    const a=l(c.fg),b=l(c.bg),ratio=(Math.max(a,b)+.05)/(Math.min(a,b)+.05);expect(ratio,selector).toBeGreaterThanOrEqual(c.size>=24?3:4.5);contrast.push({selector,...c,ratio})
   }
  }
  writeFileSync(config.evidence+'/contrast.json',JSON.stringify(contrast,null,2)+'\n')
  await page.getByRole('button',{name:'Review evidence',exact:true}).click();await expect(page).toHaveURL(new RegExp(ctx.candidate.id))
  await page.getByRole('tab',{name:'Invoice',exact:true}).click();await page.getByRole('heading',{name:'Cited source values',exact:true}).waitFor()
  await page.screenshot({path:config.evidence+'/source-invoice-1440.png',fullPage:true,animations:'disabled'})
  await page.goto(config.origin+'/review?batch_id='+config.batch+'&q=does-not-match&limit=25')
  await page.getByText(/Selected batch/).waitFor();await page.getByText(/No actionable cases match/).waitFor()
  await page.screenshot({path:config.evidence+'/filtered-empty-1440.png',fullPage:true,animations:'disabled'})
  await page.route('**/cases/review-context*',route=>route.fulfill({status:503,contentType:'application/json',body:'{}'}))
  await page.goto(config.origin+'/review?limit=25');await page.getByText('Review context unavailable.').waitFor();await page.getByRole('grid').waitFor()
  await page.screenshot({path:config.evidence+'/context-error-1440.png',fullPage:true,animations:'disabled'})
  await page.unroute('**/cases/review-context*')
  for(const width of [1440,390]) {
   await page.setViewportSize({width,height:1100})
   for(const [route,name] of [['/overview','overview'],['/batches','batches'],['/evidence','evidence']]) {
    await page.goto(config.origin+route);await page.locator('main h1').waitFor();await page.waitForLoadState('networkidle')
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true)
    await page.screenshot({path:`${config.evidence}/shared-${name}-${width}.png`,fullPage:true,animations:'disabled'})
   }
   if(width===390){await page.getByRole('button',{name:'Open navigation menu',exact:true}).click();await page.getByRole('button',{name:'Close navigation menu',exact:true}).focus();await page.screenshot({path:config.evidence+'/menu-focus-390.png',fullPage:true});await page.keyboard.press('Escape')}
  }
  const publicContext=await browser.newContext({viewport:{width:1440,height:1100},reducedMotion:'reduce'})
  const publicPage=await publicContext.newPage()
  for(const width of [1440,390]){await publicPage.setViewportSize({width,height:1100});await publicPage.goto(config.origin+'/login');await publicPage.getByLabel('Email address',{exact:true}).waitFor();await publicPage.screenshot({path:`${config.evidence}/shared-login-${width}.png`,fullPage:true,animations:'disabled'})}
  await publicContext.close()

 }
 const hash=p=>createHash('sha256').update(readFileSync(p)).digest('hex')
 writeFileSync(config.evidence+'/manifest.json',JSON.stringify({source:execFileSync('git',['rev-parse','HEAD'],{encoding:'utf8'}).trim(),dirtySource:true,source_identity:config.source_identity,delivery:!!config.delivery,mockHtml:hash('../mocks/index.html'),mockReadme:hash('../mocks/README.md'),browser:browser.version(),deviceScaleFactor:1,zoom:1,reducedMotion:'reduce',syntheticPersistentData:true,providerCalls:0,limitations:['075 seeded legacy price findings with empty compared values; mock has full sample price comparison and richer sources. Data differences do not establish layout acceptance.','Baseline only; full current-pipeline acceptance remains required.','No native OS focus or screen-reader verification.'],observations},null,2)+'\n')
} finally {await browser.close()}
