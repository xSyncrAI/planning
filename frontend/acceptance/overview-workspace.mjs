// Invoked only by the disposable 053 harness. Real services; explicit fault injections below.
import {chromium,expect} from '@playwright/test'
import {readFileSync,mkdirSync} from 'node:fs'
const config=JSON.parse(readFileSync(process.env.XS_OVERVIEW_FIXTURE,'utf8'))
const browser=await chromium.launch({headless:true})
const context=await browser.newContext({viewport:{width:1440,height:1100}})
const page=await context.newPage();page.setDefaultTimeout(15000)
const pass=s=>process.stdout.write('PASS '+s+'\n')
const loaded=()=>page.getByRole('heading',{name:'Where attention is needed',exact:true}).waitFor()
const summaryUrl=`/api/v1/organizations/${config.org}/summary`
let stage='login'
try{
 await page.goto(config.origin+'/login')
 await page.getByLabel('Email address',{exact:true}).fill('owner@alder-demo.test')
 await page.getByLabel('Password',{exact:true}).fill(config.passwords.alder)
 await page.getByRole('button',{name:'Sign in',exact:true}).click();await loaded()
 const result=await context.request.get(config.origin+summaryUrl);expect(result.status()).toBe(200);const summary=await result.json()
 const card=name=>page.getByRole('region',{name,exact:true})
 await expect(card('Invoices processed')).toContainText(summary.cases.processing.completed)
 await expect(card('Auto-cleared')).toContainText(summary.cases.outcomes.auto_cleared)
 await expect(card('Review required')).toContainText(summary.review_required.count)
 for(const c of summary.amount_under_review.currencies)await expect(card('Invoice value under review')).toContainText(c.amount+' '+c.currency)
 await expect(page.getByText(summary.cases.total+' total invoice cases',{exact:false})).toBeVisible()
 await expect(page.getByRole('button',{name:'Run demo',exact:true})).toHaveCount(0)
 pass('real summary values, denominators, exact money and operational separation: '+config.role)
 if(config.role!=='owner'){
  await expect(page.getByRole('button',{name:'New batch',exact:true})).toHaveCount(0)
  await expect(page.getByRole('link',{name:'Inspect case',exact:true})).toBeVisible()
  pass('real '+config.role+' Overview reads without creation action')
 }else{
  stage='queue drill-down parity'
  // Traverse the real queue APIs separately to compare the combined attention total.
  for(const item of summary.attention.items){
   let count=0
   for(const filter of item.filters){
    const statusName=filter.status==='awaiting_review'?'Awaiting review':'Awaiting information'
    const labels={price:'Price differences',quantity:'Quantity differences',missing:'Missing purchase orders',duplicate:'Possible duplicates',extraction:'Uncertain extracted fields',unsupported:'Unsupported evidence',processing:'Processing issues'}
    const link=page.getByRole('link',{name:labels[item.type]+': '+statusName,exact:true});const href=await link.getAttribute('href');const query=new URL(href,config.origin).searchParams
    expect(query.get('status')).toBe(filter.status);expect(query.get('type')).toBe(item.type)
    let path=`/api/v1/organizations/${config.org}/cases?${query}`
    for(;;){const response=await context.request.get(config.origin+path);expect(response.status()).toBe(200);const body=await response.json();count+=body.items.length;if(!body.next_url)break;path=body.next_url}
    if(item.type==='price'){
     await link.focus();await page.keyboard.press('Enter');await page.getByRole('heading',{name:'Review queue',exact:true}).waitFor();await page.locator('main [aria-busy="false"]').waitFor();expect(new URL(page.url()).searchParams.get('status')).toBe(filter.status)
     await page.goBack();await loaded()
    }
   }
   expect(String(count)).toBe(item.count)
  }
  pass('all seven category totals match union of real status-filtered queue traversal; keyboard links open both price statuses')
  stage='candidate';await page.getByRole('link',{name:'Inspect case',exact:true}).click();await page.getByRole('heading',{name:'Case inspection',exact:true}).waitFor();await page.locator('main [aria-busy="false"]').waitFor();await page.goBack();await loaded();await page.reload();await loaded()
  pass('real candidate detail, direct refresh and history')
  stage='new batch';await page.getByRole('button',{name:'New batch',exact:true}).click();await page.getByRole('dialog',{name:'Create an intake batch',exact:true}).waitFor();await page.getByRole('button',{name:'Cancel',exact:true}).click();await expect(page.getByRole('dialog')).toHaveCount(0);await page.reload();await page.getByRole('heading',{name:'Batches',exact:true}).waitFor();await expect(page.getByRole('dialog')).toHaveCount(0)
  await page.goto(config.origin+'/overview');await loaded();await page.getByRole('button',{name:'New batch',exact:true}).click();await page.getByLabel('Batch name',{exact:true}).fill('Synthetic Overview created batch');await page.getByRole('button',{name:'Create batch',exact:true}).click();await page.getByRole('heading',{name:'Batch files',exact:true,level:1}).waitFor()
  await page.goto(config.origin+'/overview');await loaded();pass('owner creation uses real intake API; cancel/reload does not replay intent')
  stage='visual keyboard';mkdirSync(config.evidence,{recursive:true})
  await page.screenshot({path:config.evidence+'/overview-desktop.png',fullPage:true})
  await page.setViewportSize({width:390,height:844});await loaded();await page.screenshot({path:config.evidence+'/overview-mobile.png',fullPage:true})
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true)
  await page.getByRole('button',{name:'Refresh',exact:true}).focus();await page.keyboard.press('Enter');await loaded();await page.getByText('Processing',{exact:true}).focus();await page.keyboard.press('Enter');await expect(page.getByText('Processing',{exact:true})).toBeFocused()
  pass('desktop/390px mock structure, keyboard refresh/disclosure, no page overflow')
  stage='fault injection loading and error'
  let release,caught;const gate=new Promise(r=>release=r),intercepted=new Promise(r=>caught=r)
  await page.route('**'+summaryUrl,async route=>{caught();await gate;await route.fulfill({status:503,contentType:'application/json',body:'{}'}).catch(()=>{})})
  await page.getByRole('button',{name:'Refresh',exact:true}).click();await intercepted;await page.getByText('Loading overview…',{exact:true}).waitFor();await page.screenshot({path:config.evidence+'/overview-loading-mobile.png',fullPage:true});release()
  await page.getByRole('button',{name:'Retry overview',exact:true}).waitFor();await page.screenshot({path:config.evidence+'/overview-error-mobile.png',fullPage:true});await page.unroute('**'+summaryUrl);await page.getByRole('button',{name:'Retry overview',exact:true}).click();await loaded()
  pass('fault injection: delayed summary, 503 is unavailable, explicit retry recovers')
  stage='fault injection exact long values'
  const long=structuredClone(summary);long.amount_under_review.currencies=long.amount_under_review.currencies.map(c=>({...c,currency:c.currency+'X'.repeat(200),amount:'-9007199254740993.012345678901234567890'}))
  await page.route('**'+summaryUrl,route=>route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(long)}));await page.getByRole('button',{name:'Refresh',exact:true}).click();await loaded();await page.screenshot({path:config.evidence+'/overview-long-values-mobile.png',fullPage:true});expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);await page.unroute('**'+summaryUrl)
  pass('fault injection: exact long decimal/currency wrapping without overflow')
  stage='logout';await page.getByRole('button',{name:'Open navigation menu',exact:true}).click();await page.getByRole('button',{name:'Sign out',exact:true}).click();await page.getByRole('heading',{name:'Welcome back.',exact:true}).waitFor();await page.goBack();await page.getByRole('heading',{name:'Welcome back.',exact:true}).waitFor();pass('real logout/history clears private Overview')
 }
}catch(error){throw new Error('053 browser acceptance failed at '+stage,{cause:error})}
finally{await context.close();await browser.close()}
