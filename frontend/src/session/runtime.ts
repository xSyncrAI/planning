import { createSessionClient, SessionError } from '../api/session'
import { createAppStore, sessionActions as s, workspaceActions as w } from './store'
import type { AppStore } from './store'
import { clearAnalysisRecovery, pruneAnalysisRecovery } from '../intake/analysisRecovery'
import {captureReviewRecovery,clearReviewRecovery,verifyReviewAuthority} from '../cases/reviewRecovery'
type SessionTransport = Pick<ReturnType<typeof createSessionClient>, 'me' | 'logout' | 'clear'>
export function createSessionRuntime(store: AppStore = createAppStore(), client: SessionTransport = createSessionClient()) {
  let previousOrganization=store.getState().workspace.selectedOrganization
  // A page teardown (reload, bfcache) discards private memory but is not an authority change.
  // Keep scoped retry commands then; the next verified profile prunes them before routes mount.
  let tearingDown=false
  store.subscribe(()=>{const state=store.getState();const current=state.workspace.selectedOrganization;if(!tearingDown&&(previousOrganization&&previousOrganization!==current||state.session.status==='signingOut'||state.session.status==='anonymous')){clearAnalysisRecovery();clearReviewRecovery()}previousOrganization=current})
  let operation: AbortController | undefined
  let timer: ReturnType<typeof setTimeout> | undefined
  let foregroundTimer: ReturnType<typeof setTimeout> | undefined
  let channel: BroadcastChannel | undefined
  let listeners = 0
  let lastPath = '/overview'
  let signingOut = false
  let sequence = 0
  function invalidate() { sequence++; operation?.abort(); client.clear(); clearTimeout(timer) }
  function clear(ended: boolean) { clearReviewRecovery(); invalidate(); store.dispatch(w.reset()); store.dispatch(s.cleared(ended)) }
  function broadcast() {
    if (channel) channel.postMessage('invalidate')
    else if (typeof BroadcastChannel !== 'undefined') { const notifier = new BroadcastChannel('xsyncrai-session'); notifier.postMessage('invalidate'); notifier.close() }
  }
  async function check(path = lastPath) {
    if (signingOut) return
    captureReviewRecovery()
    lastPath = path
    invalidate()
    const serial = sequence
    const controller = new AbortController(); operation = controller
    store.dispatch(s.checking(path))
    try {
      const { profile, deadline } = await client.me(controller.signal)
      if (serial !== sequence) return
      if (deadline <= Date.now()) { clear(true); return }
      const previous = store.getState().session.profile
      const selection = store.getState().workspace
      const replaced = previous && (previous.user.id !== profile.user.id || previous.expires_at !== profile.expires_at)
      if (replaced) { clearReviewRecovery(); clearAnalysisRecovery(); client.clear(); store.dispatch(w.reset()) }
      pruneAnalysisRecovery(profile.user.id, profile.memberships.filter(m => m.role === 'owner').map(m => m.organization_id))
      const selected = replaced ? null : selection.selectedOrganization
      if (selected && !profile.memberships.some(m => m.organization_id === selected)) store.dispatch(w.revoke())
      else if (!selected && !store.getState().workspace.requiresSelection) store.dispatch(w.select([...profile.memberships].sort((a,b) => a.organization_id.localeCompare(b.organization_id))[0]?.organization_id ?? null))
      verifyReviewAuthority(profile,store.getState().workspace.selectedOrganization,path,deadline)
      store.dispatch(s.accepted({ profile, deadline }))
      timer = setTimeout(() => clear(true), Math.max(0, deadline - Date.now()))
    } catch (error) {
      if (serial !== sequence || controller.signal.aborted) return
      if (error instanceof SessionError && error.status === 401) clear(!!store.getState().session.profile)
      else store.dispatch(s.failed({ error: 'The account service is unavailable. Please retry.', correlation: error instanceof SessionError ? error.correlation : '', logout: false }))
    }
  }
  async function logout() {
    if (signingOut) return
    signingOut = true; clearReviewRecovery(); invalidate(); store.dispatch(s.signingOut())
    const serial = sequence; const controller = new AbortController(); operation = controller
    try {
      await client.logout(controller.signal)
      if (serial === sequence) { clear(false); broadcast() }
    } catch (error) {
      if (serial !== sequence) return
      if (error instanceof SessionError && error.status === 401) { clear(false); broadcast() }
      else store.dispatch(s.failed({ logout: true, correlation: error instanceof SessionError ? error.correlation : '', error: error instanceof SessionError && error.status === 403 ? 'Sign out was not confirmed. The security proof changed. Retry sign out to obtain a fresh proof.' : 'Sign out could not be confirmed. Retry sign out.' }))
    } finally { signingOut = false }
  }
  const hide = () => { tearingDown = true; try { clear(!!store.getState().session.profile) } finally { tearingDown = false } }
  const foreground = () => {
    // Chrome restores window focus before dispatching the native file picker's
    // change/cancel event. Let that event capture the File objects before a
    // recheck remounts private routes; still revalidate on the next task.
    clearTimeout(foregroundTimer)
    foregroundTimer = setTimeout(() => { if (document.visibilityState !== 'hidden') void check() }, 0)
  }
  return {
    store, check, logout,
    endSession() { clear(true); broadcast() },
    accountClient: client as ReturnType<typeof createSessionClient>,
    invalidateAfterReset() { clear(false); broadcast() },
    selectOrganization(id: string) { if (store.getState().session.profile?.memberships.some(m => m.organization_id === id)) { store.dispatch(w.select(id)); void check() } },
    async refreshAfterLogin() { invalidate(); store.dispatch(w.reset()); store.dispatch(s.cleared(false)); broadcast(); await check() },
    attach() {
      if (++listeners === 1) {
        window.addEventListener('pagehide', hide); window.addEventListener('pageshow', foreground); window.addEventListener('focus', foreground); document.addEventListener('visibilitychange', foreground)
        if (typeof BroadcastChannel !== 'undefined') { channel = new BroadcastChannel('xsyncrai-session'); channel.onmessage = e => { if (e.data === 'invalidate') void check() } }
      }
      return () => { if (--listeners === 0) { window.removeEventListener('pagehide', hide); window.removeEventListener('pageshow', foreground); window.removeEventListener('focus', foreground); document.removeEventListener('visibilitychange', foreground); channel?.close(); channel = undefined; clearTimeout(foregroundTimer); clearReviewRecovery(); invalidate() } }
    },
  }
}
export type SessionRuntime = ReturnType<typeof createSessionRuntime>
