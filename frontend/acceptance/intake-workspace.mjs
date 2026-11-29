// Invoked only by the disposable Python harness; no secrets or raw errors are logged.
import { chromium,expect } from '@playwright/test'
import { readFileSync,mkdirSync,writeFileSync } from 'node:fs'
import { execFileSync } from 'node:child_process'
const config=JSON.parse(readFileSync(process.env.XS_INTAKE_FIXTURE,'utf8'))
const browser=await chromium.launch({headless:true})
const check=(value,label)=>{if(!value)throw new Error(label)}
const pass=label=>process.stdout.write(`PASS ${label}\n`)
const context=await browser.newContext({viewport:{width:1440,height:1100},acceptDownloads:true})
const page=await context.newPage()
page.setDefaultTimeout(15_000)
let paused=false;let stage="login"
async function selectAlder(){await page.getByLabel('Organization',{exact:true}).click();await page.getByRole('option',{name:'Alder Demo Supply',exact:true}).click()}
try {
  await page.goto(config.origin+'/login')
  await page.getByLabel('Email address',{exact:true}).fill('owner@alder-demo.test')
  await page.getByLabel('Password',{exact:true}).fill(config.passwords.alder)
  await page.getByRole('button',{name:'Sign in',exact:true}).click()
  await page.getByRole('link',{name:'Batches',exact:true}).waitFor()
  const current=await(await context.request.get(config.origin+'/api/v1/auth/me')).json()
  const alder=current.memberships.find(m=>m.organization_name==='Alder Demo Supply')
  await page.getByLabel('Organization',{exact:true}).click();await page.getByRole('option',{name:'Alder Demo Supply',exact:true}).click()
  await page.getByRole('link',{name:'Batches',exact:true}).click()
  await page.getByRole('heading',{level:1,name:'Batches',exact:true}).waitFor()
  if(config.phase==='viewer') {
    await expect(page.getByRole('button',{name:'New batch'})).toHaveCount(0)
    await page.getByRole('link',{name:'View files'}).first().click()
    await page.getByRole('heading',{level:1,name:'Batch files'}).waitFor()
    await expect(page.getByRole('button',{name:'Upload files',exact:true})).toHaveCount(0)
    await expect(page.getByRole('button',{name:'Finalize intake',exact:true})).toHaveCount(0)
    pass('live viewer read-only batch inspection')
  } else {
    await page.getByRole('button',{name:'New batch'}).click()
    await page.getByLabel('Batch name',{exact:true}).fill('Synthetic live intake 054')
    await page.getByRole('button',{name:'Create batch',exact:true}).click()
    await page.getByRole('heading',{level:1,name:'Batch files'}).waitFor()
    const batch=page.url().split('/').at(-1)
    execFileSync('docker',['stop',config.scanner],{stdio:'pipe'});paused=true
    const eml=Buffer.from('Subject: Synthetic\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n<script>inert</script>')
    const picker=page.waitForEvent('filechooser');await page.getByRole('button',{name:'Choose files',exact:true}).focus();await page.keyboard.press('Enter');await picker
    await page.getByLabel('Choose evidence files').setInputFiles([
      {name:'safe.eml',mimeType:'message/rfc822',buffer:eml},
      {name:'safe.csv',mimeType:'text/csv',buffer:Buffer.from('unknown,header\n1,2\n')},
      {name:'safe.pdf',mimeType:'application/pdf',buffer:readFileSync(config.pdf)},
      {name:'spoof.pdf',mimeType:'application/pdf',buffer:Buffer.from('MZ synthetic disguised content')},
    ])
    await page.getByRole('button',{name:'Upload files',exact:true}).click()
    await page.getByRole('heading',{level:1,name:'Batch files'}).waitFor()
    await page.getByText('Upload admitted. Follow the current security-validation status below.',{exact:true}).waitFor()
    stage='pending validation readiness';await expect(page.getByRole('button',{name:'Finalize intake',exact:true})).toBeDisabled()
    await page.getByText(/Scanner unavailable. Validation will retry/).first().waitFor({timeout:45_000})
    stage='validation recovery';execFileSync('docker',['start',config.scanner],{stdio:'pipe'});paused=false
    // Manual refresh also tests the recovery control while real scanner work finishes.
    const deadline=Date.now()+150_000
    while(!await page.getByRole('checkbox',{name:/Exclude spoof.pdf/}).count()) {
      check(Date.now()<deadline,'validation deadline')
      await page.waitForTimeout(1500)
      const refresh=page.getByRole('button',{name:'Refresh status',exact:true})
      if(await refresh.isEnabled())await refresh.click()
    }
    await expect(page.getByRole('button',{name:'Finalize intake',exact:true})).toBeDisabled()
    await page.getByRole('checkbox',{name:/Exclude spoof.pdf/}).check()
    const finalize=page.getByRole('button',{name:'Finalize intake',exact:true})
    await finalize.waitFor()
    while(!await finalize.isEnabled()){check(Date.now()<deadline,'clean validation deadline');await page.waitForTimeout(1000)}
    mkdirSync(config.evidence,{recursive:true})
    await page.evaluate(()=>window.scrollTo(0,0));await page.screenshot({path:config.evidence+'/batch-desktop.png',fullPage:true})
    stage='finalization';await finalize.click();await page.getByRole('button',{name:'Confirm finalization',exact:true}).click()
    await page.getByText(/Intake finalized at/).waitFor()
    pass('real mixed validation and finalization');await page.reload();await selectAlder();await page.getByText(/Intake finalized at/).waitFor()
    await expect(page.getByRole('button',{name:'Upload files',exact:true})).toHaveCount(0)
    await page.getByRole('link',{name:'Browse batch evidence'}).click()
    await page.getByRole('heading',{level:1,name:'Evidence library'}).waitFor()
    await page.getByText('safe.eml',{exact:true}).waitFor()
    await page.reload();await selectAlder();await page.getByText('safe.eml',{exact:true}).waitFor()
    stage='PDF preview';const pdfRow=page.getByText('safe.pdf',{exact:true}).locator('xpath=../..')
    await pdfRow.getByRole('button',{name:'Inspect evidence',exact:true}).click()
    await page.getByRole('dialog').waitFor()
    await expect(page.getByTitle('Original PDF evidence')).toHaveAttribute('src',/^blob:/)
    await page.getByRole('button',{name:'Close evidence'}).click();await page.getByRole('dialog').waitFor({state:'hidden'})
    // Choose the safe email row, never the rejected PDF action.
    stage='email preview';const emailRow=page.getByText('safe.eml',{exact:true}).locator('xpath=../..')
    await emailRow.getByRole('button',{name:'Inspect evidence',exact:true}).click()
    await page.getByRole('dialog').waitFor()
    await page.getByText(/<script>inert<\/script>/).waitFor()
    await expect(page.locator('dialog script')).toHaveCount(0)
    await page.getByRole('button',{name:'Close evidence'}).click();await page.getByRole('dialog').waitFor({state:'hidden'})
    stage='CSV download';const download=page.waitForEvent('download');await page.getByRole('button',{name:'Download CSV'}).click();check((await download).suggestedFilename().endsWith('.csv'),'CSV attachment')
    await page.evaluate(()=>window.scrollTo(0,0));await page.screenshot({path:config.evidence+'/library-desktop.png',fullPage:true})
    stage='organization interruption'
    // Hold a real authorized response across an organization change.
    let release;const held=new Promise(r=>{release=r});let reached;const requested=new Promise(r=>{reached=r})
    await page.route('**/documents/*/content',async route=>{const response=await route.fetch();reached();await held;await route.fulfill({response}).catch(()=>{})},{times:1})
    await emailRow.getByRole('button',{name:'Inspect evidence',exact:true}).click();await requested
    await page.getByLabel('Organization',{exact:true}).click();await page.getByRole('option',{name:'Birch Demo Traders',exact:true}).click()
    release();await page.getByRole('heading',{level:1,name:'Evidence library'}).waitFor()
    await expect(page.getByRole('dialog')).toHaveCount(0)
    await expect(page.getByText('safe.eml',{exact:true})).toHaveCount(0)
    await page.getByLabel('Organization',{exact:true}).click();await page.getByRole('option',{name:'Alder Demo Supply',exact:true}).click()
    await page.getByText('safe.eml',{exact:true}).waitFor()
    pass('live organization switch discards a held real evidence response')
    stage='mobile layout';await page.setViewportSize({width:390,height:844})
    await page.evaluate(()=>window.scrollTo(0,0));await page.screenshot({path:config.evidence+'/library-mobile.png',fullPage:true})
    await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),{message:'mobile overflow'}).toBe(true)
    await page.getByRole('button',{name:'Open navigation menu'}).focus();await page.keyboard.press('Enter');await page.getByRole('link',{name:'Batches',exact:true}).click()
    await page.getByRole('link',{name:'View files'}).first().click();await page.getByText(/Intake finalized at/).waitFor()
    await page.evaluate(()=>window.scrollTo(0,0));await page.screenshot({path:config.evidence+'/batch-mobile.png',fullPage:true})
    await expect.poll(()=>page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),{message:'batch mobile overflow'}).toBe(true)
    const org=alder.organization_id
    const foreign=await browser.newContext();await foreign.request.get(config.origin+'/api/v1/auth/csrf',{headers:{Origin:config.origin}})
    const proof=await (await foreign.request.post(config.origin+'/api/v1/auth/csrf',{headers:{Origin:config.origin}})).json()
    await foreign.request.post(config.origin+'/api/v1/auth/login',{headers:{Origin:config.origin,'X-CSRF-Token':proof.csrf_token},data:{email:'owner@birch-demo.test',password:config.passwords.birch}})
    check((await foreign.request.get(config.origin+`/api/v1/organizations/${org}/batches`)).status()===403,'foreign collection denied')
    const own=await(await foreign.request.get(config.origin+'/api/v1/auth/me')).json()
    check((await foreign.request.get(config.origin+`/api/v1/organizations/${own.memberships[0].organization_id}/batches/${batch}`)).status()===404,'foreign batch denied')
    await foreign.close()
    await page.getByRole('button',{name:'Sign out',exact:true}).click().catch(async()=>{await page.getByRole('button',{name:'Open navigation menu'}).click();await page.getByRole('button',{name:'Sign out',exact:true}).click()})
    await page.getByRole('heading',{name:'Welcome back.'}).waitFor()
    await expect(page.getByText('safe.eml',{exact:true})).toHaveCount(0)
    pass('live create/upload, scanner outage/recovery, mixed validation, explicit exclusion/finalization and reload persistence')
    pass('live PDF/inert EML preview, CSV download, foreign denial, sign-out cleanup and desktop/390px visual evidence')
  }
} catch(e) { mkdirSync(config.evidence,{recursive:true});writeFileSync(config.evidence+'/assertion-failure.json',JSON.stringify({stage,error_type:e?.constructor?.name??'unknown',check:['validation deadline','clean validation deadline'].includes(e?.message)?e.message:null})+'\n');await page.screenshot({path:config.evidence+'/failure.png',fullPage:true}).catch(()=>{});process.stdout.write(`FAIL ${stage} ${e?.stack?.match(/intake-workspace[.]mjs:[0-9]+:[0-9]+/)?.[0]??''}:  ${e instanceof Error ? e.message.split('\n')[0].replace(/https?:\/\/[^ ]+/g,'[url]') : 'unknown'}\n`);process.exitCode=1 }
finally {if(paused)execFileSync('docker',['start',config.scanner],{stdio:'pipe'});await browser.close()}
