// Actual 064 development aggregate against the existing Evaluation workspace.
import {chromium,expect} from '@playwright/test'
import {readFileSync,mkdirSync} from 'node:fs'
const config=JSON.parse(readFileSync(process.env.XS_EVALUATION_FIXTURE,'utf8'))
mkdirSync(config.evidence,{recursive:true,mode:0o700})
const browser=await chromium.launch({headless:true})
try {
 const context=await browser.newContext({viewport:{width:1440,height:1100}})
 await context.addCookies([{name:'xs_owner_local',value:config.secret,url:config.origin,httpOnly:true,sameSite:'Lax'}])
 const page=await context.newPage();page.setDefaultTimeout(20000)
 const errors=[];page.on('pageerror',e=>errors.push(e.message))
 const url=config.origin+'/evaluation?run='+config.run
 await page.goto(url)
 await page.getByRole('heading',{name:config.report.dataset_version,exact:true}).waitFor()
 await expect(page.getByText(/does not establish held-out performance/)).toBeVisible()
 const response=await context.request.get(config.origin+`/api/v1/organizations/${config.org}/evaluations/${config.run}`)
 expect(response.status()).toBe(200)
 expect((await response.json()).report).toEqual(config.report)
 await page.screenshot({path:config.evidence+'/evaluation-desktop.png',fullPage:true})
 if(config.report.aggregate.samples.some(s=>s.path==='pdf')){
  await page.getByRole('combobox',{name:'Path',exact:true}).focus()
  await page.keyboard.press('Enter');await page.getByRole('option',{name:'Pdf',exact:true}).click()
  expect(new URL(page.url()).searchParams.get('path')).toBe('pdf')
  await page.reload()
  await page.getByRole('heading',{name:config.report.dataset_version,exact:true}).waitFor()
  await expect(page.getByRole('combobox',{name:'Path',exact:true})).toContainText('Pdf')
 }
 await page.setViewportSize({width:390,height:844});await page.goto(url)
 await page.getByRole('heading',{name:config.report.dataset_version,exact:true}).waitFor()
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true)
 await page.screenshot({path:config.evidence+'/evaluation-mobile.png',fullPage:true})
 await page.goto(config.origin+'/evaluation')
 await page.getByText(/No published independent held-out/).waitFor()
 expect(errors).toEqual([])
 process.stdout.write('PASS 064 actual development aggregate, API equality, desktop/mobile, filtering and held-out default separation\n')
} finally {await browser.close()}
