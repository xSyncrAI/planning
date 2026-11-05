import { useEffect, useRef, useState, useSyncExternalStore, type FormEvent } from 'react'
import { flushSync } from 'react-dom'
import { Alert, Box, Button, CircularProgress, Stack, TextField, Typography } from '@mui/material'
import { Link, useLocation, useNavigate } from 'react-router'
import { SessionError } from '../api/session'
import { safeReturnTarget, useSessionRuntime } from '../session/context'
import { useAppSelector } from '../session/store'
import { SignOutButton } from '../session/SessionBoundary'
import { AccountLayout } from './AccountLayout'
import { PasswordField } from './fields'
import { accountTokens } from './tokens'
const pages = {
  '/login': ['Welcome back.', 'Sign in to connect the evidence and focus on what needs your judgment.', 'Sign in'],
  '/register': ['Create your workspace.', 'One account. Your organization’s evidence, together.', 'Create account'],
  '/verify-email/request': ['Verify your email.', 'If your account is awaiting verification, request a link before signing in.', 'Send verification email'],
  '/verify-email': ['Confirm your email.', 'Confirm below, then sign in to your workspace. Opening this page does not verify your email.', 'Verify email'],
  '/forgot-password': ['Forgot your password?', 'Enter your email and we’ll request instructions to help you get back in.', 'Send reset link'],
  '/reset-password': ['Choose a new password.', 'Use a long phrase that’s unique to this account.', 'Reset password'],
} as const
type Values = { name: string; organization_name: string; email: string; password: string; confirm: string }
const empty: Values = { name: '', organization_name: '', email: '', password: '', confirm: '' }
export function AccountPage() {
  const location = useLocation(), navigate = useNavigate(), runtime = useSessionRuntime()
  const path = location.pathname as keyof typeof pages
  const [title, subtitle, action] = pages[path]
  const state = location.state as { returnTo?: unknown; email?: string; ended?: boolean } | null
  const target = safeReturnTarget(state?.returnTo)
  const session = useAppSelector(s => s.session)
  const tokenVersion = useSyncExternalStore(accountTokens.subscribe, accountTokens.version)
  const ownClear = useRef(-1)
  const tokenPage = path === '/verify-email' || path === '/reset-password'
  const needsPrelogin = path !== '/forgot-password' && path !== '/reset-password'
  const [values, setValues] = useState<Values>({ ...empty, email: state?.email ?? '' })
  const [errors, setErrors] = useState<Partial<Values>>({})
  const [message, setMessage] = useState('')
  const [correlation, setCorrelation] = useState('')
  const [notice, setNotice] = useState('')
  const [completed, setCompleted] = useState(false)
  const [pending, setPending] = useState(false)
  const [until, setUntil] = useState(0)
  const [now, setNow] = useState(Date.now())
  const request = useRef<AbortController | null>(null)
  const generation = useRef(0)
  const form = useRef<HTMLFormElement>(null)
  const feedback = useRef<HTMLDivElement>(null)
  const lock = useRef(false)
  const update = (field: keyof Values, value: string) => setValues(v => ({ ...v, [field]: value }))
  function cancel() { generation.current++; request.current?.abort(); lock.current = false }
  useEffect(() => {
    cancel(); setPending(false); setValues({ ...empty, email: state?.email ?? '' }); setErrors({}); setMessage(''); setCorrelation(''); setNotice(''); setCompleted(false); setUntil(0)
    if (needsPrelogin) void runtime.check('/login')
    return cancel
    // Route identity owns form lifetime. Only safe email/return data is passed in state.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, runtime])
  useEffect(() => {
    if (tokenPage && ownClear.current !== tokenVersion) { cancel(); setPending(false); setValues(v => ({ ...v, password: '', confirm: '' })); setMessage(''); setCompleted(false) }
  }, [tokenVersion, tokenPage])
  useEffect(() => { if (message || completed) feedback.current?.focus() }, [message, completed])
  useEffect(() => {
    if (!until) return
    setNow(Date.now())
    const timer = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [until])
  useEffect(() => {
    const hide = () => { cancel(); flushSync(() => { setValues(empty); setPending(false); setMessage(''); setNotice('') }) }
    const show = (event: PageTransitionEvent) => { if (event.persisted && needsPrelogin) void runtime.check('/login') }
    window.addEventListener('pagehide', hide); window.addEventListener('pageshow', show)
    return () => { window.removeEventListener('pagehide', hide); window.removeEventListener('pageshow', show) }
  }, [needsPrelogin, runtime])
  const seconds = Math.max(0, Math.ceil((until - now) / 1000))
  const hasEmail = ['/login', '/register', '/verify-email/request', '/forgot-password'].includes(path)
  const hasPassword = ['/login', '/register', '/reset-password'].includes(path)
  const submit = async (event: FormEvent) => {
    event.preventDefault()
    if (lock.current || seconds) return
    const invalid: Partial<Values> = {}
    if (hasEmail && (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(values.email.trim()) || Array.from(values.email.trim()).length > 320)) invalid.email = 'Enter a valid email address.'
    if (path === '/register') for (const field of ['name', 'organization_name'] as const) if (!values[field].trim() || Array.from(values[field]).length > 4096 || values[field].includes('\0')) invalid[field] = field === 'name' ? 'Enter your name (up to 4096 characters).' : 'Enter your organization name (up to 4096 characters).'
    if (hasPassword && (Array.from(values.password).length < 15 || Array.from(values.password).length > 128)) invalid.password = 'Use between 15 and 128 characters.'
    if (path === '/reset-password' && values.password !== values.confirm) invalid.confirm = 'The passwords don’t match.'
    setErrors(invalid); setMessage(''); setCorrelation(''); setNotice('')
    if (Object.keys(invalid).length) { queueMicrotask(() => form.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus()); return }
    const token = accountTokens.read(path)
    if (tokenPage && !token) return
    lock.current = true; setPending(true)
    const current = ++generation.current, controller = new AbortController(); request.current = controller
    try {
      const client = runtime.accountClient
      const email = values.email.trim()
      if (path === '/login') {
        await client.login({ email, password: values.password }, controller.signal)
        if (current !== generation.current) return
        setValues(v => ({ ...v, password: '' }))
        await runtime.refreshAfterLogin()
        if (current === generation.current && runtime.store.getState().session.status === 'ready') navigate(target, { replace: true })
      } else if (path === '/register') {
        await client.register({ name: values.name, organization_name: values.organization_name, email, password: values.password }, controller.signal)
        if (current === generation.current) navigate('/verify-email/request', { replace: true, state: { email, returnTo: target } })
      } else if (path === '/verify-email/request' || path === '/forgot-password') {
        if (path === '/forgot-password') await client.requestRecovery(email, controller.signal)
        else await client.requestVerification(email, controller.signal)
        if (current !== generation.current) return
        setNotice(path === '/forgot-password' ? 'If an eligible account matches that email, you’ll receive a password reset link. Check your inbox and spam folder.' : 'If your account is awaiting verification, a link will arrive in your inbox. Delivery may take time; you can request another link after the cooldown.')
        setUntil(Date.now() + 60_000); setNow(Date.now())
      } else {
        if (path === '/verify-email') await client.confirmVerification(token!, controller.signal)
        else await client.confirmRecovery(token!, values.password, controller.signal)
        if (current !== generation.current) return
        if (path === '/reset-password') runtime.invalidateAfterReset()
        ownClear.current = tokenVersion + 1
        accountTokens.clear(tokenVersion)
        setValues(empty); setCompleted(true)
        setNotice(path === '/verify-email' ? 'Email verified. You can now sign in.' : 'Password reset. Sign in with your new password. Previous sessions have ended.')
      }
    } catch (error) {
      if (current !== generation.current || controller.signal.aborted) return
      const e = error instanceof SessionError ? error : new SessionError()
      setCorrelation(e.correlation)
      if (e.status === 401) { setMessage('The email or password is incorrect. Check your details and try again.'); update('password', '') }
      else if (e.code === 'email_verification_required') { setMessage('Verify your email before signing in.'); update('password', '') }
      else if (e.code === 'invalid_verification_token' || e.code === 'invalid_reset_token') { ownClear.current = tokenVersion + 1; accountTokens.clear(tokenVersion); setMessage('This link is invalid or no longer available. Request a new link.'); update('password', '') }
      else if (e.status === 403) { setMessage('This page’s security proof changed or expired. Retry to obtain a fresh proof; your previous action will not be replayed automatically.'); update('password', ''); if (needsPrelogin) void runtime.check('/login') }
      else if (e.status === 429) { setMessage('Too many attempts. Please wait before trying again.'); setUntil(Date.now() + (e.retryAfter ?? 60) * 1000); setNow(Date.now()); update('password', '') }
      else if (e.status === 422) { setMessage(e.field === 'password' ? 'Choose a different password. Use 15–128 characters and avoid common or compromised phrases.' : 'Check your entries and try again.'); if (e.field) setErrors({ [e.field]: 'Check this value.' }) }
      else setMessage('We couldn’t confirm this operation. Check your connection and retry explicitly. An interrupted request may have completed.')
    } finally { if (current === generation.current) { lock.current = false; setPending(false) } }
  }
  const link = (to: string, label: string) => <Button component={Link} to={to} state={{ returnTo: target, email: values.email }} disabled={pending} sx={{ alignSelf: 'flex-start', p: 0 }}>{label}</Button>
  let content
  if (needsPrelogin && ['idle', 'checking'].includes(session.status)) content = <Box role="status"><CircularProgress size={24} aria-label="Checking account session" /><Typography>Checking your account session…</Typography></Box>
  else if (needsPrelogin && ['error', 'logoutError', 'signingOut'].includes(session.status)) content = <><Alert severity="error">{session.error || 'Signing out…'}</Alert>{session.status === 'logoutError' || session.status === 'signingOut' ? <SignOutButton /> : <Button onClick={() => void runtime.check('/login')}>Retry account check</Button>}</>
  else if (needsPrelogin && session.profile && session.status === 'ready') content = <><Alert severity="info">You’re already signed in. {tokenPage ? 'Sign out explicitly before confirming this verification link.' : 'Continue to your workspace or sign out to use another account.'}</Alert>{!tokenPage && <Button component={Link} to={target} variant="contained">Continue to workspace</Button>}<SignOutButton /></>
  else if (completed) content = <><Alert severity="success" role="status" ref={feedback} tabIndex={-1}>{notice}</Alert>{link('/login', 'Back to sign in')}</>
  else if (tokenPage && !accountTokens.read(path)) content = <><Alert severity="warning" ref={feedback} tabIndex={-1}>{message || 'This link is missing or invalid. Reopen the original email or request a new link. Refreshing a scrubbed link cannot restore it.'}</Alert>{link(path === '/verify-email' ? '/verify-email/request' : '/forgot-password', 'Request a new link')}</>
  else content = <>
    {(state?.ended || session.ended) && path === '/login' && <Alert severity="info" role="status">Your session has ended. Sign in again to continue.</Alert>}
    {message && <Alert severity="error" ref={feedback} tabIndex={-1}>{message}{correlation && <Typography variant="caption" component="div">Reference: {correlation}</Typography>}</Alert>}
    {notice && <Alert severity="info" role="status">{notice}</Alert>}
    <Box component="form" ref={form} noValidate onSubmit={submit} aria-busy={pending}>
      <Stack spacing={2.5}>
        {path === '/register' && <><TextField fullWidth id="account-name" label="Full name" name="name" autoComplete="name" value={values.name} disabled={pending} error={!!errors.name} helperText={errors.name} onChange={e => update('name', e.target.value)} /><TextField fullWidth id="account-organization" label="Organization name" name="organization" autoComplete="organization" value={values.organization_name} disabled={pending} error={!!errors.organization_name} helperText={errors.organization_name} onChange={e => update('organization_name', e.target.value)} /></>}
        {hasEmail && <TextField fullWidth id="account-email" name="email" label="Email address" type="email" autoComplete={path === '/login' ? 'username' : 'email'} value={values.email} disabled={pending} error={!!errors.email} helperText={errors.email} onChange={e => update('email', e.target.value)} />}
        {hasPassword && <PasswordField name="account-password" label={path === '/reset-password' ? 'New password' : 'Password'} value={values.password} onChange={v => update('password', v)} error={errors.password} disabled={pending} creation={path !== '/login'} />}
        {path === '/reset-password' && <PasswordField name="account-confirm" label="Confirm password" value={values.confirm} onChange={v => update('confirm', v)} error={errors.confirm} disabled={pending} creation />}
        <Button type="submit" variant="contained" size="large" disabled={pending || seconds > 0}>{pending ? 'Please wait…' : seconds ? `Try again in ${seconds}s` : action}</Button>
      </Stack>
    </Box>
    {path === '/login' && <>{link('/forgot-password', 'Forgot password?')}{link('/register', 'Create an account')}{message.includes('Verify your email') && link('/verify-email/request', 'Send a verification link')}<Typography variant="caption" color="text.secondary">Your session lasts up to eight hours. Sign out when you’re finished on a shared device.</Typography></>}
    {path === '/verify-email/request' && <Typography variant="caption">Verification links expire after 24 hours. A new admitted link replaces the previous one.</Typography>}
    {path === '/forgot-password' && <Typography variant="caption">Reset links expire after 30 minutes and can be used once. Resends may replace earlier links.</Typography>}
    {path !== '/login' && link('/login', 'Back to sign in')}
  </>
  return <AccountLayout title={title} subtitle={subtitle}>{content}<Button component={Link} to="/diagnostics" disabled={pending} size="small" sx={{ alignSelf: 'flex-start' }}>Development diagnostics</Button></AccountLayout>
}
