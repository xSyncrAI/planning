// Credential-free browser regression. Uses real React/session revalidation and
// Chromium file-chooser events; API responses are synthetic in-memory fixtures.
import assert from 'node:assert/strict'
import { chromium, expect } from '@playwright/test'
import { createServer } from 'vite'

const org='20000000-0000-4000-8000-000000000001'
const batch='30000000-0000-4000-8000-000000000001'
const profile={user:{id:'10000000-0000-4000-8000-000000000001',display_name:'Synthetic owner',email:'owner@example.test'},expires_at:'2099-01-01T00:00:00Z',memberships:[{organization_id:org,organization_name:'Synthetic org',role:'owner'}]}
const files=[{name:'picker-invoices.csv',mimeType:'text/csv',buffer:Buffer.from('synthetic invoice')},{name:'picker-receipts.csv',mimeType:'text/csv',buffer:Buffer.from('synthetic receipt')}]
const server=await createServer({server:{host:'127.0.0.1',port:0},logLevel:'error'})
let browser
try {
  await server.listen()
  const origin=`http://127.0.0.1:${server.httpServer.address().port}`
  browser=await chromium.launch({executablePath:process.env.XS_CHROMIUM_EXECUTABLE||undefined,headless:true})
  for(const timing of ['after-check','during-check']) {
    const context=await browser.newContext()
    await context.route('**/*',route=>new URL(route.request().url()).origin===origin?route.continue():route.abort())
    const page=await context.newPage();page.setDefaultTimeout(10_000)
    let checks=0,hold=false,release
    const uploads=[]
    await page.route(origin+'/api/**',async route=>{
      const request=route.request();const path=new URL(request.url()).pathname
      let status=200,value
      if(path.endsWith('/auth/me')) {
        checks++
        if(hold)await new Promise(resolve=>{release=resolve})
        value=profile
      } else if(path.endsWith('/csrf'))value={csrf_token:'a'.repeat(43)}
      // Shell progress discovery (added after this harness was written): no active runs.
      else if(path.endsWith('/analysis-progress'))value={items:[],next_cursor:null}
      // Batch AI usage panel (also added after this harness): no recorded calls.
      else if(path.endsWith(`/batches/${batch}/ai-usage`))value={organization_id:org,batch_id:batch,call_count:0,unconfirmed_calls:0,unknown_usage_calls:0,input_tokens:0,output_tokens:0,total_tokens:0,stages:['extraction','matching','explanation'].map(stage=>({stage,call_count:0,unconfirmed_calls:0,unknown_usage_calls:0,input_tokens:0,output_tokens:0}))}
      else if(path.endsWith(`/batches/${batch}`))value={id:batch,organization_id:org,name:'Synthetic picker regression',state:'staging',intakes:[],finalization:null}
      else if(path.endsWith(`/batches/${batch}/documents`)&&request.method()==='POST') {
        uploads.push({headers:request.headers(),body:request.postDataBuffer()})
        status=uploads.length===1?503:201
        value=status===503?{error:{code:'dependency_unavailable',details:[]}}:{occurrence_id:batch,document_ids:[org,batch]}
      } else throw new Error('Unexpected fixture API request: '+path)
      await route.fulfill({status,contentType:'application/json',body:JSON.stringify(value)})
    })
    try {
      await page.goto(origin+`/batches/${batch}`)
      await page.getByRole('button',{name:'Choose files',exact:true}).waitFor()
      const input=await page.getByLabel('Choose evidence files').elementHandle()
      const chooserEvent=page.waitForEvent('filechooser')
      await page.getByRole('button',{name:'Choose files',exact:true}).click()
      const chooser=await chooserEvent
      assert.equal(chooser.isMultiple(),true)
      const previous=checks
      hold=timing==='during-check'
      await page.evaluate(()=>window.dispatchEvent(new Event('focus')))
      await expect.poll(()=>checks).toBeGreaterThan(previous)
      await expect.poll(()=>input.evaluate(el=>el.isConnected)).toBe(false)
      if(!hold)await page.getByRole('button',{name:'Choose files',exact:true}).waitFor()
      // Chromium retains the original element for the outstanding OS picker.
      // Deliver to that actual detached element, never a replacement locator.
      await chooser.setFiles(files)
      if(hold){hold=false;release()}
      await expect(page.getByText('picker-invoices.csv · 17 bytes',{exact:true})).toBeVisible()
      await expect(page.getByText('picker-receipts.csv · 17 bytes',{exact:true})).toBeVisible()
      await expect(page.getByRole('button',{name:'Upload files',exact:true})).toBeEnabled()
      assert.equal(uploads.length,0,'selection alone must not submit')
      await page.getByRole('button',{name:'Upload files',exact:true}).click()
      await expect(page.getByRole('button',{name:'Retry identical upload',exact:true})).toBeEnabled()
      await page.getByRole('button',{name:'Retry identical upload',exact:true}).click()
      await expect(page.getByRole('status')).toHaveText('Upload admitted. Follow the current security-validation status below.')
      assert.equal(uploads.length,2)
      assert.equal(uploads[0].headers['idempotency-key'],uploads[1].headers['idempotency-key'])
      assert.equal(uploads[0].headers['x-csrf-token'],'a'.repeat(43))
      // Multipart boundaries may change; ordered filenames and bytes may not.
      for(const upload of uploads){const body=upload.body.toString();assert(body.indexOf(files[0].name)<body.indexOf(files[1].name));for(const file of files){assert(body.includes(file.name));assert(body.includes(file.buffer.toString()))}}
      console.log(`PASS ${timing}: detached native multi-file selection, explicit submission and identical retry`)
    } finally { if(release)release();await context.close() }
  }
} finally { await browser?.close();await server.close() }
