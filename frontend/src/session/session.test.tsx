import { StrictMode } from 'react'
import { act, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { createSessionClient, SessionError, validateProfile, type Profile } from '../api/session'
import { createAppStore, workspaceActions } from './store'
import { createSessionRuntime } from './runtime'
import { App } from '../app/App'
import { safeReturnTarget } from './context'
import { clearAnalysisRecovery, recoveryKey } from '../intake/analysisRecovery'
const id = '10000000-0000-4000-8000-000000000001'
const org = '20000000-0000-4000-8000-000000000001'
const second = '30000000-0000-4000-8000-000000000001'
const profile = (): Profile => ({ user: { id, display_name: 'Synthetic Owner', email: 'owner@example.test' }, expires_at: new Date(Date.now() + 3600000).toISOString(), memberships: [{ organization_id: org, organization_name: 'Synthetic Organization', role: 'owner' }] })
function fixture() {
  const me = vi.fn().mockImplementation(async () => ({ profile: profile(), deadline: Date.now() + 3600000 }))
  const logout = vi.fn().mockResolvedValue(undefined)
  const clear = vi.fn()
  const runtime = createSessionRuntime(createAppStore(), { me, logout, clear })
  return { runtime, me, logout, clear }
}
const renderApp = (runtime: ReturnType<typeof fixture>['runtime'], path = '/overview') => render(<StrictMode><MemoryRouter initialEntries={[path]}><App runtime={runtime} /></MemoryRouter></StrictMode>)
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals() })
describe('session state and runtime', () => {
  it('isolates fresh serializable stores', () => {
    const a = createAppStore(), b = createAppStore()
    a.dispatch(workspaceActions.select(org))
    expect(b.getState().workspace.selectedOrganization).toBeNull()
    expect(JSON.parse(JSON.stringify(a.getState()))).toEqual(a.getState())
    a.dispatch(workspaceActions.reset()); expect(a.getState().workspace.selectedOrganization).toBeNull()
  })
  it('strips unexpected secret-bearing response fields before state dispatch', () => {
    const p = validateProfile({ ...profile(), csrf_token: 'secret', user: { ...profile().user, password: 'secret' } })
    expect(JSON.stringify(p)).not.toContain('secret')
  })
  it('rejects malformed identity, roles, duplicate memberships and expiry', () => {
    for (const value of [{}, { ...profile(), user: { ...profile().user, id: 'bad' } }, { ...profile(), expires_at: 'tomorrow' }, { ...profile(), expires_at: '2026-02-31T00:00:00Z' }, { ...profile(), memberships: [{ ...profile().memberships[0], role: ['owner'] }] }, { ...profile(), memberships: [{ ...profile().memberships[0], role: 'admin' }] }, { ...profile(), memberships: [...profile().memberships, ...profile().memberships] }]) expect(() => validateProfile(value)).toThrow(SessionError)
  })
  it('preserves selection, requires selection after revocation, resets replacement identity', async () => {
    const f = fixture(); let p = profile(); p.memberships.push({ organization_id: second, organization_name: 'Second', role: 'viewer' })
    f.me.mockImplementation(async () => ({ profile: p, deadline: Date.now() + 3600000 }))
    await f.runtime.check(); expect(f.runtime.store.getState().workspace.selectedOrganization).toBe(org)
    p = { ...p, memberships: p.memberships.slice(1) }; await f.runtime.check()
    expect(f.runtime.store.getState().workspace).toMatchObject({ selectedOrganization: null, requiresSelection: true })
    f.runtime.selectOrganization(second); await waitFor(() => expect(f.runtime.store.getState().session.status).toBe('ready'))
    expect(f.runtime.store.getState().workspace.selectedOrganization).toBe(second)
    p = { ...profile(), user: { ...profile().user, id: second } }; await f.runtime.check()
    expect(f.runtime.store.getState().workspace.selectedOrganization).toBe(org)
    await f.runtime.logout()
  })
  it('rejects late me after logout and disables duplicate signout', async () => {
    const f = fixture(); let resolve!: (v: unknown) => void
    f.me.mockImplementation(() => new Promise(r => { resolve = r }))
    const checking = f.runtime.check(); const out = f.runtime.logout(); const duplicate = f.runtime.logout()
    await Promise.all([out, duplicate]); resolve({ profile: profile(), deadline: Date.now() + 3600000 }); await checking
    expect(f.logout).toHaveBeenCalledTimes(1)
    expect(f.runtime.store.getState().session.status).toBe('anonymous')
    expect(f.runtime.store.getState().workspace.selectedOrganization).toBeNull()
  })
  it.each([403, 503])('keeps failed signout %s guarded and requires explicit retry', async status => {
    const f = fixture(); await f.runtime.check(); f.logout.mockRejectedValueOnce(new SessionError(status))
    await f.runtime.logout(); expect(f.runtime.store.getState().session.status).toBe('logoutError')
    expect(f.logout).toHaveBeenCalledTimes(1); await f.runtime.logout(); expect(f.runtime.store.getState().session.status).toBe('anonymous')
  })
  it('treats logout 401 as confirmed local cleanup', async () => {
    const f = fixture(); await f.runtime.check(); f.logout.mockRejectedValueOnce(new SessionError(401)); await f.runtime.logout()
    expect(f.runtime.store.getState().session.status).toBe('anonymous'); expect(f.runtime.store.getState().session.profile).toBeNull()
  })
  it('distinguishes initial and later 401, guards service errors', async () => {
    const f = fixture(); f.me.mockRejectedValueOnce(new SessionError(401)); await f.runtime.check()
    expect(f.runtime.store.getState().session.ended).toBe(false)
    await f.runtime.check(); f.me.mockRejectedValueOnce(new SessionError(503)); await f.runtime.check()
    expect(f.runtime.store.getState().session.status).toBe('error')
    f.me.mockRejectedValueOnce(new SessionError(401)); await f.runtime.check()
    expect(f.runtime.store.getState().session.ended).toBe(true)
  })
  it('expires at a fixed boundary and post-login refresh discards context', async () => {
    vi.useFakeTimers(); const f = fixture(); f.me.mockResolvedValue({ profile: profile(), deadline: Date.now() + 1000 })
    await f.runtime.check(); await vi.advanceTimersByTimeAsync(1000)
    expect(f.runtime.store.getState().session.status).toBe('anonymous')
    expect(f.runtime.store.getState().session.ended).toBe(true)
    f.me.mockResolvedValue({ profile: profile(), deadline: Date.now() + 1000 }); await f.runtime.refreshAfterLogin()
    expect(f.runtime.store.getState().session.status).toBe('ready'); await f.runtime.logout()
  })
  it('foreground and cross-tab signals revalidate without conferring authority', async () => {
    const f = fixture(); let channel!: { onmessage: (e: { data: string }) => void }
    // Test captures the channel callback to deliver an external invalidation.
    // oxlint-disable-next-line typescript/no-this-alias
    vi.stubGlobal('BroadcastChannel', class { onmessage = () => {}; close() {}; postMessage() {}; constructor() { channel = this } })
    const detach = f.runtime.attach(); await f.runtime.check()
    window.dispatchEvent(new Event('focus')); await waitFor(() => expect(f.me).toHaveBeenCalledTimes(2))
    f.me.mockRejectedValueOnce(new SessionError(401)); channel.onmessage({ data: 'invalidate' })
    await waitFor(() => expect(f.runtime.store.getState().session.status).toBe('anonymous')); detach()
  })
  const third = '50000000-0000-4000-8000-000000000001'
  const retained = () => Object.keys(sessionStorage).filter(k => k.startsWith('xsyncrai.analysis-command.v1:')).sort()
  const seed = (...keys: string[]) => { for (const k of keys) sessionStorage.setItem(k, JSON.stringify({ key: crypto.randomUUID(), command: {} })) }
  it('keeps scoped analysis retries through a page teardown and prunes them to the next verified owner', async () => {
    clearAnalysisRecovery()
    const f = fixture(); const owned = { ...profile(), memberships: [...profile().memberships, { organization_id: second, organization_name: 'Viewer org', role: 'viewer' as const }] }
    f.me.mockImplementation(async () => ({ profile: owned, deadline: Date.now() + 3600000 }))
    const detach = f.runtime.attach(); await f.runtime.check()
    const batchRetry = recoveryKey(id, org, third), caseRetry = recoveryKey(id, org, third, second)
    const foreign = [recoveryKey(second, org, third), recoveryKey(id, second, third), recoveryKey(id, third, third, second)]
    seed(batchRetry, caseRetry, ...foreign)
    window.dispatchEvent(new Event('pagehide'))
    // The page still discards private session memory, but a reload is not an authority change.
    expect(f.runtime.store.getState()).toMatchObject({ session: { status: 'anonymous', profile: null }, workspace: { selectedOrganization: null } })
    expect(retained()).toEqual([batchRetry, caseRetry, ...foreign].sort())
    detach()
    const reloaded = createSessionRuntime(createAppStore(), { me: f.me, logout: vi.fn(), clear: vi.fn() })
    await reloaded.check()
    expect(retained()).toEqual([batchRetry, caseRetry].sort())
    clearAnalysisRecovery()
  })
  it.each([
    ['sign-out', async (f: ReturnType<typeof fixture>) => { await f.runtime.logout() }],
    ['a rejected session', async (f: ReturnType<typeof fixture>) => { f.me.mockRejectedValueOnce(new SessionError(401)); await f.runtime.check() }],
    ['an expired session', async (f: ReturnType<typeof fixture>) => { f.me.mockResolvedValueOnce({ profile: profile(), deadline: Date.now() - 1 }); await f.runtime.check() }],
    ['an account replacement', async (f: ReturnType<typeof fixture>) => { f.me.mockResolvedValueOnce({ profile: { ...profile(), user: { ...profile().user, id: second } }, deadline: Date.now() + 3600000 }); await f.runtime.check() }],
    ['an organization switch', async (f: ReturnType<typeof fixture>) => { f.runtime.selectOrganization(second); await waitFor(() => expect(f.runtime.store.getState().session.status).toBe('ready')) }],
  ])('clears analysis retries after %s', async (_name, change) => {
    clearAnalysisRecovery()
    const f = fixture(); const both = { ...profile(), memberships: [...profile().memberships, { organization_id: second, organization_name: 'Second', role: 'owner' as const }] }
    f.me.mockImplementation(async () => ({ profile: both, deadline: Date.now() + 3600000 }))
    await f.runtime.check()
    seed(recoveryKey(id, org, third), recoveryKey(id, org, third, second), recoveryKey(id, second, third))
    await change(f)
    expect(retained()).toEqual([])
  })
})
describe('session UI boundary', () => {
  it('survives StrictMode and never flashes private chrome while pending', async () => {
    const f = fixture(); renderApp(f.runtime)
    expect(screen.queryByRole('navigation')).not.toBeInTheDocument()
    expect(await screen.findByRole('heading', { name: 'Overview' })).toBeVisible()
    await userEvent.click(screen.getByRole('button', { name: 'Open navigation menu' })); expect(screen.getByText('Synthetic Owner')).toBeVisible()
  })
  it('keeps public diagnostics free of auth requests and login free of credentials until checked', async () => {
    const f = fixture(); const view = renderApp(f.runtime, '/diagnostics')
    expect(screen.getByRole('heading', { name: 'Development diagnostics' })).toBeVisible(); expect(f.me).not.toHaveBeenCalled()
    view.unmount(); renderApp(f.runtime, '/login'); await screen.findByRole('heading', { name: 'Welcome back.' }); expect(f.me).toHaveBeenCalled(); expect(screen.queryByLabelText('Password', { exact: true })).not.toBeInTheDocument()
  })
  it('shows no-access with signout, no navigation, and no fabricated identity', async () => {
    const f = fixture(); f.me.mockResolvedValue({ profile: { ...profile(), memberships: [] }, deadline: Date.now() + 3600000 })
    renderApp(f.runtime); expect(await screen.findByRole('heading', { name: 'No workspace access' })).toBeVisible()
    expect(screen.queryByRole('navigation')).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Sign out' }))
    expect(await screen.findByRole('heading', { name: 'Welcome back.' })).toBeVisible()
  })
  it('clears visible chrome on foreground failure and recovers through retry', async () => {
    const f = fixture(); renderApp(f.runtime); await screen.findByRole('heading', { name: 'Overview' })
    f.me.mockRejectedValueOnce(new SessionError(503)); act(() => window.dispatchEvent(new Event('focus')))
    expect(await screen.findByRole('heading', { name: 'Account service unavailable' })).toBeVisible()
    expect(screen.queryByRole('navigation')).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Retry' })); await screen.findByRole('heading', { name: 'Overview' })
  })
  it.each(['https://evil.test', '//evil.test', '/review?x=1', '/review#x', '/unknown', null])('rejects unsafe return %s', value => expect(safeReturnTarget(value)).toBe('/overview'))
  it('accepts exact private paths', () => expect(safeReturnTarget('/review')).toBe('/review'))
})
describe('same-origin session client', () => {
  it('uses safe transport, correlation and server clock, keeping proof outside state', async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(new Response(JSON.stringify(profile()), { headers: { Date: new Date().toUTCString() } }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ csrf_token: 'a'.repeat(43) })))
      .mockResolvedValueOnce(new Response(JSON.stringify({ status: 'logged_out' })))
    const client = createSessionClient(fetcher); await client.me(); await client.logout()
    expect(fetcher.mock.calls.map(c => c[0])).toEqual(['/api/v1/auth/me', '/api/v1/auth/csrf', '/api/v1/auth/logout'])
    expect(fetcher.mock.calls[0][1]).toMatchObject({ credentials: 'same-origin', cache: 'no-store', headers: { 'X-Correlation-ID': expect.any(String) } })
    expect(fetcher.mock.calls[2][1].headers).toMatchObject({ 'X-CSRF-Token': 'a'.repeat(43) })
    expect(fetcher.mock.calls[2][1].headers).not.toHaveProperty('Origin')
    expect(JSON.stringify(createAppStore().getState())).not.toContain('csrf')
  })
  it('bounds slow requests and preserves cancellation semantics', async () => {
    vi.useFakeTimers()
    const fetcher = vi.fn((_url, init) => new Promise<Response>((_resolve, reject) => init?.signal?.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')))))
    const client = createSessionClient(fetcher as typeof fetch)
    const result = client.me().catch(e => e); await vi.advanceTimersByTimeAsync(10000); expect(await result).toBeInstanceOf(SessionError)
    const controller = new AbortController(); const cancelled = client.me(controller.signal).catch(e => e); controller.abort(); expect((await cancelled).name).toBe('AbortError')
  })
  it('handles server rejection, malformed proofs and an aborted caller without leaking proof', async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(new Response(JSON.stringify({ csrf_token: 'short' })))
      .mockResolvedValueOnce(new Response(JSON.stringify({ csrf_token: 'a'.repeat(43) })))
      .mockResolvedValueOnce(new Response('{}', { status: 403 }))
    const client = createSessionClient(fetcher)
    await expect(client.logout()).rejects.toBeInstanceOf(SessionError)
    expect(fetcher).toHaveBeenCalledTimes(1)
    await expect(client.logout()).rejects.toMatchObject({ status: 403 })
    expect(fetcher).toHaveBeenCalledTimes(3)
  })
  it('redacts backend errors and validates successful responses', async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(new Response('secret internal detail', { status: 503 })).mockResolvedValueOnce(new Response('{}'))
    const client = createSessionClient(fetcher)
    await expect(client.me()).rejects.toMatchObject({ status: 503, message: expect.not.stringContaining('secret') })
    await expect(client.me()).rejects.toBeInstanceOf(SessionError)
  })
})
