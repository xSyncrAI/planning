export interface Membership { organization_id: string; organization_name: string; role: 'owner' | 'reviewer' | 'viewer' }
export interface Profile { user: { id: string; display_name: string; email: string }; expires_at: string; memberships: Membership[] }
export class SessionError extends Error {
  code = ''
  field = ''
  retryAfter: number | null = null
  status: number
  correlation: string
  constructor(status = 0, correlation = '') { super('The account service could not confirm this operation. Please retry.'); this.status = status; this.correlation = correlation }
}
const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/
function object(v: unknown): v is Record<string, unknown> { return !!v && typeof v === 'object' && !Array.isArray(v) }
function validExpiry(value: unknown): value is string {
  if (typeof value !== 'string') return false
  const match = /^(\d{4})-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])T(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?:\.\d{1,9})?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)$/.exec(value)
  if (!match || !Number.isFinite(Date.parse(value))) return false
  const year = Number(match[1]), month = Number(match[2]), day = Number(match[3])
  const leap = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0)
  return day <= [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1]
}
export function validateProfile(v: unknown): Profile {
  if (!object(v) || !object(v.user) || typeof v.user.id !== 'string' || !uuid.test(v.user.id)
    || typeof v.user.display_name !== 'string' || !v.user.display_name.trim() || typeof v.user.email !== 'string' || !v.user.email.includes('@')
    || !validExpiry(v.expires_at)
    || !Array.isArray(v.memberships) || !v.memberships.every(m => object(m) && typeof m.organization_id === 'string' && uuid.test(m.organization_id)
      && typeof m.organization_name === 'string' && !!m.organization_name.trim() && typeof m.role === 'string' && ['owner', 'reviewer', 'viewer'].includes(m.role))
    || new Set(v.memberships.map(m => m.organization_id)).size !== v.memberships.length) throw new SessionError()
  // Whitelist fields: never dispatch extra fields from a server response.
  const value = v as unknown as Profile
  return { user: { id: value.user.id, display_name: value.user.display_name, email: value.user.email },
    expires_at: value.expires_at, memberships: value.memberships.map(m => ({ organization_id: m.organization_id, organization_name: m.organization_name, role: m.role })) }
}
export function createSessionClient(fetcher: typeof fetch = (...args) => fetch(...args)) {
  let generation = 0
  async function request(path: string, signal?: AbortSignal, method = 'GET', payload?: Record<string, string>, proof?: string) {
    const controller = new AbortController()
    const abort = () => controller.abort()
    signal?.addEventListener('abort', abort, { once: true })
    if (signal?.aborted) controller.abort()
    const timer = setTimeout(abort, 10_000)
    const correlation = crypto.randomUUID()
    try {
      const response = await fetcher(`/api/v1/auth/${path}`, {
        method, credentials: 'same-origin', cache: 'no-store', signal: controller.signal,
        headers: { 'X-Correlation-ID': correlation, ...(payload ? { 'Content-Type': 'application/json' } : {}), ...(proof ? { 'X-CSRF-Token': proof } : {}) },
        ...(payload ? { body: JSON.stringify(payload) } : {}),
      })
      let body: unknown
      try { body = await response.json() } catch { body = null }
      if (!response.ok) {
        const safe = object(body) && object(body.error) ? body.error : {}
        const error = new SessionError(response.status, correlation)
        if (typeof safe.code === 'string' && ['unauthenticated', 'forbidden', 'email_verification_required', 'validation_error', 'invalid_verification_token', 'invalid_reset_token', 'rate_limited', 'dependency_unavailable'].includes(safe.code)) error.code = safe.code
        if (Array.isArray(safe.details)) {
          const detail = safe.details.find(d => object(d) && typeof d.field === 'string' && ['name', 'organization_name', 'email', 'password'].includes(d.field))
          if (detail) error.field = detail.field
        }
        const retry = response.headers.get('Retry-After') ?? ''
        if (/^[0-9]{1,3}$/.test(retry) && Number(retry) >= 1 && Number(retry) <= 900) error.retryAfter = Number(retry)
        throw error
      }
      if (controller.signal.aborted) throw new SessionError(0, correlation)
      return { response, body }
    } catch (error) {
      if (signal?.aborted) throw new DOMException('Superseded', 'AbortError')
      if (error instanceof SessionError) throw error
      throw new SessionError(0, correlation)
    } finally { clearTimeout(timer); signal?.removeEventListener('abort', abort) }
  }
  async function mutate(path: string, payload: Record<string, string> | undefined, status: string, signal?: AbortSignal) {
    const current = generation
    const { body: value } = await request('csrf', signal, 'POST')
    if (!object(value) || typeof value.csrf_token !== 'string' || !/^[A-Za-z0-9_-]{43}$/.test(value.csrf_token)) throw new SessionError()
    if (current !== generation || signal?.aborted) throw new DOMException('Superseded', 'AbortError')
    // Proof exists only in this operation closure. Nothing secret is returned.
    const { body } = await request(path, signal, 'POST', payload, value.csrf_token)
    if (current !== generation || signal?.aborted) throw new DOMException('Superseded', 'AbortError')
    if (!object(body) || body.status !== status) throw new SessionError()
    if (path === 'login' && (!validExpiry(body.expires_at) || typeof body.csrf_token !== 'string' || !/^[A-Za-z0-9_-]{43}$/.test(body.csrf_token))) throw new SessionError()
  }
  return {
    clear() { generation++ },
    async me(signal?: AbortSignal) {
      const { response, body } = await request('me', signal)
      try {
        const profile = validateProfile(body)
        const date = Date.parse(response.headers.get('Date') ?? '')
        const remaining = Date.parse(profile.expires_at) - (Number.isFinite(date) ? date : Date.now())
        return { profile, deadline: Date.now() + Math.min(Math.max(remaining, 0), 8 * 60 * 60 * 1000) }
      } catch { throw new SessionError(0, response.headers.get('X-Correlation-ID') ?? '') }
    },
    logout: (signal?: AbortSignal) => mutate('logout', undefined, 'logged_out', signal),
    login: (input: { email: string; password: string }, signal?: AbortSignal) => mutate('login', input, 'authenticated', signal),
    register: (input: { name: string; organization_name: string; email: string; password: string }, signal?: AbortSignal) => mutate('register', input, 'registration_received', signal),
    requestVerification: (email: string, signal?: AbortSignal) => mutate('verification/request', { email }, 'verification_requested', signal),
    confirmVerification: (token: string, signal?: AbortSignal) => mutate('verification/confirm', { token }, 'email_verified', signal),
    requestRecovery: (email: string, signal?: AbortSignal) => mutate('recovery/request', { email }, 'recovery_requested', signal),
    confirmRecovery: (token: string, password: string, signal?: AbortSignal) => mutate('recovery/confirm', { token, password }, 'password_reset', signal),
  }
}
