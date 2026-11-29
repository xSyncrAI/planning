import { test, type BrowserContext, type Page, type APIRequestContext } from '@playwright/test'
import { spawnSync } from 'node:child_process'
import { randomUUID } from 'node:crypto'
import { mkdirSync, writeFileSync } from 'node:fs'

const origin = process.env.XS_ACCEPTANCE_ORIGIN!
const mail = process.env.XS_ACCEPTANCE_MAIL!
const run = process.env.XS_ACCEPTANCE_RUN!
const secrets = new Set<string>()
function check(value: unknown, label: string): asserts value { if (!value) { console.log('STAGE failed check '+label); throw new Error(label) } }
function stage(label: string) { console.log('STAGE ' + label) }
function pass(label: string) { console.log('PASS ' + label) }
function control(operation: string, data: Record<string,string> = {}) {
  const result = spawnSync(process.env.XS_ACCEPTANCE_PYTHON!, ['-m', 'localdev.acceptance.control'], { cwd: '..', input: JSON.stringify({operation,...data}), encoding: 'utf8', env: process.env })
  check(result.status === 0, 'harness control'); return JSON.parse(result.stdout)
}
async function proof(request: APIRequestContext) {
  const response = await request.get(origin+'/api/v1/auth/csrf', { headers: { Origin: origin } })
  check(response.status() === 200, 'proof bootstrap'); const value = (await response.json()).csrf_token as string; secrets.add(value); return value
}
async function post(request: APIRequestContext, path: string, data: object, token?: string) {
  return request.post(origin+'/api/v1/auth/'+path, {data, headers:{ Origin:origin, 'X-CSRF-Token':token ?? await proof(request) }})
}
async function signIn(page: Page, email: string, password: string) {
  await page.goto('/login'); await page.getByLabel('Email address').fill(email); await page.getByLabel('Password',{exact:true}).fill(password)
  await page.getByRole('button',{name:'Sign in',exact:true}).click()
  await page.getByRole('heading',{name:'Overview',exact:true}).waitFor()
}
async function link(request: APIRequestContext, email: string, path: string) {
  const deadline = Date.now()+15000
  while(Date.now()<deadline) {
    const list = await (await request.get(mail+'/api/v1/messages')).json()
    for(const message of list.messages ?? []) {
      if (!(message.To ?? []).some((to: {Address:string}) => to.Address.toLowerCase() === email)) continue
      const body = await (await request.get(mail+'/api/v1/message/'+message.ID)).json()
      const found = String(body.Text).match(new RegExp(origin.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+'/'+path+'#token=([A-Za-z0-9_-]{43})'))
      if(found) { secrets.add(found[1]); return found[0] }
    }
    await new Promise(resolve=>setTimeout(resolve,150))
  }
  throw new Error('mail deadline')
}
async function cookie(context: BrowserContext) {
  const c=(await context.cookies()).find(c=>c.name==='xs_owner_local'); check(c,'owner cookie'); secrets.add(c.value); return c
}
async function snapshot() { return control('snapshot').digest }

test('complete owner lifecycle and isolation',async ({browser,request})=>{
  check(origin && mail && run,'launcher required')
  const contexts: BrowserContext[]=[]
  const make=async()=>{const c=await browser.newContext({baseURL:origin});contexts.push(c);return c}
  const password='  Synthetic glacier '+run+'  '; const changed='  Synthetic recovery '+run+'  '; secrets.add(password);secrets.add(changed)
  const owners: {context:BrowserContext,page:Page,email:string,org:string,id:string}[]=[]
  try {
    stage('registration and real email verification')
    for(const name of ['A','B']) {
      const context=await make(), page=await context.newPage(), email=`${run}-${name.toLowerCase()}@example.test`
      page.on('response', async response => { const path = new URL(response.url()).pathname; if (path.startsWith('/api/v1/auth/')) { console.log('STAGE HTTP ' + path + ' ' + response.status()); const headers = await response.headersArray(); for (const h of headers) if (h.name.toLowerCase() === 'set-cookie') { const value = h.value.split(';')[0].split('=').slice(1).join('='); if (value) secrets.add(value) }; if (path.endsWith('/csrf') || path.endsWith('/login')) { const body = await response.json().catch(()=>({})); if (body.csrf_token) secrets.add(body.csrf_token) } } })
      await page.goto('/register')
      await page.getByLabel('Full name').fill('Synthetic '+name);await page.getByLabel('Organization name').fill('Synthetic Organization '+name)
      await page.getByLabel('Email address').fill(email);await page.getByLabel('Password',{exact:true}).fill(password)
      await page.getByRole('button',{name:'Create account',exact:true}).click();await page.getByRole('heading',{name:'Verify your email.',exact:true}).waitFor()
      const pending=await post(context.request,'login',{email,password});check(pending.status()===403 && (await pending.json()).error.code==='email_verification_required','pending login denied')
      await page.reload()
      await page.getByRole('button',{name:'Send verification email',exact:true}).click();await page.getByText(/If your account is awaiting verification, a link/).waitFor()
      const url=await link(request,email,'verify-email'), token=url.split('token=')[1]
      const before=await snapshot(); await page.goto(url);await page.getByRole('button',{name:'Verify email',exact:true}).waitFor()
      check(!page.url().includes('#'),'fragment scrub');check(await snapshot()===before,'landing no mutation')
      await page.reload();await page.getByText(/This link is missing or invalid/).waitFor()
      await page.goto('/login');await page.goto(url);await page.getByRole('button',{name:'Verify email',exact:true}).click();await page.getByText('Email verified. You can now sign in.').waitFor()
      check((await context.request.get(origin+'/api/v1/auth/me')).status()===401,'verification no session')
      check((await post(context.request,'verification/confirm',{token})).status()===400,'verification replay')
      check((await post(context.request,'recovery/confirm',{token,password:changed})).status()===400,'wrong purpose')
      await signIn(page,email,password);check(await page.getByText('Synthetic Organization '+name,{exact:true}).count()>0,'real org')
      const fixture=control('seed',{email});owners.push({context,page,email,...fixture})
    }
    pass('two organizations register verify and log in')
    const [a,b]=owners
    stage('organization isolation and CSRF')
    for(const [own,foreign] of [[a,b],[b,a]]) {
      const base=origin+`/api/acceptance/${own.org}/records/`
      check((await own.context.request.get(base+own.id)).status()===200,'own read')
      check((await own.context.request.get(origin+`/api/acceptance/${foreign.org}/records/${foreign.id}`)).status()===403,'foreign org')
      const missing=await own.context.request.get(base+randomUUID()), other=await own.context.request.get(base+foreign.id)
      check(missing.status()===404 && other.status()===404,'foreign missing equivalence')
      check((await missing.json()).error.code===(await other.json()).error.code,'same safe error')
      const token=await proof(own.context.request), foreignProof=await proof(foreign.context.request)
      const before=await snapshot()
      for(const headers of <Record<string,string>[]>[{},{Origin:'https://untrusted.example','X-CSRF-Token':token},{Origin:origin},{Origin:origin,'X-CSRF-Token':'x'.repeat(43)},{Origin:origin,'X-CSRF-Token':foreignProof}]) {
        check((await own.context.request.post(base+own.id,{headers,data:{}})).status()===403,'probe CSRF')
        check((await own.context.request.post(origin+'/api/v1/auth/logout',{headers,data:{}})).status()===403,'logout CSRF')
      }
      check(await snapshot()===before,'rejections unchanged state')
      const fresh=await proof(own.context.request), writeBefore=await snapshot()
      check((await own.context.request.post(base+foreign.id,{headers:{Origin:origin,'X-CSRF-Token':fresh}})).status()===404,'foreign write')
      check(await snapshot()===writeBefore,'foreign write unchanged')
      check((await own.context.request.post(base+own.id,{headers:{Origin:origin,'X-CSRF-Token':fresh}})).status()===200,'own write')
    }
    pass('bidirectional tenant boundary and session CSRF')
    stage('prelogin CSRF mutation matrix')
    const pre=await make(), pretoken=await proof(pre.request), before=await snapshot()
    for(const path of ['register','login','verification/request','verification/confirm','recovery/request','recovery/confirm']) {
      const data=path==='register'?{name:'Synthetic',organization_name:'Denied',email:run+'-denied@example.test',password}:path==='login'?{email:a.email,password}:path.endsWith('confirm')?{token:'x'.repeat(43),password:changed}:{email:a.email}
      for(const headers of <Record<string,string>[]>[{},{Origin:'https://untrusted.example','X-CSRF-Token':pretoken},{Origin:origin},{Origin:origin,'X-CSRF-Token':'x'.repeat(43)}]) {
        check((await pre.request.post(origin+'/api/v1/auth/'+path,{headers,data})).status()===403,'prelogin CSRF denied')
      }
    }
    check(await snapshot()===before,'account CSRF unchanged')
    const login=await post(pre.request,'login',{email:a.email,password},pretoken);check(login.status()===200,'independent login')
    check((await pre.request.post(origin+'/api/v1/auth/logout',{headers:{Origin:origin,'X-CSRF-Token':pretoken}})).status()===403,'consumed prelogin proof')
    pass('account CSRF rejects before mutation')
    stage('recovery and all-session fencing')
    await a.page.goto('/forgot-password');await a.page.getByLabel('Email address').fill(a.email);await a.page.getByRole('button',{name:'Send reset link',exact:true}).click();await a.page.getByText(/If an eligible account matches/).waitFor()
    const reset=await link(request,a.email,'reset-password'), resetToken=reset.split('token=')[1]
    const beforeReset=await snapshot();await a.page.goto(reset);await a.page.getByLabel('New password',{exact:true}).waitFor();check(!a.page.url().includes('#'),'reset fragment scrub');check(await snapshot()===beforeReset,'reset landing no mutation')
    await a.page.getByLabel('New password',{exact:true}).fill(changed);await a.page.getByLabel('Confirm password',{exact:true}).fill(changed)
    await a.page.getByRole('button',{name:'Reset password',exact:true}).click();await a.page.getByText(/Password reset. Sign in with your new password/).waitFor()
    for(const c of [a.context,pre])check((await c.request.get(origin+'/api/v1/auth/me')).status()===401,'all A sessions revoked')
    check((await b.context.request.get(origin+'/api/v1/auth/me')).status()===200,'B unaffected')
    const signedout=await make();check((await post(signedout.request,'login',{email:a.email,password})).status()===401,'old password denied')
    check((await post(signedout.request,'recovery/confirm',{token:resetToken,password:changed})).status()===400,'reset replay denied')
    await signIn(a.page,a.email,changed)
    pass('recovery old credentials and sessions fail B survives')
    stage('logout replay and independent session')
    const independent=await make();check((await post(independent.request,'login',{email:a.email,password:changed})).status()===200,'independent session')
    const old=await cookie(a.context)
    // API proof rotation is independent of the UI; reload before UI sign-out.
    await a.page.reload();await a.page.getByRole('button',{name:'Sign out',exact:true}).click();await a.page.getByRole('heading',{name:'Welcome back.',exact:true}).waitFor()
    const replay=await make();await replay.addCookies([{...old,expires:-1}]);check((await replay.request.get(origin+'/api/v1/auth/me')).status()===401,'logout replay');check((await replay.request.get(origin+`/api/acceptance/${a.org}/records/${a.id}`)).status()===401,'logout replay probe')
    check((await independent.request.get(origin+'/api/v1/auth/me')).status()===200,'logout current only')
    pass('logout revokes current session and replay fails')
    stage('deterministic expiry and private state clearing')
    await signIn(a.page,a.email,changed);const expiring=await cookie(a.context);control('expire',{cookie:expiring.value})
    check((await a.context.request.get(origin+'/api/v1/auth/me')).status()===401,'expired me')
    check((await a.context.request.get(origin+`/api/acceptance/${a.org}/records/${a.id}`)).status()===401,'expired probe')
    await a.page.goto('/batches');await a.page.getByRole('heading',{name:'Welcome back.',exact:true}).waitFor()
    check((await b.context.request.get(origin+'/api/v1/auth/me')).status()===200,'B survives expiry')
    pass('expiry rejects retained cookie and clears workspace')
    stage('responsive keyboard review evidence')
    const evidence=process.env.XS_ACCOUNT_EVIDENCE??'../output/account-acceptance'
    mkdirSync(evidence,{recursive:true})
    for(const width of [1280,390]) {
      await a.page.setViewportSize({width,height:900});await a.page.goto('/login');await a.page.getByLabel('Email address').waitFor()
      await a.page.getByLabel('Email address').fill('bad');await a.page.getByLabel('Password',{exact:true}).fill('short');await a.page.getByLabel('Password',{exact:true}).press('Enter')
      await a.page.getByText('Use between 15 and 128 characters.').waitFor()
      check(await a.page.getByLabel('Email address').evaluate(el=>el===document.activeElement),'invalid focus')
      await a.page.getByLabel('Email address').fill('');await a.page.getByLabel('Password',{exact:true}).fill('')
      check(await a.page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'no overflow')
      await a.page.screenshot({path:`${evidence}/login-${width}.png`})
      for(const route of ['register','verify-email/request','forgot-password','verify-email','reset-password']) {
        await a.page.goto('/'+route)
        await a.page.getByRole('heading',{level:1}).waitFor()
        check(await a.page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'account page no overflow')
        await a.page.screenshot({path:`${evidence}/${route.replaceAll('/','-')}-${width}.png`})
      }
    }
    for(const owner of owners) {
      const storage=await owner.page.evaluate(()=>JSON.stringify([localStorage,sessionStorage,history.state,location.href]))
      for(const secret of secrets) check(!storage.includes(secret),'no secret storage')
    }
    pass('desktop narrow keyboard and secret storage checks')
  } finally { writeFileSync(process.env.XS_ACCEPTANCE_SECRETS!, JSON.stringify([...secrets]), {mode:0o600}); for(const c of contexts)await c.close() }
})
