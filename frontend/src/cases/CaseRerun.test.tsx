import { StrictMode } from 'react'
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { App } from '../app/App'
import { createSessionRuntime } from '../session/runtime'
import { recoveryKey, restore } from '../intake/analysisRecovery'
import type { CaseDetail } from './api'
import { CaseRerun } from './CaseRerun'
import { id, org, row } from './fixtures.test-support'

const actorId = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'
const batchId = 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb'
const submissionId = 'cccccccc-cccc-4ccc-8ccc-cccccccccccc'
const orgPath = `/api/v1/organizations/${org}`
const base = `${orgPath}/cases/${id}`
const readyPath = base + '/analysis-readiness'
const writePath = base + '/analysis'
const csrfPath = '/api/v1/auth/csrf'
const key = recoveryKey(actorId, org, batchId, id)
const firstProof = 'a'.repeat(43)
const secondProof = 'b'.repeat(43)
const receipt = {
  id: submissionId,
  batch_id: batchId,
  case_id: id,
  request_count: 1,
  context_generation: '3',
  requests_url: `${orgPath}/batches/${batchId}/analysis-submissions/${submissionId}/requests`,
}
const configuration = {
  business_pack_id: 'procure_to_pay',
  pack_version: 'fixture-v0.1',
  rule_set_id: submissionId,
  schema_version: 'application-analysis-v1',
  evaluator_version: 'fixture-v0.1-zero-v1',
  definition_fingerprint: 'f'.repeat(64),
}
const readiness = {
  allowed: true,
  owner_eligible: true,
  reason_codes: [],
  configuration,
  expected_case_version: '7',
  expected_context_generation: '3',
  submission: { ...receipt, case_id: null, request_count: 3 },
}
const detail: CaseDetail = {
  ...row({ batch_id: batchId, version: '7' }) as CaseDetail,
  status: 'stale',
  accepted_analysis: null,
  state: { processing: 'completed', analysis_freshness: 'stale', current_outcome: null, last_accepted_outcome: 'auto_cleared', can_close: false },
}
const unauthorized = vi.fn()
const onRefresh = vi.fn()
const onQueued = vi.fn()
const json = (value: unknown, status = 200) => new Response(JSON.stringify(value), { status })
const wire = vi.fn(async (path: string, _init?: RequestInit) => {
  if (path === readyPath) return json(readiness)
  if (path === csrfPath) return json({ csrf_token: firstProof })
  if (path === writePath) return json(receipt, 202)
  return json({}, 404)
})
const writes = () => wire.mock.calls.filter(([path]) => path === writePath)

function open(current = detail) {
  return render(<StrictMode><CaseRerun org={org} actorId={actorId} detail={current} unauthorized={unauthorized} onRefresh={onRefresh} onQueued={onQueued}/></StrictMode>)
}

async function prepare() {
  await userEvent.click(screen.getByRole('button', { name: 'Check rerun readiness' }))
  return screen.findByRole('button', { name: 'Rerun checks' })
}

beforeEach(() => {
  vi.stubGlobal('fetch', wire)
  vi.stubGlobal('matchMedia', vi.fn((query: string) => ({ matches: true, media: query, addEventListener: vi.fn(), removeEventListener: vi.fn() })))
  vi.stubGlobal('scrollTo', vi.fn())
})

afterEach(() => {
  vi.unstubAllGlobals()
  wire.mockReset()
  vi.clearAllMocks()
  sessionStorage.clear()
})

it('requires readiness and explicit confirmation despite the existing batch receipt, then queues only this invoice', async () => {
  open()
  expect(wire).not.toHaveBeenCalled()
  await prepare()
  expect(wire.mock.calls.map(([path]) => path)).toEqual([readyPath])
  expect(onQueued).not.toHaveBeenCalled()
  await userEvent.click(screen.getByRole('button', { name: 'Cancel rerun' }))
  expect(wire.mock.calls).toHaveLength(1)
  let release!: (response: Response) => void
  wire.mockResolvedValueOnce(json(readiness)).mockResolvedValueOnce(json({ csrf_token: firstProof }))
    .mockImplementationOnce(async () => new Promise(resolve => { release = resolve }))
  await userEvent.dblClick(await prepare())
  expect(writes()).toHaveLength(1)
  await act(async () => release(json(receipt, 202)))
  await waitFor(() => expect(onQueued).toHaveBeenCalledTimes(1))
  expect(writes()).toHaveLength(1)
  expect(wire.mock.calls.map(([path]) => path)).toEqual([readyPath, readyPath, csrfPath, writePath])
  const [, init] = writes()[0]
  expect(init).toMatchObject({ method: 'POST', credentials: 'same-origin', cache: 'no-store', redirect: 'error',
    headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': firstProof, 'Idempotency-Key': expect.any(String) } })
  expect(JSON.parse(init?.body as string)).toEqual({ ...configuration, expected_context_generation: '3', expected_case_version: '7' })
  expect(restore(key, true)).toBeNull()
})

it('blocks mismatched readiness until refresh and sends no mutation', async () => {
  wire.mockResolvedValueOnce(json({ ...readiness, expected_case_version: '8' }))
  open()
  await userEvent.click(screen.getByRole('button', { name: 'Check rerun readiness' }))
  await screen.findByText(/Case access or inputs changed/)
  await userEvent.click(screen.getByRole('button', { name: 'Refresh case' }))
  expect(onRefresh).toHaveBeenCalledTimes(1)
  expect(wire.mock.calls.map(([path]) => path)).toEqual([readyPath])
})

it('shows only bounded readiness copy and never offers a write when blocked', async () => {
  wire.mockResolvedValueOnce(json({ ...readiness, allowed: false, reason_codes: ['evidence_not_ready', 'private response text'] }))
  open()
  await userEvent.click(screen.getByRole('button', { name: 'Check rerun readiness' }))
  expect(await screen.findByText(/Included files need current security/)).toBeVisible()
  expect(screen.queryByText(/private response text/)).not.toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Rerun checks' })).not.toBeInTheDocument()
  expect(wire.mock.calls).toHaveLength(1)
})

it('recovers an uncertain submission after remount while queued, with fresh proof and identical command', async () => {
  wire.mockResolvedValueOnce(json(readiness))
    .mockResolvedValueOnce(json({ csrf_token: firstProof }))
    .mockRejectedValueOnce(new TypeError('Connection lost'))
    .mockResolvedValueOnce(json({ csrf_token: secondProof }))
    .mockResolvedValueOnce(json(receipt, 202))
  const view = open()
  await userEvent.click(await prepare())
  expect(await screen.findByRole('heading', { name: 'Rerun outcome unconfirmed' })).toHaveFocus()
  expect(writes()).toHaveLength(1)
  expect(restore(key, true)).toBeTruthy()
  view.unmount()
  open({ ...detail, version: '8', state: { ...detail.state, processing: 'queued' } })
  await userEvent.click(screen.getByRole('button', { name: 'Retry same rerun' }))
  await waitFor(() => expect(onQueued).toHaveBeenCalledTimes(1))
  expect(wire.mock.calls.map(([path]) => path)).toEqual([readyPath, csrfPath, writePath, csrfPath, writePath])
  const first = writes()[0][1]
  const retry = writes()[1][1]
  expect(first?.body).toEqual(retry?.body)
  expect(retry?.headers).toMatchObject({ 'X-CSRF-Token': secondProof, 'Idempotency-Key': new Headers(first?.headers).get('Idempotency-Key') })
  expect(restore(key, true)).toBeNull()
})

it.each([['case_id', null], ['batch_id', id], ['request_count', 2], ['context_generation', '4']])('keeps the command on a receipt with wrong %s', async (field, invalid) => {
  wire.mockResolvedValueOnce(json(readiness)).mockResolvedValueOnce(json({ csrf_token: firstProof }))
    .mockResolvedValueOnce(json({ ...receipt, [field]: invalid }, 202))
  open()
  await userEvent.click(await prepare())
  expect(await screen.findByRole('button', { name: 'Retry same rerun' })).toBeVisible()
  expect(onQueued).not.toHaveBeenCalled()
  expect(restore(key, true)).toBeTruthy()
})

it('does not hold an unsent command after proof failure', async () => {
  wire.mockResolvedValueOnce(json(readiness)).mockResolvedValueOnce(json({}, 503))
  open()
  await userEvent.click(await prepare())
  expect(await screen.findByText(/No rerun request was sent/)).toBeVisible()
  expect(writes()).toHaveLength(0)
  expect(restore(key, true)).toBeNull()
  expect(screen.getByRole('button', { name: 'Rerun checks' })).toBeVisible()
})

it('clears the command after a definite conflict and requires a fresh case', async () => {
  wire.mockResolvedValueOnce(json(readiness)).mockResolvedValueOnce(json({ csrf_token: firstProof })).mockResolvedValueOnce(json({}, 409))
  open()
  await userEvent.click(await prepare())
  expect(await screen.findByRole('button', { name: 'Refresh case' })).toBeVisible()
  expect(restore(key, true)).toBeNull()
  expect(onQueued).not.toHaveBeenCalled()
})

it('ignores a late response after the case unmounts', async () => {
  let release!: (response: Response) => void
  wire.mockResolvedValueOnce(json(readiness)).mockResolvedValueOnce(json({ csrf_token: firstProof }))
    .mockImplementationOnce(async () => new Promise(resolve => { release = resolve }))
  const view = open()
  await userEvent.click(await prepare())
  await waitFor(() => expect(writes()).toHaveLength(1))
  view.unmount()
  await act(async () => release(json({}, 401)))
  expect(unauthorized).not.toHaveBeenCalled()
  expect(onQueued).not.toHaveBeenCalled()
})

it.each(['owner', 'reviewer', 'viewer', 'rejected', 'running'])('wires the case route for %s', async role => {
  let queued = false
  wire.mockImplementation(async path => {
    if (path === '/api/v1/auth/me') return json({ user: { id: actorId, display_name: 'Synthetic Owner', email: 'owner@example.test' },
      expires_at: '2099-01-01T00:00:00Z', memberships: [{ organization_id: org, organization_name: 'Org', role: ['reviewer', 'viewer'].includes(role) ? role : 'owner' }] })
    if (path === base) return json({ ...detail,
      status: role === 'rejected' ? 'rejected' : detail.status,
      version: queued ? '8' : detail.version,
      state: { ...detail.state, processing: role === 'running' || queued ? 'queued' : detail.state.processing },
    })
    if (path === readyPath) return json(readiness)
    if (path === csrfPath) return json({ csrf_token: firstProof })
    if (path === writePath) { queued = true; return json(receipt, 202) }
    return json({}, 404)
  })
  render(<MemoryRouter initialEntries={['/review/' + id]}><App runtime={createSessionRuntime()}/></MemoryRouter>)
  await screen.findByText('PO-1')
  if (role !== 'owner') {
    expect(screen.queryByRole('region', { name: 'Rerun reconciliation checks' })).not.toBeInTheDocument()
    expect(wire.mock.calls.map(([path]) => path)).not.toContain(readyPath)
    return
  }
  await userEvent.click(await prepare())
  const acknowledged = await screen.findByRole('heading', { name: 'Rerun queued' })
  expect(acknowledged).toHaveFocus()
  expect(screen.queryByText('PO-1')).not.toBeInTheDocument()
  expect(writes()).toHaveLength(1)
  await userEvent.click(within(screen.getByRole('alert')).getByRole('button', { name: 'Refresh case' }))
  expect(await screen.findByText('Processing: queued')).toBeVisible()
  expect(screen.getByRole('heading', { name: 'Case inspection' })).toHaveFocus()
  expect(screen.getByRole('button', { name: 'Check analysis progress' })).toBeVisible()
  expect(screen.queryByRole('button', { name: 'Rerun checks' })).not.toBeInTheDocument()
})

function reloadableCase(commit: boolean, verified: () => { user: string, role: string }) {
  let queued = false, posts = 0
  wire.mockImplementation(async path => {
    if (path === '/api/v1/auth/me') {
      const { user, role } = verified()
      return json({ user: { id: user, display_name: 'Synthetic Owner', email: 'owner@example.test' }, expires_at: '2099-01-01T00:00:00Z',
        memberships: [{ organization_id: org, organization_name: 'Org', role }] })
    }
    if (path === base) return json({ ...detail, version: queued ? '8' : detail.version, state: { ...detail.state, processing: queued ? 'queued' : detail.state.processing } })
    if (path === readyPath) return json(readiness)
    if (path === csrfPath) return json({ csrf_token: posts ? secondProof : firstProof })
    if (path === writePath) {
      if (++posts === 1) { if (commit) queued = true; throw new TypeError('Response lost') }
      queued = true
      return json(receipt, 202)
    }
    return json({}, 404)
  })
}
const page = () => render(<MemoryRouter initialEntries={['/review/' + id]}><App runtime={createSessionRuntime()}/></MemoryRouter>)
async function loseThenReload() {
  const before = page()
  await screen.findByText('PO-1')
  await userEvent.click(await prepare())
  expect(await screen.findByRole('heading', { name: 'Rerun outcome unconfirmed' })).toBeVisible()
  // A same-tab reload fires pagehide on the old document; the next app starts from a fresh session check.
  act(() => { window.dispatchEvent(new Event('pagehide')) })
  before.unmount()
  expect(restore(key, true)).toBeTruthy()
  page()
  await screen.findByText('PO-1')
}

it.each([['never reached the server', false], ['committed before its response was lost', true]])('after a same-tab reload, a rerun that %s is retried only explicitly with the identical command', async (_name, commit) => {
  reloadableCase(commit, () => ({ user: actorId, role: 'owner' }))
  await loseThenReload()
  if (commit) expect(screen.getByText('Processing: queued')).toBeVisible()
  const retry = await screen.findByRole('button', { name: 'Retry same rerun' })
  expect(writes()).toHaveLength(1)
  await userEvent.click(retry)
  expect(await screen.findByRole('heading', { name: 'Rerun queued' })).toHaveFocus()
  expect(writes()).toHaveLength(2)
  const [first, second] = writes().map(([, init]) => init)
  expect(second?.body).toEqual(first?.body)
  expect(new Headers(second?.headers).get('Idempotency-Key')).toBe(new Headers(first?.headers).get('Idempotency-Key'))
  expect(new Headers(first?.headers).get('X-CSRF-Token')).toBe(firstProof)
  expect(new Headers(second?.headers).get('X-CSRF-Token')).toBe(secondProof)
  expect(restore(key, true)).toBeNull()
})

it.each([['another account', 'dddddddd-dddd-4ddd-8ddd-dddddddddddd', 'owner'], ['a former owner now viewing', actorId, 'viewer']])('never restores a reloaded rerun retry for %s', async (_name, user, role) => {
  let after = false
  reloadableCase(false, () => after ? { user, role } : { user: actorId, role: 'owner' })
  const before = page()
  await screen.findByText('PO-1')
  await userEvent.click(await prepare())
  expect(await screen.findByRole('heading', { name: 'Rerun outcome unconfirmed' })).toBeVisible()
  act(() => { window.dispatchEvent(new Event('pagehide')) })
  before.unmount()
  after = true
  page()
  await screen.findByText('PO-1')
  expect(screen.queryByRole('button', { name: 'Retry same rerun' })).not.toBeInTheDocument()
  expect(Object.keys(sessionStorage).filter(k => k.startsWith('xsyncrai.analysis-command.v1:'))).toEqual([])
  expect(writes()).toHaveLength(1)
})


it('allows a completed current PDF to request an explicit unchanged rerun', async () => {
  open({...detail, extraction_url: base + '/extraction', state: {...detail.state, analysis_freshness: 'current'}})
  await prepare()
  expect(wire.mock.calls.map(([path]) => path)).toEqual([readyPath])
  expect(writes()).toHaveLength(0)
})

it('keeps completed current CSV rerun controls unchanged', () => {
  open({...detail, extraction_url: null, state: {...detail.state, analysis_freshness: 'current'}})
  expect(screen.queryByRole('button', {name: 'Check rerun readiness'})).not.toBeInTheDocument()
  expect(wire).not.toHaveBeenCalled()
})

const csvReview: CaseDetail = {...detail, status: 'awaiting_review', extraction_url: null,
  accepted_analysis: {id: submissionId, current: true, graph_version: 'csv-batch-pipeline-v1'},
  state: {processing: 'completed', analysis_freshness: 'current', current_outcome: 'awaiting_review', last_accepted_outcome: 'awaiting_review', can_close: false}}

it('offers a finished CSV case awaiting review an unchanged rerun, gated by server readiness', async () => {
  open(csvReview)
  expect(wire).not.toHaveBeenCalled()
  await userEvent.click(await prepare())
  await waitFor(() => expect(onQueued).toHaveBeenCalledTimes(1))
  expect(wire.mock.calls.map(([path]) => path)).toEqual([readyPath, csrfPath, writePath])
  expect(JSON.parse(writes()[0][1]?.body as string)).toEqual({ ...configuration, expected_context_generation: '3', expected_case_version: '7' })
})

it('never offers a CSV review rerun write when server readiness refuses it', async () => {
  wire.mockResolvedValueOnce(json({ ...readiness, allowed: false, reason_codes: ['case_not_editable'] }))
  open(csvReview)
  await userEvent.click(screen.getByRole('button', { name: 'Check rerun readiness' }))
  expect(await screen.findByText('This invoice can no longer be rerun.')).toBeVisible()
  expect(screen.queryByRole('button', { name: 'Rerun checks' })).not.toBeInTheDocument()
  expect(wire.mock.calls.map(([path]) => path)).toEqual([readyPath])
})

it.each([
  ['auto-cleared', {state: {...csvReview.state, current_outcome: 'auto_cleared' as const, last_accepted_outcome: 'auto_cleared' as const}}],
  ['still processing', {state: {...csvReview.state, processing: 'running' as const}}],
  ['a business-pipeline result', {accepted_analysis: {id: submissionId, current: true, graph_version: 'business-pipeline-v2'}}],
])('keeps a current CSV case that is %s without rerun controls', (_, change) => {
  open({...csvReview, ...change} as CaseDetail)
  expect(screen.queryByRole('button', {name: 'Check rerun readiness'})).not.toBeInTheDocument()
  expect(wire).not.toHaveBeenCalled()
})
