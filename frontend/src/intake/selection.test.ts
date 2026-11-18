import { expect, it } from 'vitest'
import { createSessionRuntime } from '../session/runtime'
import { createAppStore, sessionActions as s, workspaceActions as w } from '../session/store'
import { uploadSelection } from './selection'
const org='20000000-0000-4000-8000-000000000001', batch='30000000-0000-4000-8000-000000000001'
const profile={user:{id:'10000000-0000-4000-8000-000000000001',display_name:'Synthetic',email:'owner@example.test'},expires_at:'2099-01-01T00:00:00Z',memberships:[{organization_id:org,organization_name:'Synthetic',role:'owner' as const}]}
function fixture() {
  const runtime=createSessionRuntime(createAppStore())
  runtime.store.dispatch(s.checking(`/batches/${batch}`));runtime.store.dispatch(w.select(org));runtime.store.dispatch(s.accepted({profile,deadline:Date.now()+3600000}))
  const selection=uploadSelection(runtime);const file=new File(['synthetic'],'invoice.csv')
  selection.write(batch,[file]);return {runtime,selection,file}
}
it('keeps a pre-submit selection through only a same-authority session recheck',()=>{
  const {runtime,selection,file}=fixture()
  runtime.store.dispatch(s.checking(`/batches/${batch}`));expect(selection.read(batch)).toEqual([file])
  runtime.store.dispatch(s.accepted({profile,deadline:Date.now()+3600000}));expect(selection.read(batch)).toEqual([file])
  selection.clear();expect(selection.read(batch)).toEqual([])
})
it.each(['logout','error','organization','role','identity','session','route','epoch'])('releases files on %s changes',change=>{
  const {runtime,selection}=fixture()
  switch(change) {
    case 'logout':runtime.store.dispatch(s.signingOut());break
    case 'error':runtime.store.dispatch(s.failed({error:'Unavailable',correlation:'',logout:false}));break
    case 'organization':runtime.store.dispatch(w.revoke());break
    case 'role':runtime.store.dispatch(s.accepted({profile:{...profile,memberships:[{...profile.memberships[0],role:'viewer'}]},deadline:Date.now()+3600000}));break
    case 'identity':runtime.store.dispatch(s.accepted({profile:{...profile,user:{...profile.user,id:org}},deadline:Date.now()+3600000}));break
    case 'session':runtime.store.dispatch(s.accepted({profile:{...profile,expires_at:'2099-02-01T00:00:00Z'},deadline:Date.now()+3600000}));break
    case 'route':runtime.store.dispatch(s.checking('/batches'));break
    case 'epoch':runtime.store.dispatch(w.reset());break
  }
  expect(selection.read(batch)).toEqual([])
  // Returning to the original scope cannot resurrect discarded references.
  runtime.store.dispatch(s.checking(`/batches/${batch}`));runtime.store.dispatch(w.select(org));runtime.store.dispatch(s.accepted({profile,deadline:Date.now()+3600000}))
  expect(selection.read(batch)).toEqual([])
})
