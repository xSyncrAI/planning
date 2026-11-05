export interface Membership { organization_id: string; organization_name: string; role: 'owner' | 'reviewer' | 'viewer' }
export interface Profile { user: { id: string; display_name: string; email: string }; expires_at: string; memberships: Membership[] }
export class SessionError extends Error {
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
  let proof: string | undefined
  async function request(path: string, signal?: AbortSignal, mutation = false) {
    const controller = new AbortController()
    const abort = () => controller.abort()
    signal?.addEventListener('abort', abort, { once: true })
    if (signal?.aborted) controller.abort()
    const timer = setTimeout(abort, 10_000)
    const correlation = crypto.randomUUID()
    try {
      const response = await fetcher(`/api/v1/auth/${path}`, { method: mutation ? 'POST' : 'GET', credentials: 'same-origin', cache: 'no-store', signal: controller.signal,
        headers: { 'X-Request-ID': correlation, ...(mutation && proof ? { 'X-CSRF-Token': proof } : {}) } })
      if (!response.ok) throw new SessionError(response.status, correlation)
      const body: unknown = await response.json()
      return { response, body }
    } catch (error) {
      if (signal?.aborted) throw new DOMException('Superseded', 'AbortError')
      if (error instanceof SessionError) throw error
      throw new SessionError(0, correlation)
    } finally { clearTimeout(timer); signal?.removeEventListener('abort', abort) }
  }
  return {
    clear() { proof = undefined },
    async me(signal?: AbortSignal) {
      const { response, body } = await request('me', signal)
      try {
        const profile = validateProfile(body)
        const date = Date.parse(response.headers.get('Date') ?? '')
        const remaining = Date.parse(profile.expires_at) - (Number.isFinite(date) ? date : Date.now())
        return { profile, deadline: Date.now() + Math.min(Math.max(remaining, 0), 8 * 60 * 60 * 1000) }
      } catch { throw new SessionError(0, response.headers.get('X-Request-ID') ?? '') }
    },
    async logout(signal?: AbortSignal) {
      try {
        const { body: value } = await request('csrf', signal)
        if (!object(value) || typeof value.csrf_token !== 'string' || !/^[A-Za-z0-9_-]{43}$/.test(value.csrf_token)) throw new SessionError()
        proof = value.csrf_token
        const { body } = await request('logout', signal, true)
        if (!object(body) || body.status !== 'logged_out') throw new SessionError()
      } finally { proof = undefined }
    },
  }
}
