import { StrictMode } from 'react'
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { App } from '../app/App'
import { createSessionClient, SessionError } from '../api/session'
import { createAppStore } from '../session/store'
import { createSessionRuntime } from '../session/runtime'
import { accountTokens, createTokenCapsule } from './tokens'
const token = 'a'.repeat(43)
const password = '  synthetic glacier moon 81  '
const context = () => ({ user: { id: '10000000-0000-4000-8000-000000000001', display_name: 'Synthetic Owner', email: 'owner@example.test' }, expires_at: new Date(Date.now() + 3600000).toISOString(), memberships: [{ organization_id: '20000000-0000-4000-8000-000000000001', organization_name: 'Synthetic Org', role: 'owner' }] })
function fixture() {
  let signedIn = false
  let failure: { status: number; code: string; retry?: string; field?: string } | null = null
  const fetcher = vi.fn(async (url: RequestInfo | URL, init?: RequestInit) => {
    const path = String(url).split('/auth/')[1]
    if (path === 'csrf') return new Response(JSON.stringify({ csrf_token: token }))
    if (path === 'me') return new Response(JSON.stringify(signedIn ? context() : { error: { code: 'unauthenticated' } }), { status: signedIn ? 200 : 401 })
    if (failure) return new Response(JSON.stringify({ error: { code: failure.code, details: failure.field ? [{ field: failure.field, code: 'invalid' }] : [] } }), { status: failure.status, headers: failure.retry ? { 'Retry-After': failure.retry } : {} })
    if (path === 'login') { signedIn = true; return new Response(JSON.stringify({ status: 'authenticated', csrf_token: token, expires_at: context().expires_at })) }
    if (path === 'logout') signedIn = false
    if (path === 'recovery/confirm') signedIn = false
    const states: Record<string, string> = { register: 'registration_received', logout: 'logged_out', 'verification/request': 'verification_requested', 'verification/confirm': 'email_verified', 'recovery/request': 'recovery_requested', 'recovery/confirm': 'password_reset' }
    expect(init?.method).toBe('POST')
    return new Response(JSON.stringify({ status: states[path] }))
  })
  const client = createSessionClient(fetcher)
  const runtime = createSessionRuntime(createAppStore(), client)
  return { runtime, fetcher, setSignedIn: (value: boolean) => { signedIn = value }, fail: (value: typeof failure) => { failure = value } }
}
function open(f: ReturnType<typeof fixture>, path = '/login', state?: object) {
  return render(<StrictMode><MemoryRouter initialEntries={[{ pathname: path, state }]}><App runtime={f.runtime} /></MemoryRouter></StrictMode>)
}
async function credentials() {
  await userEvent.type(await screen.findByLabelText('Email address'), 'owner@example.test')
  await userEvent.type(screen.getByLabelText('Password', { exact: true }), password)
}
const mutations = (f: ReturnType<typeof fixture>, path: string) => f.fetcher.mock.calls.filter(([url]) => String(url).endsWith('/' + path))
beforeEach(() => { accountTokens.clear(); vi.stubGlobal('matchMedia', vi.fn(query => ({ matches: query.includes('min-width'), addEventListener: vi.fn(), removeEventListener: vi.fn() }))) })
afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers() })
describe('private link capsule', () => {
  it('scrubs canonical fragments, rejects ambiguous/query input and guards late clearing', () => {
    const capsule = createTokenCapsule(), replace = vi.fn()
    capsule.capture({ pathname: '/verify-email', search: '', hash: '#token=' + token }, replace)
    const generation = capsule.version()
    expect(replace).toHaveBeenCalledWith('/verify-email'); expect(capsule.read('/verify-email')).toBe(token)
    expect(capsule.read('/reset-password')).toBeNull()
    capsule.capture({ pathname: '/verify-email', search: '', hash: '#token=' + 'b'.repeat(43) }, replace)
    capsule.clear(generation); expect(capsule.read('/verify-email')).toBe('b'.repeat(43))
    for (const [search, hash] of [['?token=' + token, ''], ['', '#token=' + token + '&token=' + token], ['', '#token=short'], ['', '']]) {
      capsule.capture({ pathname: '/reset-password', search, hash }, replace); expect(capsule.read('/reset-password')).toBeNull()
    }
    expect(JSON.stringify(capsule)).not.toContain(token)
  })
})
describe('account pages', () => {
  it('signs in with exact password then checks real context before private navigation', async () => {
    const f = fixture(); open(f, '/login', { returnTo: '/batches' }); await credentials()
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(await screen.findByRole('heading', { name: 'Batches' })).toBeVisible()
    const call = mutations(f, 'login')[0]
    expect(JSON.parse(call[1]!.body as string).password).toBe(password)
    expect(JSON.stringify(f.runtime.store.getState())).not.toContain(password)
    expect(f.fetcher.mock.calls.filter(([url]) => String(url).endsWith('/me')).length).toBeGreaterThan(1)
  })
  it.each([5, 14, 129])('rejects %s-character passwords and focuses associated error', async length => {
    const f = fixture(); open(f); await userEvent.type(await screen.findByLabelText('Email address'), 'owner@example.test')
    await userEvent.type(screen.getByLabelText('Password', { exact: true }), 'a'.repeat(length)); await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(screen.getByText('Use between 15 and 128 characters.')).toBeVisible(); expect(mutations(f, 'login')).toHaveLength(0)
    await waitFor(() => expect(screen.getByLabelText('Password', { exact: true })).toHaveFocus())
  })
  it('supports astral code points, autofill, paste and visibility state', async () => {
    const f = fixture(); open(f); await userEvent.type(await screen.findByLabelText('Email address'), 'owner@example.test')
    const field = screen.getByLabelText('Password', { exact: true }); expect(field).toHaveAttribute('autocomplete', 'current-password')
    await userEvent.click(field); await userEvent.paste('🌙'.repeat(15))
    await userEvent.click(screen.getByRole('button', { name: 'Show password' }))
    expect(field).toHaveAttribute('type', 'text'); expect(screen.getByRole('button', { name: 'Hide password' })).toHaveAttribute('aria-pressed', 'true')
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' })); await screen.findByRole('heading', { name: 'Overview' })
    expect(JSON.parse(mutations(f, 'login')[0][1]!.body as string).password).toBe('🌙'.repeat(15))
  })
  it.each([[401, 'unauthenticated', 'The email or password is incorrect.'], [403, 'email_verification_required', 'Verify your email before signing in.'], [403, 'forbidden', 'security proof changed'], [503, 'dependency_unavailable', 'couldn’t confirm']])('shows safe login failure %s/%s without authority', async (status, code, text) => {
    const f = fixture(); f.fail({ status: Number(status), code: String(code) }); open(f); await credentials(); await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(await screen.findByText(new RegExp(String(text)))).toBeVisible(); expect(screen.queryByRole('navigation')).not.toBeInTheDocument()
    expect(screen.getByLabelText('Password', { exact: true })).toHaveValue(status === 503 ? password : '')
    expect(mutations(f, 'login')).toHaveLength(1)
  })
  it('shows bounded Retry-After and never auto-replays login', async () => {
    const f = fixture(); f.fail({ status: 429, code: 'rate_limited', retry: '2' }); open(f); await credentials(); await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(await screen.findByRole('button', { name: 'Try again in 2s' })).toBeDisabled(); expect(mutations(f, 'login')).toHaveLength(1)
  })
  it('registers neutrally then sends verification only after explicit action', async () => {
    const f = fixture(); open(f, '/register')
    await userEvent.type(await screen.findByLabelText('Full name'), 'Synthetic Owner'); await userEvent.type(screen.getByLabelText('Organization name'), 'Synthetic Org'); await userEvent.type(screen.getByLabelText('Email address'), 'owner@example.test'); await userEvent.type(screen.getByLabelText('Password', { exact: true }), password)
    await userEvent.click(screen.getByRole('button', { name: 'Create account' })); await screen.findByRole('heading', { name: 'Verify your email.' })
    expect(mutations(f, 'verification/request')).toHaveLength(0)
    await userEvent.click(await screen.findByRole('button', { name: 'Send verification email' }))
    expect(await screen.findByText(/If your account is awaiting verification, a link/)).toBeVisible(); expect(mutations(f, 'verification/request')).toHaveLength(1)
    expect(screen.getByRole('button', { name: /Try again in/ })).toBeDisabled()
  })
  it('retains token through StrictMode and confirms only on user action without logging in', async () => {
    const f = fixture(); accountTokens.capture({ pathname: '/verify-email', search: '', hash: '#token=' + token }, vi.fn()); open(f, '/verify-email')
    const button = await screen.findByRole('button', { name: 'Verify email' }); expect(mutations(f, 'verification/confirm')).toHaveLength(0)
    await userEvent.click(button); expect(await screen.findByText('Email verified. You can now sign in.')).toBeVisible()
    expect(mutations(f, 'login')).toHaveLength(0); expect(accountTokens.read('/verify-email')).toBeNull()
    expect(JSON.stringify(f.runtime.store.getState())).not.toContain(token)
  })
  it('offers explicit signout for verification while already signed in and retains the token', async () => {
    const f = fixture(); f.setSignedIn(true); accountTokens.capture({ pathname: '/verify-email', search: '', hash: '#token=' + token }, vi.fn()); open(f, '/verify-email')
    await screen.findByText(/Sign out explicitly before confirming/); expect(mutations(f, 'verification/confirm')).toHaveLength(0)
    await userEvent.click(screen.getByRole('button', { name: 'Sign out' })); await userEvent.click(await screen.findByRole('button', { name: 'Verify email' }))
    expect(await screen.findByText('Email verified. You can now sign in.')).toBeVisible()
  })
  it('resets with exact confirmed password, clears local authority and requires fresh login', async () => {
    const f = fixture(); f.setSignedIn(true); await f.runtime.check(); accountTokens.capture({ pathname: '/reset-password', search: '', hash: '#token=' + token }, vi.fn()); open(f, '/reset-password')
    await userEvent.type(screen.getByLabelText('New password', { exact: true }), password); await userEvent.type(screen.getByLabelText('Confirm password', { exact: true }), 'mismatch'); await userEvent.click(screen.getByRole('button', { name: 'Reset password' })); expect(screen.getByText('The passwords don’t match.')).toBeVisible()
    await userEvent.clear(screen.getByLabelText('Confirm password', { exact: true })); await userEvent.type(screen.getByLabelText('Confirm password', { exact: true }), password); await userEvent.click(screen.getByRole('button', { name: 'Reset password' }))
    expect(await screen.findByText(/Password reset. Sign in with your new password/)).toBeVisible(); expect(f.runtime.store.getState().session.profile).toBeNull(); expect(mutations(f, 'login')).toHaveLength(0)
    expect(JSON.parse(mutations(f, 'recovery/confirm')[0][1]!.body as string).password).toBe(password)
  })
  it('keeps a reset token after safe password-policy rejection', async () => {
    const f = fixture(); f.fail({ status: 422, code: 'validation_error', field: 'password' }); accountTokens.capture({ pathname: '/reset-password', search: '', hash: '#token=' + token }, vi.fn()); open(f, '/reset-password')
    await userEvent.type(screen.getByLabelText('New password', { exact: true }), password); await userEvent.type(screen.getByLabelText('Confirm password', { exact: true }), password); await userEvent.click(screen.getByRole('button', { name: 'Reset password' }))
    expect(await screen.findByText(/Choose a different password/)).toBeVisible(); expect(accountTokens.read('/reset-password')).toBe(token)
  })
  it('rejects a replaced token result and renders missing links safely', async () => {
    const f = fixture(); open(f, '/verify-email'); expect(await screen.findByText(/This link is missing or invalid/)).toBeVisible()
    act(() => accountTokens.capture({ pathname: '/verify-email', search: '', hash: '#token=' + token }, vi.fn()))
    await screen.findByRole('button', { name: 'Verify email' })
    f.fail({ status: 400, code: 'invalid_verification_token' }); await userEvent.click(screen.getByRole('button', { name: 'Verify email' }))
    expect(await screen.findByText(/This link is invalid or no longer available/)).toBeVisible(); expect(accountTokens.read('/verify-email')).toBeNull()
  })
  it('keeps recovery neutral and clears inputs on pagehide', async () => {
    const f = fixture(); open(f, '/forgot-password'); await userEvent.type(screen.getByLabelText('Email address'), 'unknown@example.test'); await userEvent.click(screen.getByRole('button', { name: 'Send reset link' }))
    expect(await screen.findByText(/If an eligible account matches/)).toBeVisible()
    act(() => window.dispatchEvent(new Event('pagehide'))); expect(screen.getByLabelText('Email address')).toHaveValue('')
  })
})
describe('account transport', () => {
  it('redacts untrusted error metadata and bounds Retry-After', async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(new Response(JSON.stringify({ csrf_token: token }))).mockResolvedValueOnce(new Response(JSON.stringify({ error: { code: 'secret raw input', details: [{ field: 'secret', code: 'private' }] } }), { status: 429, headers: { 'Retry-After': '9999' } }))
    const client = createSessionClient(fetcher)
    await expect(client.login({ email: 'owner@example.test', password })).rejects.toMatchObject({ status: 429, code: '', field: '', retryAfter: null })
    expect(fetcher.mock.calls[0][1]).toMatchObject({ method: 'POST', credentials: 'same-origin', cache: 'no-store' }); expect(fetcher.mock.calls[0][1]).not.toHaveProperty('body')
    expect(fetcher.mock.calls[0][1].headers).not.toHaveProperty('Origin')
  })
  it('does not dispatch a mutation when proof acquisition is superseded', async () => {
    let resolve!: (response: Response) => void
    const fetcher = vi.fn(() => new Promise<Response>(r => { resolve = r })); const client = createSessionClient(fetcher)
    const operation = client.login({ email: 'owner@example.test', password }).catch(e => e); client.clear(); resolve(new Response(JSON.stringify({ csrf_token: token })))
    expect((await operation).name).toBe('AbortError'); expect(fetcher).toHaveBeenCalledTimes(1)
  })
  it('rejects malformed successful login payloads', async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(new Response(JSON.stringify({ csrf_token: token }))).mockResolvedValueOnce(new Response(JSON.stringify({ status: 'authenticated' })))
    await expect(createSessionClient(fetcher).login({ email: 'owner@example.test', password })).rejects.toBeInstanceOf(SessionError)
  })
})

it('scrubs startup/history/hash tokens and clears on pagehide without sending any request', async () => {
  const { initializeTokenBoundary } = await import('./tokens')
  history.replaceState(null, '', '/verify-email#token=' + token)
  initializeTokenBoundary()
  expect(window.location.hash).toBe(''); expect(accountTokens.read('/verify-email')).toBe(token)
  history.replaceState(null, '', '/verify-email#token=' + 'b'.repeat(43)); window.dispatchEvent(new Event('hashchange'))
  expect(accountTokens.read('/verify-email')).toBe('b'.repeat(43)); expect(window.location.hash).toBe('')
  window.dispatchEvent(new Event('popstate')); expect(accountTokens.read('/verify-email')).toBeNull()
  history.replaceState(null, '', '/reset-password#token=' + token); window.dispatchEvent(new Event('hashchange')); window.dispatchEvent(new Event('pagehide')); expect(accountTokens.read('/reset-password')).toBeNull()
  history.replaceState(null, '', '/')
})

it('prevents duplicate form operations and ignores an obsolete confirmation', async () => {
  const f = fixture(); let resolve!: (response: Response) => void
  const original = f.fetcher.getMockImplementation()!
  f.fetcher.mockImplementation(async (url, init) => {
    if (String(url).endsWith('/verification/confirm')) return new Promise<Response>(r => { resolve = r })
    return original(url, init)
  })
  accountTokens.capture({ pathname: '/verify-email', search: '', hash: '#token=' + token }, vi.fn()); open(f, '/verify-email')
  const button = await screen.findByRole('button', { name: 'Verify email' }); await userEvent.dblClick(button)
  expect(mutations(f, 'verification/confirm')).toHaveLength(1); expect(screen.getByRole('button', { name: 'Please wait…' })).toBeDisabled()
  act(() => accountTokens.capture({ pathname: '/verify-email', search: '', hash: '#token=' + 'c'.repeat(43) }, vi.fn()))
  await act(async () => resolve(new Response(JSON.stringify({ status: 'email_verified' }))))
  expect(screen.queryByText('Email verified. You can now sign in.')).not.toBeInTheDocument(); expect(accountTokens.read('/verify-email')).toBe('c'.repeat(43))
})


it('validates registration names and email with first-invalid focus before network mutation', async () => {
  const f = fixture(); open(f, '/register'); const name = await screen.findByLabelText('Full name')
  await userEvent.click(screen.getByRole('button', { name: 'Create account' }))
  expect(screen.getByText('Enter your name (up to 4096 characters).')).toBeVisible()
  await waitFor(() => expect(name).toHaveFocus())
  fireEvent.change(name, { target: { value: 'x'.repeat(4097) } })
  fireEvent.change(screen.getByLabelText('Email address'), { target: { value: 'invalid' } })
  await userEvent.click(screen.getByRole('button', { name: 'Create account' }))
  expect(screen.getByText('Enter a valid email address.')).toBeVisible(); expect(mutations(f, 'register')).toHaveLength(0)
})
