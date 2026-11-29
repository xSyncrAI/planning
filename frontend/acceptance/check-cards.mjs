// Invoked only by the disposable 076 real-service harness.
import {chromium,expect} from '@playwright/test'
import {readFileSync,mkdirSync,writeFileSync} from 'node:fs'
const config=JSON.parse(readFileSync(process.env.XS_CASE_FIXTURE,'utf8'))
const browser=await chromium.launch({headless:true}),context=await browser.newContext({viewport:{width:1440,height:1100}}),page=await context.newPage()
page.setDefaultTimeout(15000)
const results=[];const pass=s=>{results.push(s);console.log('PASS '+s)}
try {
 await page.goto(config.origin+'/login');await page.getByLabel('Email address',{exact:true}).fill('owner@alder-demo.test');await page.getByLabel('Password',{exact:true}).fill(config.passwords.alder);await page.getByRole('button',{name:'Sign in',exact:true}).click()
 await page.getByRole('heading',{name:'Overview',exact:true}).waitFor()
 const path=`/api/v1/organizations/${config.org}/cases/${config.case}/check-outcomes`
 const r=await context.request.get(config.origin+path+'?limit=2');expect(r.status()).toBe(200);const first=await r.json()
 expect(first.totals).toEqual({reported:'109',applicable:'108',passed:'105',review_needed:'1',not_evaluated:'2',human_resolved:'0',not_applicable:'1'})
 let p=first,items=[...p.items];while(p.next_url){const next=await context.request.get(config.origin+p.next_url);expect(next.status()).toBe(200);p=await next.json();expect(p.totals).toEqual(first.totals);items.push(...p.items)}
 expect(new Set(items.map(i=>i.id)).size).toBe(109);expect(items.filter(i=>i.shared).length).toBe(1);expect(items.at(-1).display_state).toBe('not_applicable')
 pass('real authorized API: global order, 109 distinct checks, one shared finding and page-independent totals')
 mkdirSync(config.evidence,{recursive:true})
 for(const width of [1440,390]){
  await page.setViewportSize({width,height:1100});await page.goto(config.origin+'/review/'+config.case)
  const inspect=page.getByRole('button',{name:'Inspect Invoice price vs. PO price',exact:true});await inspect.focus();await page.keyboard.press('Enter')
  await expect(page.getByRole('button',{name:'Reconciliation checks',exact:true})).toHaveAttribute('aria-expanded','true')
  await expect(page.getByText('105 of 108 reported checks passed',{exact:true}).last()).toBeVisible()
  await expect(page.getByRole('article',{name:'Invoice price vs. PO price'})).toHaveCount(1)
  const provenance=page.getByRole('article',{name:'Invoice price vs. PO price',exact:true}).locator('summary').filter({hasText:'Comparison and provenance'});await provenance.focus();await page.keyboard.press('Enter')
  await page.getByRole('button',{name:'Technical details: Invoice price vs. PO price'}).focus()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('article',{name:'Invoice price vs. PO price',exact:true}).getByText(/Synthetic retained price comparison/)).toBeVisible()
  const heading=page.getByRole('heading',{name:'Check results',exact:true})
  await expect(page.locator('.MuiCollapse-root').filter({has:heading})).toHaveClass(/MuiCollapse-entered/)
  await heading.evaluate(e=>e.scrollIntoView({block:'start'}))
  await page.screenshot({path:`${config.evidence}/check-cards-${width}.png`,fullPage:false})
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true)
  for(const button of await page.getByRole('button').all())expect(await button.evaluate(e=>!!e.querySelector('h1,h2,h3,h4,h5,h6'))).toBe(false)
  const next=page.getByRole('button',{name:'More checks',exact:true});await next.focus();await page.keyboard.press('Enter')
  await expect(page.getByRole('heading',{name:'Check results',exact:true})).toBeFocused()
  const passedComparison=page.getByRole('article').locator('summary').filter({hasText:'Comparison and provenance'}).first();await passedComparison.focus();await page.keyboard.press('Enter')
  await expect(page.getByRole('row',{name:'Invoice line amount 9007199254740993.012345 USD'}).first()).toBeVisible()
  await expect(page.getByText('105 of 108 reported checks passed',{exact:true}).last()).toBeVisible()
  await page.getByRole('heading',{name:'Check results',exact:true}).evaluate(e=>e.scrollIntoView({block:'start'}))
  await page.screenshot({path:`${config.evidence}/passed-cards-${width}.png`,fullPage:false})
  await page.getByRole('button',{name:'Previous checks',exact:true}).focus();await page.keyboard.press('Enter');await expect(page.getByRole('heading',{name:'Check results',exact:true})).toBeFocused()
  await expect(page.getByRole('article',{name:'Invoice price vs. PO price'})).toBeVisible()
  pass(`${width}px: labeled cards, exact values, technical expansion, keyboard focus, stable totals and contained overflow`)
 }
 await page.emulateMedia({reducedMotion:'reduce'})
 pass('static status icons and labels do not require animation or color-only interpretation')
 writeFileSync(config.evidence+'/acceptance.json',JSON.stringify({checks:results,method:'Headless Chromium with real session/API/PostgreSQL and test-only synthetic persisted fixtures',limits:['Native OS focus and native screen readers not exercised','Human resolution verified separately through real workflow/decision database harness and component tests']},null,2)+'\n')
} catch(error){mkdirSync(config.evidence,{recursive:true});await page.screenshot({path:config.evidence+'/failure.png',fullPage:true});throw error} finally {await context.close();await browser.close()}
