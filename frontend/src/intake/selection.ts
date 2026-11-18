import type { SessionRuntime } from '../session/runtime'

// Native picker focus changes revalidate the session and remount the form. Keep
// only an unsubmitted File selection in memory across that same-authority check.
// Never retain transfer IDs, server data or selections across authority changes.
interface Selection { read(batchId: string): File[]; write(batchId: string, files: File[]): void; clear(): void }
const selections = new WeakMap<SessionRuntime, Selection>()
export function uploadSelection(runtime: SessionRuntime): Selection {
  const existing = selections.get(runtime)
  if (existing) return existing
  let draft: { scope: string; files: File[] } | null = null
  function scope(batchId?: string) {
    const { session, workspace } = runtime.store.getState()
    const profile = session.profile
    const membership = profile?.memberships.find(m => m.organization_id === workspace.selectedOrganization)
    if (!profile || !membership || membership.role === 'viewer' || !['ready', 'checking'].includes(session.status) || session.deadline <= Date.now()) return null
    if (batchId && session.path !== `/batches/${batchId}`) return null
    return JSON.stringify([profile.user.id, profile.expires_at, workspace.selectedOrganization, membership.role, workspace.privateEpoch, session.path])
  }
  // Logout, replacement sessions, revocation, route/organization changes and
  // failed revalidation immediately release the private File references.
  runtime.store.subscribe(() => { if (draft && scope() !== draft.scope) draft = null })
  const value: Selection = {
    read(batchId) { return draft && draft.scope === scope(batchId) ? [...draft.files] : [] },
    write(batchId, files) { const key = scope(batchId); draft = key && files.length ? { scope: key, files: [...files] } : null },
    clear() { draft = null },
  }
  selections.set(runtime, value)
  return value
}
