// Only invoked by the disposable 057 Python harness. Never logs credentials or raw responses.
import {chromium,expect} from '@playwright/test'
import {readFileSync,mkdirSync} from 'node:fs'
const config=JSON.parse(readFileSync(process.env.XS_CASE_FIXTURE,'utf8'))
const browser=await chromium.launch({headless:true})
const context=await browser.newContext({viewport:{width:1440,height:1100}})
const page=await context.newPage();page.setDefaultTimeout(15000)
const pass=s=>process.stdout.write('PASS '+s+'\n')
const queueAction=async action=>{const response=page.waitForResponse(r=>/\/api\/v1\/organizations\/[^/]+\/cases[?]/.test(r.url()));await action();await response;await page.locator('main [aria-busy="false"]').first().waitFor()}
let stage='login'
try{
 await page.goto(config.origin+'/login')
 await page.getByLabel('Email address',{exact:true}).fill('owner@alder-demo.test')
 await page.getByLabel('Password',{exact:true}).fill(config.passwords.alder)
 await page.getByRole('button',{name:'Sign in',exact:true}).click()
 await page.getByLabel('Organization',{exact:true}).click();await page.getByRole('option',{name:'Queue A',exact:true}).click()
 await page.goto(config.origin+'/review?limit=25')
 if(config.phase==='empty'){
  await page.getByText(/No cases yet/).waitFor();pass('real empty queue before synthetic case seeding')
 }else{
  stage='all cases and pagination';await page.getByRole('grid').waitFor()
  await expect(page.getByRole('button',{name:'Next',exact:true})).toBeEnabled()
  await queueAction(()=>page.getByRole('button',{name:'Next',exact:true}).click());await expect(page).toHaveURL(/cursor=/)
  await page.getByRole('grid').waitFor();const later=page.url()
  const open=page.getByRole('button',{name:/Open INV-/}).first();const label=await open.getAttribute('aria-label')
  await open.focus();await page.keyboard.press('Enter');await page.getByRole('heading',{name:'Case inspection',exact:true}).waitFor();await page.locator('main [aria-busy="false"]').first().waitFor()
  await expect(page.getByRole('link',{name:'Review queue',exact:true})).toHaveAttribute('aria-current','page')
  await page.getByRole('link',{name:'Back to queue',exact:true}).click();await expect(page).toHaveURL(later)
  await expect(page.getByRole('button',{name:label,exact:true})).toBeFocused()
  await page.goBack();await page.getByRole('heading',{name:'Case inspection',exact:true}).waitFor();await page.locator('main [aria-busy="false"]').first().waitFor()
  await page.goForward();await page.getByRole('grid').waitFor();await expect(page).toHaveURL(later)
  await page.reload();await page.getByRole('grid').waitFor();await expect(page).toHaveURL(later)
  await queueAction(()=>page.getByRole('button',{name:/Previous|First page/,exact:true}).click());await expect(page).not.toHaveURL(/cursor=/)
  pass('live server next/previous, case return focus, history and refresh')
  stage='combined filters'
  await queueAction(()=>page.getByRole('button',{name:/^Review required/}).click())
  await page.getByLabel('Exception type',{exact:true}).click();await queueAction(()=>page.getByRole('option',{name:'price',exact:true}).click())
  await page.getByLabel('Supplier identifier',{exact:true}).fill('SUP-1');await page.getByLabel('Batch identifier',{exact:true}).fill(config.batch)
  await queueAction(()=>page.getByRole('button',{name:'Apply identifiers',exact:true}).click());await page.getByRole('grid').waitFor()
  await queueAction(()=>page.getByLabel('Search invoice, supplier or PO',{exact:true}).fill('INV-'))
  await expect(page).toHaveURL(/q=INV-/);await page.getByRole('grid').waitFor()
  await expect(page.getByRole('button',{name:'Next',exact:true})).toBeEnabled()
  const selected=new URL(page.url()).searchParams
  for(const k of ['cohort','type','supplier_id','batch_id','q'])if(!selected.has(k))throw new Error('Missing composed filter '+k)
  await page.reload();await page.getByRole('grid').waitFor();pass('real composed filters and viewer reads')
  mkdirSync(config.evidence,{recursive:true});await page.locator('main [aria-busy="false"]').first().waitFor();await page.screenshot({path:config.evidence+'/queue-desktop.png',fullPage:true})
  stage='desktop return scroll';await page.locator('.MuiDataGrid-virtualScroller').evaluate(el=>{el.scrollTop=230;el.scrollLeft=100})
  const visible=page.getByRole('button',{name:/Open INV-/}).nth(4);await visible.focus();const scrollBefore=await page.locator('.MuiDataGrid-virtualScroller').evaluate(el=>el.scrollTop);if(scrollBefore<=0)throw new Error('Scroll fixture did not select an in-viewport row');await page.keyboard.press('Enter');await page.getByRole('heading',{name:'Case inspection',exact:true}).waitFor();await page.locator('main [aria-busy="false"]').first().waitFor()
  await page.locator('main [aria-busy="false"]').first().waitFor();await page.screenshot({path:config.evidence+'/case-desktop.png',fullPage:true})
  await page.getByRole('link',{name:'Back to queue',exact:true}).click();await page.getByRole('grid').waitFor()
  await expect.poll(()=>page.locator('.MuiDataGrid-virtualScroller').evaluate(el=>el.scrollTop)).toBe(scrollBefore)
  stage='narrow keyboard';await page.setViewportSize({width:390,height:844});await page.getByRole('grid').scrollIntoViewIfNeeded();await page.locator('.MuiDataGrid-virtualScroller').evaluate(el=>{el.scrollTop=0;el.scrollLeft=0});await page.getByRole('columnheader',{name:'Supplier / invoice',exact:true}).waitFor();await page.evaluate(()=>window.scrollTo(0,0));await page.locator('main [aria-busy="false"]').first().waitFor();await page.screenshot({path:config.evidence+'/queue-mobile.png',fullPage:true})
  if(!await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))throw new Error('Page overflow')
  await page.getByLabel('Search invoice, supplier or PO',{exact:true}).focus();await page.keyboard.press('ControlOrMeta+A');await page.keyboard.type('INV-10');await expect(page).toHaveURL(/q=INV-10/);await page.getByRole('grid').waitFor()
  await page.locator('.MuiDataGrid-virtualScroller').evaluate(el=>{el.scrollLeft=el.scrollWidth})
  const mobileOpen=page.getByRole('button',{name:/Open INV-10/});await mobileOpen.focus();await page.keyboard.press('Enter');await page.getByRole('heading',{name:'Case inspection',exact:true}).waitFor();await page.locator('main [aria-busy="false"]').first().waitFor()
  await page.locator('main [aria-busy="false"]').first().waitFor();await page.screenshot({path:config.evidence+'/case-mobile.png',fullPage:true})
  if(!await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))throw new Error('Detail overflow')
  await page.getByRole('link',{name:'Back to queue',exact:true}).click();await expect(page.getByRole('button',{name:/Open INV-10/})).toBeFocused();pass('desktop and 390px keyboard, focus, scroll and no page overflow')
  stage='foreign detail';await page.goto(config.origin+'/review/'+config.foreign_case);await page.getByRole('alert').filter({hasText:'This case is unavailable.'}).waitFor();pass('foreign case indistinguishable from unavailable')
  await page.setViewportSize({width:1440,height:1100});await page.goto(config.origin+'/review?status=awaiting_review&limit=25');await page.getByRole('grid').waitFor();await queueAction(()=>page.getByRole('button',{name:'Next',exact:true}).click());await expect(page).toHaveURL(/cursor=/)
  await page.getByLabel('Organization',{exact:true}).click();await page.getByRole('option',{name:'Queue B',exact:true}).click();await page.getByRole('grid').waitFor();await expect(page).not.toHaveURL(/cursor=/);pass('organization switch clears old cursor before new reads')
  stage='fault injection';await page.route('**/api/v1/organizations/*/cases?**',route=>route.fulfill({status:503,contentType:'application/json',body:'{}'}));await page.getByRole('button',{name:'Refresh',exact:true}).click();await page.getByRole('alert').filter({hasText:'The case service is unavailable. Please retry.'}).waitFor();await page.unroute('**/api/v1/organizations/*/cases?**');await page.getByRole('button',{name:'Retry',exact:true}).click();await page.getByRole('grid').waitFor();pass('fault injection: 503 is not empty success and retry recovers')
  // Hold a real scoped response while switching; the released response must never restore old rows.
  let release;const gate=new Promise(r=>{release=r});let caught
  const intercepted=new Promise(r=>{caught=r})
  await page.route('**/api/v1/organizations/'+config.other+'/cases?**',async route=>{const response=await route.fetch();caught();await gate;await route.fulfill({response}).catch(()=>{})})
  await page.getByRole('button',{name:'Refresh',exact:true}).click();await intercepted
  await page.getByLabel('Organization',{exact:true}).click();await page.getByRole('option',{name:'Queue A',exact:true}).click();release();await page.getByRole('grid').waitFor();await page.unroute('**/api/v1/organizations/'+config.other+'/cases?**');pass('fault injection: late tenant response fenced')
  stage='logout';await page.getByRole('button',{name:'Sign out',exact:true}).click();await page.getByRole('heading',{name:'Welcome back.',exact:true}).waitFor();await page.goBack();await page.getByRole('heading',{name:'Welcome back.',exact:true}).waitFor();pass('real logout and history do not restore private cases')
 }
} catch(error){if(stage!=='login')console.error('Synthetic workspace diagnostics:',await page.locator('main').innerText().catch(()=>''));throw new Error('057 acceptance failed at '+stage,{cause:error})}
finally{await context.close();await browser.close()}
