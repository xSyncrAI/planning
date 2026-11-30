// Credential-free browser regression for the workspace shell during access checks.
// Real React/session revalidation in Chromium; API responses are synthetic fixtures and
// every current-account check is held for 400 ms. Checks, on each sidebar transition,
// that route labels never disappear, the visible footer does not move, the held page
// heading sits where the destination's heading lands, and that a click delivered right
// after the window regains focus still navigates — only once the check succeeds.
import assert from 'node:assert/strict'
import { chromium } from '@playwright/test'
import { createServer } from 'vite'

const org = '20000000-0000-4000-8000-000000000001'
const batch = '30000000-0000-4000-8000-000000000001'
const doc = '40000000-0000-4000-8000-000000000001'
const profile = { user: { id: '10000000-0000-4000-8000-000000000001', display_name: 'Synthetic owner', email: 'owner@example.test' }, expires_at: '2099-01-01T00:00:00Z', memberships: [{ organization_id: org, organization_name: 'Synthetic org', role: 'owner' }] }
const created = '2026-11-19T00:00:00Z'
const documentRow = { id: doc, organization_id: org, batch_id: batch, batch_name: 'Synthetic batch', created_at: created, filename: 'synthetic-invoices.csv', ordinal: 0, byte_count: 10, state: 'validated', failure_code: null, validation: { state: 'succeeded', detected_profile: 'csv', reason: null }, normalization: { state: 'succeeded', reason: null }, disposition: 'unfinalized' }
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms))
const server = await createServer({ server: { host: '127.0.0.1', port: 0 }, logLevel: 'error' })
let browser
try {
  await server.listen()
  const origin = `http://127.0.0.1:${server.httpServer.address().port}`
  browser = await chromium.launch({ executablePath: process.env.XS_CHROMIUM_EXECUTABLE || undefined, headless: true })
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  await context.route('**/*', route => new URL(route.request().url()).origin === origin ? route.continue() : route.abort())
  const page = await context.newPage(); page.setDefaultTimeout(10_000)
  let meStatus = 200, checks = 0
  await page.route(origin + '/api/**', async route => {
    const path = new URL(route.request().url()).pathname
    let status = 200, value
    if (path.endsWith('/auth/me')) { checks++; await sleep(400); status = meStatus; value = status === 200 ? profile : { error: { code: 'not_authenticated', details: [] } } }
    else if (path.endsWith('/analysis-progress')) value = { items: [], next_cursor: null }
    else if (path.endsWith(`/batches/${batch}/ai-usage`)) value = {organization_id:org,batch_id:batch,call_count:0,unconfirmed_calls:0,unknown_usage_calls:0,input_tokens:0,output_tokens:0,total_tokens:0,stages:['extraction','matching','explanation'].map(stage=>({stage,call_count:0,unconfirmed_calls:0,unknown_usage_calls:0,input_tokens:0,output_tokens:0}))}
    else if (path.endsWith(`/batches/${batch}`)) value = { id: batch, organization_id: org, name: 'Synthetic batch', state: 'staging', intakes: [], finalization: null }
    else if (path.endsWith('/batches')) value = { items: [{ id: batch, organization_id: org, name: 'Synthetic batch', state: 'staging', created_at: created }], next_cursor: null }
    // Enough evidence rows to make a long page for the scroll check.
    else if (path.endsWith('/documents')) value = { items: Array.from({ length: 40 }, (_, i) => ({ ...documentRow, id: `40000000-0000-4000-8000-${String(i).padStart(12, '0')}`, filename: `synthetic-${i}.csv`, ordinal: i })), next_cursor: null }
    else throw new Error('Unexpected fixture API request: ' + path)
    await route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(value) })
  })
  await page.addInitScript(() => {
    const samples = window.__shellSamples = []
    const tick = () => {
      const footer = document.querySelector('main footer')?.getBoundingClientRect()
      const heading = document.querySelector('main .MuiTypography-h1')?.getBoundingClientRect()
      samples.push({
        path: location.pathname,
        labels: [...document.querySelectorAll('.MuiDrawer-paper [data-route]')].filter(e => e.getBoundingClientRect().height > 0 && e.textContent.trim()).length,
        footer: footer && footer.top < innerHeight ? Math.round(footer.top) : null,
        heading: heading ? Math.round(heading.top) : null,
        busy: document.querySelector('main')?.getAttribute('aria-busy'),
      })
      requestAnimationFrame(tick)
    }
    requestAnimationFrame(tick)
  })
  const reset = () => page.evaluate(() => { window.__shellSamples.length = 0 })
  const samples = () => page.evaluate(() => window.__shellSamples)
  // Ready = the destination's own heading is rendered (not the held view's hidden copy)
// and access is confirmed. The URL alone changes a frame before React renders.
const headings = { '/clients': 'Client requests', '/evidence': 'Evidence library', '/batches': 'Batches', [`/batches/${batch}`]: 'Batch files' }
const ready = path => page.waitForFunction(([p, h]) => location.pathname === p && document.querySelector('main')?.getAttribute('aria-busy') === 'false' &&
  [...document.querySelectorAll('main h1')].some(e => e.textContent.trim() === h && !e.closest('[aria-hidden="true"]')), [path, headings[path]])

  await page.goto(origin + '/clients'); await ready('/clients')
  for (const [label, path] of [['Evidence library', '/evidence'], ['Batches', '/batches'], ['Client requests', '/clients']]) {
    await page.waitForTimeout(300); await reset()
    await page.locator('#workspace-navigation').getByText(label, { exact: true }).click()
    await ready(path); await page.waitForTimeout(500)
    const run = await samples()
    const held = run.filter(s => s.busy === 'true')
    assert.ok(held.length > 5, `${path}: the check was held across frames`)
    assert.ok(run.every(s => s.labels === 6), `${path}: all six sidebar labels stay visible`)
    const footers = [...new Set(run.map(s => s.footer).filter(v => v !== null))]
    assert.ok(footers.length === 0 || Math.max(...footers) - Math.min(...footers) <= 1, `${path}: visible footer stays put (${footers.join(', ') || 'below the fold'})`)
    const settled = run.at(-1).heading, pending = held.at(-1).heading
    assert.ok(Math.abs(settled - pending) <= 1, `${path}: held heading ${pending} matches destination heading ${settled}`)
    console.log(`PASS ${path}: labels 6/6, footer ${footers.join('/') || 'below the fold'}, heading ${pending}→${settled}, ${held.length} held frames`)
  }
  // Batch detail from its list link.
  await page.goto(origin + '/batches'); await ready('/batches'); await page.waitForTimeout(300); await reset()
  await page.getByRole('link', { name: 'View files' }).click(); await ready(`/batches/${batch}`); await page.waitForTimeout(500)
  {
    const run = await samples(), held = run.filter(s => s.busy === 'true')
    assert.ok(run.every(s => s.labels === 6), 'batch detail: labels stay visible')
    assert.ok(Math.abs(run.at(-1).heading - held.at(-1).heading) <= 1, 'batch detail: heading position kept')
    console.log(`PASS batch detail: heading ${held.at(-1).heading}→${run.at(-1).heading}`)
  }
  // Refocus click: Chrome delivers window focus just before the press that caused it.
  await page.goto(origin + '/evidence'); await ready('/evidence'); await page.waitForTimeout(300)
  const before = checks
  const row = await page.locator('#workspace-navigation a[href="/clients"]').boundingBox()
  await page.evaluate(() => window.dispatchEvent(new Event('focus')))
  await page.waitForFunction(() => document.querySelector('main')?.getAttribute('aria-busy') === 'true')
  await page.mouse.click(row.x + row.width / 2, row.y + row.height / 2)
  assert.equal(new URL(page.url()).pathname, '/evidence', 'no navigation while the check is held')
  await reset(); await ready('/clients')
  // Between the check and the replayed navigation the page being left must not reappear.
  const replay = await samples()
  assert.ok(replay.every(s => s.path === '/clients' || s.busy === 'true'), 'the page being left is not shown again before the replay')
  assert.ok(checks >= before + 2, 'the replayed navigation ran its own route check')
  console.log('PASS refocus click: held, then navigated to /clients after the check')
  // The check can finish while the button is still down: the pressed placeholder row is
  // replaced by the link and Chrome then sends no click. The press must still navigate.
  await page.waitForTimeout(300)
  const slow = await page.locator('#workspace-navigation a[href="/evidence"]').boundingBox()
  await page.evaluate(() => window.dispatchEvent(new Event('focus')))
  await page.waitForFunction(() => document.querySelector('main')?.getAttribute('aria-busy') === 'true')
  await page.mouse.move(slow.x + slow.width / 2, slow.y + slow.height / 2); await page.mouse.down()
  await page.waitForFunction(() => document.querySelector('main')?.getAttribute('aria-busy') === 'false')
  await page.mouse.up()
  await ready('/evidence')
  console.log('PASS press held across the end of the check: navigated to /evidence once')
  // A recheck of the same long page keeps the reading position while it remounts.
  await page.waitForTimeout(300)
  await page.evaluate(() => window.scrollTo(0, 500)); await page.waitForTimeout(200)
  await page.evaluate(() => window.dispatchEvent(new Event('focus')))
  await page.waitForFunction(() => document.querySelector('main')?.getAttribute('aria-busy') === 'true')
  await ready('/evidence'); await page.getByText('synthetic-39.csv').waitFor(); await page.waitForTimeout(300)
  const kept = await page.evaluate(() => scrollY)
  assert.equal(kept, 500, `scroll position kept across a same-page recheck (was ${kept})`)
  console.log('PASS same-page recheck keeps the reading position (scrollY 500)')
  // Revoked during a held check: frame removed, intent discarded, no private text.
  await page.waitForTimeout(300)
  meStatus = 401
  const target = await page.locator('#workspace-navigation a[href="/batches"]').boundingBox()
  await page.evaluate(() => window.dispatchEvent(new Event('focus')))
  await page.waitForFunction(() => document.querySelector('main')?.getAttribute('aria-busy') === 'true')
  await page.mouse.click(target.x + target.width / 2, target.y + target.height / 2)
  await page.waitForURL('**/login')
  await page.waitForTimeout(600)
  assert.equal(new URL(page.url()).pathname, '/login', 'queued navigation is discarded after 401')
  assert.equal(await page.getByLabel('Workspace menu').count(), 0, 'frame removed')
  for (const text of ['Synthetic owner', 'owner@example.test', 'Synthetic org', 'synthetic-0.csv']) assert.equal(await page.getByText(text, { exact: true }).count(), 0, `${text} removed`)
  console.log('PASS revoked during hold: signed out, queued navigation dropped, no private text')
} finally {
  await browser?.close()
  await server.close()
}
