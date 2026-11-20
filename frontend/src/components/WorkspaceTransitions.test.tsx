import { act, fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router'
import { Provider } from 'react-redux'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { App } from '../app/App'
import { createAppStore } from '../session/store'
import { createSessionRuntime } from '../session/runtime'
import { SessionError } from '../api/session'
import { WorkspaceLayout } from './WorkspaceLayout'

const org='20000000-0000-4000-8000-000000000001',batch='30000000-0000-4000-8000-000000000001',doc='40000000-0000-4000-8000-000000000001'
const profile={user:{id:doc,display_name:'Private owner name',email:'private@example.test'},expires_at:'2099-01-01T00:00:00Z',memberships:[{organization_id:org,organization_name:'Private organization',role:'owner' as const}]}
beforeEach(()=>{
  vi.stubGlobal('matchMedia',vi.fn((query:string)=>({matches:query.includes('min-width'),media:query,onchange:null,addListener:vi.fn(),removeListener:vi.fn(),addEventListener:vi.fn(),removeEventListener:vi.fn(),dispatchEvent:vi.fn()})))
  vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify({items:[{id:doc,organization_id:org,batch_id:batch,batch_name:'Private batch',created_at:'2026-11-19T00:00:00Z',filename:'private-evidence.csv',ordinal:0,byte_count:10,state:'validated',failure_code:null,validation:{state:'succeeded',detected_profile:'csv',reason:null},normalization:{state:'succeeded',reason:null},disposition:'unfinalized'}],next_cursor:null}))))
})
afterEach(()=>vi.unstubAllGlobals())
function setup(){
  const me=vi.fn(async()=>({profile,deadline:Date.now()+3600000}))
  const runtime=createSessionRuntime(createAppStore(),{me,logout:vi.fn(),clear:vi.fn()})
  render(<MemoryRouter initialEntries={['/evidence']}><App runtime={runtime}/></MemoryRouter>)
  return {runtime,me}
}
it.each(['navigation','foreground'])('keeps the desktop frame stationary during %s without retaining private content',async trigger=>{
  const {me}=setup();await screen.findByText('private-evidence.csv')
  const frame=screen.getByLabelText('Workspace menu');const header=screen.getByRole('banner')
  const reads=vi.mocked(fetch).mock.calls.length
  let release!:(value:{profile:typeof profile;deadline:number})=>void
  me.mockImplementationOnce(()=>new Promise(resolve=>{release=resolve}))
  if(trigger==='navigation')await userEvent.click(screen.getByRole('link',{name:'Client requests'}))
  else act(()=>fireEvent(window,new Event('focus')))
  try{
    await screen.findByRole('progressbar',{name:'Checking account access'})
    expect(frame).toBeInTheDocument();expect(screen.getByRole('banner')).toBe(header)
    expect(screen.queryByRole('navigation')).not.toBeInTheDocument()
    expect(screen.getByRole('main')).toHaveAttribute('aria-busy','true')
    expect(vi.mocked(fetch).mock.calls).toHaveLength(reads)
    for(const text of ['private-evidence.csv','Private owner name','private@example.test','Private organization'])expect(screen.queryByText(text,{exact:true})).not.toBeInTheDocument()
    expect(screen.queryByRole('heading',{name:trigger==='navigation'?'Client requests':'Evidence library',level:1})).not.toBeInTheDocument()
  } finally { await act(async()=>release({profile,deadline:Date.now()+3600000})) }
  await screen.findByRole('heading',{name:trigger==='navigation'?'Client requests':'Evidence library',level:1})
  expect(screen.getByLabelText('Workspace menu')).toBe(frame)
  expect(screen.getByRole('banner')).toBe(header)
  expect(screen.getByRole('navigation')).toBeVisible()
})
it('fails closed when the layout is mounted without a checked boundary context',async()=>{
  const runtime=createSessionRuntime(createAppStore(),{me:vi.fn(async()=>({profile,deadline:Date.now()+3600000})),logout:vi.fn(),clear:vi.fn()})
  await runtime.check('/overview')
  const privatePage=vi.fn(()=> <p>Protected child must not mount</p>)
  const Probe=privatePage
  render(<Provider store={runtime.store}><MemoryRouter initialEntries={['/overview']}><Routes><Route element={<WorkspaceLayout/>}><Route path="/overview" element={<Probe/>}/></Route></Routes></MemoryRouter></Provider>)
  expect(privatePage).not.toHaveBeenCalled()
  expect(screen.queryByRole('navigation')).not.toBeInTheDocument()
  expect(screen.queryByText('Private owner name')).not.toBeInTheDocument()
  expect(screen.getByRole('progressbar',{name:'Checking account access'})).toBeVisible()
})
it.each([401,503])('removes the retained frame when a warm check fails with %s',async status=>{
  const {me}=setup();await screen.findByText('private-evidence.csv')
  let reject!:(error:SessionError)=>void
  me.mockImplementationOnce(()=>new Promise((_resolve,fail)=>{reject=fail}))
  act(()=>fireEvent(window,new Event('focus')))
  await screen.findByRole('progressbar',{name:'Checking account access'})
  await act(async()=>reject(new SessionError(status)))
  await screen.findByRole('heading',{name:status===401?'Welcome back.':'Account service unavailable'})
  expect(screen.queryByLabelText('Workspace menu')).not.toBeInTheDocument()
  expect(screen.queryByText('private-evidence.csv')).not.toBeInTheDocument()
  expect(screen.queryByRole('navigation')).not.toBeInTheDocument()
})
