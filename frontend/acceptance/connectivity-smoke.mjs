// Launcher-owned real browser phases; no response interception or product probes.
import { chromium, expect } from '@playwright/test'
import { createInterface } from 'node:readline'
const lines = createInterface({ input: process.stdin })[Symbol.asyncIterator]()
const send = value => console.log(JSON.stringify(value))
async function receive(expected) {
  const line = await lines.next()
  if (line.done || JSON.parse(line.value).action !== expected) throw new Error('protocol')
}
if (process.argv[2] === '--preflight') {
  const { existsSync, readFileSync } = await import('node:fs')
  const lock = JSON.parse(readFileSync('package-lock.json'))
  const installed = JSON.parse(readFileSync('node_modules/@playwright/test/package.json'))
  if (installed.version !== lock.packages['node_modules/@playwright/test'].version || !existsSync(chromium.executablePath())) process.exit(1)
  process.exit(0)
}
const [origin, phase] = process.argv.slice(2)
if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(origin) || !['success','workflow','api','database'].includes(phase)) process.exit(2)
const browser = await chromium.launch()
const context = await browser.newContext()
const page = await context.newPage()
page.setDefaultTimeout(10000)
page.setDefaultNavigationTimeout(15000)
const ids = new Set()
let stage = 'open'
async function submit(success = true) {
  await page.getByLabel('Demo message', { exact: true }).fill('  Hello   xSyncrAI  ')
  const request = page.waitForRequest(r => r.url() === origin+'/api/v1/demo-runs' && r.method() === 'POST')
  const response = success || phase === 'workflow' ? page.waitForResponse(r => r.url() === origin+'/api/v1/demo-runs' && r.request().method() === 'POST') : null
  await page.getByRole('button', { name: 'Run demo', exact: true }).click()
  const payload = (await request).postDataJSON()
  expect(payload.schema_version).toBe('1.0')
  expect(payload.message).toBe('  Hello   xSyncrAI  ')
  expect(payload.request_id).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/)
  expect(ids.has(payload.request_id)).toBe(false); ids.add(payload.request_id)
  if (success) {
    const reply = await response
    expect(reply.status()).toBe(200)
    expect(await reply.json()).toEqual({schema_version:'1.0',request_id:payload.request_id,workflow_version:'demo-v1',status:'completed',demo:true,normalized_message:'Hello xSyncrAI',steps:['normalize_message','build_result']})
    await expect(page.getByText('Diagnostic round trip complete', {exact:true})).toBeVisible()
    for (const text of ['Request ID: '+payload.request_id,'Normalized message: Hello xSyncrAI','Workflow version: demo-v1','Executed steps: normalize_message → build_result']) await expect(page.getByText(text,{exact:true})).toBeVisible()
    await expect(page.getByRole('alert')).toHaveCount(0)
  } else {
    if (phase === 'workflow') {
      const reply = await response
      expect(reply.status()).toBe(503)
      const body = await reply.json()
      expect(body.error.code).toBe('workflow_unavailable');expect(body.error.request_id).toBe(payload.request_id)
      await expect(page.getByRole('alert')).toContainText('workflow service is unavailable')
    } else await expect(page.getByRole('alert')).toContainText('application API')
    await expect(page.getByText('Diagnostic round trip complete',{exact:true})).toHaveCount(0)
    await expect(page.getByRole('button',{name:'Run demo',exact:true})).toBeEnabled()
  }
}
try {
  await page.goto(origin+'/diagnostics')
  stage='initial'; await submit()
  if (['workflow','api'].includes(phase)) {
    send({event:'stop',service:phase});await receive('stopped')
    stage='outage';await submit(false)
    send({event:'restore',service:phase});await receive('restored')
    stage='recovery';await submit()
  }
  send({event:'done',ids:[...ids]})
} catch {
  send({event:'failed',stage}); process.exitCode=1
} finally {
  await context.close();await browser.close();process.stdin.destroy()
}
