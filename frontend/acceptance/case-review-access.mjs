import {chromium,expect} from '@playwright/test'
import {readFileSync,writeFileSync} from 'node:fs'
const config=JSON.parse(readFileSync(process.env.XS_DECISION_FIXTURE,'utf8'))
const browser=await chromium.launch({headless:true}),context=await browser.newContext({viewport:{width:390,height:1000}}),page=await context.newPage();page.setDefaultTimeout(25000)
try{
 await page.goto(config.origin+'/login');await page.getByLabel('Email address',{exact:true}).fill('owner@alder-demo.test');await page.getByLabel('Password',{exact:true}).fill(config.passwords.alder);await page.getByRole('button',{name:'Sign in',exact:true}).click();await page.getByRole('heading',{name:'Overview',exact:true}).waitFor()
 await page.goto(config.origin+'/review/'+config.access_case);await page.getByRole('heading',{name:'Case inspection',exact:true}).waitFor();await page.getByRole('button',{name:'Analysis runs',exact:true}).click();await page.getByRole('button',{name:'Inspect run',exact:true}).first().click();await expect(page.getByRole('region',{name:'Selected historical run',exact:true})).toBeVisible();await expect(page.getByRole('button',{name:'Inspect relationships',exact:true})).toHaveCount(0);await expect(page.getByRole('button',{name:'Prepare a correction',exact:true})).toHaveCount(0);await expect(page.getByRole('button',{name:'Prepare a decision',exact:true})).toHaveCount(0)
 const denied=await context.request.get(`${config.origin}/api/v1/organizations/${config.org}/cases/${config.access_case}/link-targets?relation=po`);expect(denied.status()).toBe(403)
 await page.screenshot({path:config.evidence+'/viewer-history-390.png',fullPage:false});console.log('PASS real viewer reads pinned history while owner edits/discovery remain unavailable')
 if(config.owner_journey){
  const proof=await (await context.request.post(config.origin+'/api/v1/auth/csrf',{headers:{Origin:config.origin}})).json()
  for(const action of ['corrections','decisions','analysis']){
   const response=await context.request.post(`${config.origin}/api/v1/organizations/${config.org}/cases/${config.access_case}/${action}`,{headers:{Origin:config.origin,'X-CSRF-Token':proof.csrf_token},data:{}})
   expect(response.status()).toBe(403)
  }
  console.log('PASS 069 real viewer cannot correct, decide or rerun produced cases')
 }
 writeFileSync(config.access_signal,'ready');await expect.poll(()=>readFileSync(config.access_signal,'utf8'),{timeout:60000,intervals:[250,500,1000]}).toBe('revoked')
 await page.evaluate(()=>window.dispatchEvent(new Event('focus')));await page.getByRole('heading',{name:'No workspace access',exact:true}).waitFor();await expect(page.getByRole('region',{name:'Selected historical run',exact:true})).toHaveCount(0);await expect(page.getByText('Supplier evidence',{exact:true})).toHaveCount(0);console.log('PASS real membership revocation discards private review/history and recovery after foreground validation')
 writeFileSync(config.evidence+'/access-acceptance.json',JSON.stringify({checks:['real viewer pinned history and owner write/discovery denial','real membership revocation and private unmount'],frontend_source_sha256:config.frontend_source_sha256,limits:['Headless Chromium; native OS focus/screen readers untested']},null,2)+'\n')
}finally{await context.close();await browser.close()}
