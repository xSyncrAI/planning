import type { SessionRuntime } from '../session/runtime'

// Native picker focus changes revalidate the session and remount the form. Keep
// only an unsubmitted File selection in memory across that same-authority check.
// Never retain transfer IDs, server data or selections across authority changes.
interface Selection {
  read(batchId: string): File[]
  write(batchId: string, files: File[]): void
  clear(): void
  subscribe(listener: () => void): () => void
  capturePicker(batchId: string, input: HTMLInputElement): void
}
const selections = new WeakMap<SessionRuntime, Selection>()
export function uploadSelection(runtime: SessionRuntime): Selection {
  const existing = selections.get(runtime)
  if (existing) return existing
  let draft: { scope: string; files: File[] } | null = null
  let picker: { scope: string; release(): void } | null = null
  const listeners = new Set<() => void>()
  const notify = () => listeners.forEach(listener => listener())
  function closePicker() { const current=picker;picker=null;current?.release() }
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
  runtime.store.subscribe(() => {
    const current=scope()
    if(picker && picker.scope!==current)closePicker()
    if(draft && draft.scope!==current){draft=null;notify()}
  })
  const value: Selection = {
    read(batchId) { return draft && draft.scope === scope(batchId) ? [...draft.files] : [] },
    write(batchId, files) { closePicker();const key = scope(batchId); draft = key && files.length ? { scope: key, files: [...files] } : null;notify() },
    clear() { closePicker();draft = null;notify() },
    subscribe(listener) { listeners.add(listener);return () => { listeners.delete(listener) } },
    capturePicker(batchId,input) {
      closePicker()
      const key=scope(batchId)
      if(!key)return
      // The OS can dispatch change to this input after React has detached it.
      // A native listener survives that same-authority form replacement. Bind
      // the result to the authority/route at opening, never to a later owner.
      const changed=()=>{
        const files=Array.from(input.files??[])
        closePicker()
        if(scope(batchId)===key)value.write(batchId,files)
      }
      const cancelled=()=>closePicker()
      picker={scope:key,release(){input.removeEventListener('change',changed);input.removeEventListener('cancel',cancelled);input.value=''}}
      input.addEventListener('change',changed,{once:true})
      input.addEventListener('cancel',cancelled,{once:true})
    },
  }
  selections.set(runtime, value)
  return value
}
