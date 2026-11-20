import { expect, it, vi } from 'vitest'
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

function deliver(input:HTMLInputElement, files:File[]) {
  Object.defineProperty(input,'files',{configurable:true,value:files})
  input.dispatchEvent(new Event('change'))
}
it('captures a detached picker in order and notifies the current form only once',()=>{
  const {selection,file}=fixture();const input=document.createElement('input');input.type='file'
  document.body.append(input);selection.capturePicker(batch,input);input.remove()
  const changed=vi.fn();const stop=selection.subscribe(changed)
  const second=new File(['receipt'],'receipt.csv')
  deliver(input,[file,second])
  expect(selection.read(batch)).toEqual([file,second]);expect(changed).toHaveBeenCalledTimes(1)
  deliver(input,[second]);expect(selection.read(batch)).toEqual([file,second])
  stop();selection.clear();expect(changed).toHaveBeenCalledTimes(1)
})
it('cancels a picker without erasing the previous selection or accepting a later event',()=>{
  const {selection,file}=fixture();const input=document.createElement('input');input.type='file'
  selection.capturePicker(batch,input);input.dispatchEvent(new Event('cancel'))
  deliver(input,[new File(['late'],'late.csv')]);expect(selection.read(batch)).toEqual([file])
})
it.each(['logout','error','organization','role','identity','session','route','epoch','expired','submit','new-picker','drop'])('discards a pending native picker after %s',change=>{
  const {runtime,selection,file}=fixture();const input=document.createElement('input');input.type='file'
  selection.capturePicker(batch,input)
  switch(change){
    case 'logout':runtime.store.dispatch(s.signingOut());break
    case 'error':runtime.store.dispatch(s.failed({error:'Unavailable',correlation:'',logout:false}));break
    case 'organization':runtime.store.dispatch(w.revoke());break
    case 'role':runtime.store.dispatch(s.accepted({profile:{...profile,memberships:[{...profile.memberships[0],role:'viewer'}]},deadline:Date.now()+3600000}));break
    case 'identity':runtime.store.dispatch(s.accepted({profile:{...profile,user:{...profile.user,id:org}},deadline:Date.now()+3600000}));break
    case 'session':runtime.store.dispatch(s.accepted({profile:{...profile,expires_at:'2099-02-01T00:00:00Z'},deadline:Date.now()+3600000}));break
    case 'route':runtime.store.dispatch(s.checking('/batches'));break
    case 'epoch':runtime.store.dispatch(w.reset());break
    case 'expired':runtime.store.dispatch(s.accepted({profile,deadline:Date.now()-1}));break
    case 'submit':selection.clear();break
    case 'new-picker':selection.capturePicker(batch,document.createElement('input'));break
    case 'drop':selection.write(batch,[new File(['drop'],'dropped.csv')]);break
  }
  runtime.store.dispatch(s.checking(`/batches/${batch}`));runtime.store.dispatch(w.select(org));runtime.store.dispatch(s.accepted({profile,deadline:Date.now()+3600000}))
  const prior=selection.read(batch)
  deliver(input,[new File(['secret'],'stale.csv')])
  expect(selection.read(batch)).toEqual(prior)
  expect(selection.read(batch).some(f=>f.name==='stale.csv')).toBe(false)
  if(change==='new-picker')expect(prior).toEqual([file])
  selection.clear()
})
