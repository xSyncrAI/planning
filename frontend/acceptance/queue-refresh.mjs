// Real API/session acceptance, invoked only by the disposable 075 harness.
import {chromium,expect} from '@playwright/test'
import {readFileSync,mkdirSync,writeFileSync,unlinkSync,existsSync} from 'node:fs'
const config=JSON.parse(readFileSync(process.env.XS_CASE_FIXTURE,'utf8'))
const browser=await chromium.launch({headless:true}),context=await browser.newContext({viewport:{width:1440,height:1100}}),page=await context.newPage()
page.setDefaultTimeout(15000)
const results=[];const pass=s=>{results.push(s);console.log('PASS '+s)}
async function ready(){
 let stable=0
 await expect.poll(async()=>{
  const settled=await page.evaluate(()=>!!document.querySelector('.invoice-queue')&&![...document.querySelectorAll('main [aria-busy]')].some(e=>e.getAttribute('aria-busy')==='true')&&!document.querySelector('main')?.textContent.includes('Loading'))
  stable=settled?stable+1:0;return stable
 },{timeout:15000,intervals:[100,100,100]}).toBeGreaterThanOrEqual(3)
}
async function read(path){const response=await context.request.get(config.origin+path);expect(response.status()).toBe(200);return response.json()}
try{
 await page.goto(config.origin+'/login');await page.getByLabel('Email address',{exact:true}).fill('owner@alder-demo.test');await page.getByLabel('Password',{exact:true}).fill(config.passwords.alder);await page.getByRole('button',{name:'Sign in',exact:true}).click();await page.waitForURL('**/overview')
 if(!config.parity){await page.getByLabel('Organization',{exact:true}).click();await page.getByRole('option',{name:'Queue A',exact:true}).click()}await page.goto(config.origin+'/review?limit=25')
 if(config.phase==='empty'){await page.getByText(/No cases yet/).waitFor();pass('real empty queue before fixture seeding')}
 else {
  mkdirSync(config.evidence,{recursive:true});await ready()
  const base=`/api/v1/organizations/${config.org}`
  const summary=await read(base+'/summary'),all=await read(base+'/cases?limit=25')
  expect(all.total_count).toBe('42');expect(all.total_count).toBe(summary.cases.total)
  expect(all.items.length).toBe(25);expect(all.next_cursor).toBeTruthy()
  const review=await read(base+'/cases?cohort=review_required&limit=25')
  expect(review.total_count).toBe(summary.review_required.count)
  let p=review,rows=[];while(true){rows.push(...p.items);if(!p.next_url)break;p=await read(p.next_url)}
  expect(new Set(rows.map(r=>r.id)).size).toBe(Number(review.total_count));expect(rows.some(r=>r.status==='awaiting_information')).toBe(true);expect(rows.every(r=>['awaiting_review','awaiting_information'].includes(r.status))).toBe(true)
  expect(summary.amount_under_review.currencies.map(c=>c.currency).sort()).toEqual(['EUR','USD']);expect(summary.amount_under_review.missing_amount_count).toBe('1')
  const batchSummary=await read(base+'/summary?batch_id='+config.batch),refined=await read(base+'/cases?cohort=review_required&type=price&batch_id='+config.batch+'&supplier_id=SUP-1')
  expect(batchSummary.review_required.count).toBe(refined.total_count)
  expect((await read(base+'/cases?q=INV-10')).total_count).toBe('1')
  pass('persistent all/review totals, both review statuses, multi-page ordering, batch/type/supplier search and currency coverage agree with summaries')
  for(const width of [1440,390]){
   await page.setViewportSize({width,height:1100});await page.goto(config.origin+'/review?limit=25');await ready()
   const reviewCard=page.getByRole('button',{name:/^Review required/}),amountCard=page.getByRole('button',{name:/^Amount under review/})
   await reviewCard.focus();await page.keyboard.press('Enter');await expect(page).toHaveURL(/cohort=review_required/);await ready()
   await expect(reviewCard).toHaveAttribute('aria-pressed','true');await expect(amountCard).toHaveAttribute('aria-pressed','true')
   await expect(page.getByRole('columnheader',{name:'Open',exact:true})).toHaveCount(0)
   await page.screenshot({path:`${config.evidence}/queue-review-${width}.png`,fullPage:true})
   if(width===1440){const row=page.locator('.MuiDataGrid-row').first();await row.hover();expect(await row.evaluate(e=>getComputedStyle(e).borderLeftColor)).toBe('rgb(20, 117, 103)');await page.screenshot({path:config.evidence+'/queue-hover-1440.png',fullPage:true})}
   expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true)
   if(width===390){await page.locator('.MuiDataGrid-virtualScroller').evaluate(e=>{e.scrollLeft=e.scrollWidth});await page.screenshot({path:`${config.evidence}/queue-status-${width}.png`,fullPage:true});await page.locator('.MuiDataGrid-virtualScroller').evaluate(e=>{e.scrollLeft=0})}
   const nextRead=page.waitForResponse(r=>r.url().includes('/cases?')&&r.url().includes('cursor='));await page.getByRole('button',{name:'Next',exact:true}).click();const nextPage=await (await nextRead).json();await expect(page).toHaveURL(/cursor=/);await ready();await page.locator(`[data-id="${nextPage.items[0].id}"]`).waitFor();const url=page.url()
   const supplier=page.getByRole('button',{name:/Open INV-/}).first(),label=await supplier.getAttribute('aria-label')
   await supplier.focus();await page.keyboard.press('Enter');await page.getByRole('heading',{name:'Case inspection',exact:true}).waitFor();await page.getByRole('link',{name:'Back to queue',exact:true}).click();await expect(page).toHaveURL(url);await expect(page.getByRole('button',{name:label,exact:true})).toBeFocused()
   await page.getByRole('button',{name:/^Invoices in scope/}).click();await ready();await expect(page).not.toHaveURL(/cursor=|cohort=/)
   // Native text selection must not turn a mouse click into case opening.
   const cell=page.getByRole('gridcell').filter({has:page.getByRole('button',{name:/Open INV-/})}).first().getByText(/^INV-/)
   await cell.evaluate(el=>{const r=document.createRange();r.selectNodeContents(el);const s=getSelection();s.removeAllRanges();s.addRange(r);el.dispatchEvent(new MouseEvent('click',{bubbles:true,button:0}))})
   await expect(page.getByRole('heading',{name:'Review queue',exact:true})).toBeVisible();await page.evaluate(()=>getSelection().removeAllRanges())
   await cell.click();await page.getByRole('heading',{name:'Case inspection',exact:true}).waitFor();await page.goBack();await ready()
   pass(`${width}px keyboard cards, supplier round trip/focus, text selection, row opening and contained overflow`)
  }
  // Inspect CSS animation and contrast in a guaranteed review-only queue.
  await page.setViewportSize({width:1440,height:1100});await page.goto(config.origin+'/review?cohort=review_required&limit=25');await ready()
  const badge=page.locator('.queue-review-badge').first();await badge.waitFor()
  expect(await badge.evaluate(e=>getComputedStyle(e).animationDuration)).toBe('2.4s')
  expect(await badge.evaluate(e=>getComputedStyle(e,'::before').animationDuration)).toBe('2.4s')
  await page.emulateMedia({reducedMotion:'reduce'});expect(await badge.evaluate(e=>getComputedStyle(e).animationName)).toBe('none');expect(await badge.evaluate(e=>getComputedStyle(e,'::before').animationName)).toBe('none')
  await page.goto(config.origin+'/review?status=awaiting_information&limit=25');await ready();const waiting=page.locator('.queue-waiting-badge');await expect(waiting).toHaveCount(1);expect(await waiting.evaluate(e=>getComputedStyle(e).animationName)).toBe('none')
  await expect(page.getByRole('button',{name:/^Review required/})).toHaveAttribute('aria-pressed','false')
  await page.screenshot({path:config.evidence+'/queue-waiting-static.png',fullPage:true})
  // WCAG contrast for badge text against badge background.
  function luminance(rgb){const c=rgb.match(/[\d.]+/g).slice(0,3).map(Number).map(v=>{v/=255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4});return .2126*c[0]+.7152*c[1]+.0722*c[2]}
  for(const selector of ['.queue-waiting-badge']){const c=await page.locator(selector).first().evaluate(e=>({fg:getComputedStyle(e).color,bg:getComputedStyle(e).backgroundColor}));const a=luminance(c.fg),b=luminance(c.bg);expect((Math.max(a,b)+.05)/(Math.min(a,b)+.05)).toBeGreaterThanOrEqual(4.5)}
  pass('2.4-second halo/dot, reduced motion, static waiting badge and readable badge contrast')
  await page.goto(config.origin+'/review?cohort=review_required&type=price&supplier_id=SUP-1&batch_id='+config.batch+'&limit=25');await ready();await page.getByLabel('Search invoice, supplier or PO').fill('INV-10');await page.getByRole('button',{name:/^Amount under review/}).click();await ready();await page.waitForTimeout(400);expect(new URL(page.url()).searchParams.has('q')).toBe(false);expect(new URL(page.url()).searchParams.has('supplier_id')).toBe(false);expect(new URL(page.url()).searchParams.get('batch_id')).toBe(config.batch)
  pass('card reset preserves batch and cancels pending search')
  const staleCount=batchSummary.cases.outcomes.stale
  expect(Number(staleCount)).toBeGreaterThan(0)
  await page.getByRole('button',{name:/invoice.*need.*reanalysis/i}).click()
  await ready()
  expect(new URL(page.url()).searchParams.get('status')).toBe('stale')
  expect(new URL(page.url()).searchParams.get('batch_id')).toBe(config.batch)
  const stale=await read(base+'/cases?status=stale&batch_id='+config.batch)
  expect(stale.total_count).toBe(staleCount)
  expect(stale.items.every(row=>row.status==='stale')).toBe(true)
  pass('reanalysis count opens the same batch filtered to stale invoices')
  await page.route('**/summary*',route=>route.fulfill({status:503,contentType:'application/json',body:'{}'}));await page.getByRole('button',{name:'Refresh',exact:true}).click();await page.getByText(/Summary unavailable/).waitFor();await page.getByRole('grid').waitFor();await page.unroute('**/summary*');await page.getByRole('button',{name:'Retry summary'}).click();await ready()
  pass('summary outage leaves independently successful table usable; retry recovers')
  for(const name of ['failure.png','failure-state.json'])if(existsSync(config.evidence+'/'+name))unlinkSync(config.evidence+'/'+name)
  writeFileSync(config.evidence+'/browser-results.json',JSON.stringify({results,syntheticPersistentData:true,providerCalls:0},null,2)+'\n')
 }
}catch(e){mkdirSync(config.evidence,{recursive:true});await page.screenshot({path:config.evidence+'/failure.png',fullPage:true});writeFileSync(config.evidence+'/failure-state.json',JSON.stringify({url:page.url(),text:await page.locator('main').innerText()},null,2));throw e}finally{await browser.close()}
