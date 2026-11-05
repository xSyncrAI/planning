// Only this closure owns link secrets; subscribers see a numeric generation.
export function createTokenCapsule() {
  let token: string | null = null
  let path = ''
  let generation = 0
  const listeners = new Set<() => void>()
  const notify = () => { generation++; listeners.forEach(listener => listener()) }
  return {
    version: () => generation,
    subscribe(listener: () => void) { listeners.add(listener); return () => { listeners.delete(listener) } },
    capture(location: Pick<Location, 'pathname' | 'hash' | 'search'>, replace: (path: string) => void) {
      if (!['/verify-email', '/reset-password'].includes(location.pathname)) return
      const match = /^#token=([A-Za-z0-9_-]{43})$/.exec(location.hash)
      path = location.pathname
      token = !location.search && match ? match[1] : null
      replace(path)
      notify()
    },
    read(route: string) { return path === route ? token : null },
    clear(expected?: number) { if (expected !== undefined && expected !== generation) return; token = null; path = ''; notify() },
  }
}
export const accountTokens = createTokenCapsule()
export function initializeTokenBoundary() {
  const capture = () => accountTokens.capture(window.location, path => history.replaceState(null, '', path))
  capture()
  window.addEventListener('hashchange', capture)
  window.addEventListener('popstate', () => { if (['/verify-email', '/reset-password'].includes(window.location.pathname)) capture(); else accountTokens.clear() })
  window.addEventListener('pagehide', () => accountTokens.clear())
}
