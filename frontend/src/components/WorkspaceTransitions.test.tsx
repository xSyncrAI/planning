import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useEffect } from 'react'
import { MemoryRouter, Route, Routes, useLocation, useNavigate, type NavigateFunction } from 'react-router'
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
const history:{go?:NavigateFunction;path?:string}={}
function History(){const navigate=useNavigate(),{pathname}=useLocation();useEffect(()=>{history.go=navigate;history.path=pathname},[navigate,pathname]);return null}
function setup(entries=['/evidence']){
  const me=vi.fn(async()=>({profile,deadline:Date.now()+3600000}))
  const runtime=createSessionRuntime(createAppStore(),{me,logout:vi.fn(),clear:vi.fn()})
  render(<MemoryRouter initialEntries={entries} initialIndex={entries.length-1}><History/><App runtime={runtime}/></MemoryRouter>)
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
  // The status is announced at once; its spinner only fades in for a slow check.
  expect(screen.getByRole('progressbar',{name:'Checking account access'}).closest('[role="status"]')).not.toBeNull()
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

const held=()=>{
  let release!:(value:{profile:typeof profile;deadline:number})=>void,reject!:(error:SessionError)=>void
  const pending=new Promise<{profile:typeof profile;deadline:number}>((resolve,fail)=>{release=resolve;reject=fail})
  return {pending,release:(as:typeof profile=profile)=>release({profile:as,deadline:Date.now()+3600000}),reject:(status:number)=>reject(new SessionError(status))}
}
const heldRow=(label:string)=>within(screen.getByLabelText('Workspace menu')).getByText(label)
it('keeps public sidebar labels and the page heading in place while held, without navigation or private content',async()=>{
  const {me}=setup();await screen.findByText('private-evidence.csv')
  const check=held();me.mockImplementationOnce(()=>check.pending)
  act(()=>fireEvent(window,new Event('focus')))
  await screen.findByRole('progressbar',{name:'Checking account access'})
  for(const route of ['Overview','Review queue','Batches','Client requests','Evidence library','Evaluation'])expect(heldRow(route)).toBeInTheDocument()
  expect(screen.queryByRole('navigation')).not.toBeInTheDocument()
  expect(screen.queryByRole('link',{name:'Batches'})).not.toBeInTheDocument()
  // Public heading copy keeps its place but is not announced as the destination.
  expect(within(screen.getByRole('main')).getByText('The original evidence behind your intake.')).toBeInTheDocument()
  expect(screen.queryByRole('heading',{level:1})).not.toBeInTheDocument()
  for(const text of ['private-evidence.csv','Private owner name','private@example.test','Private organization'])expect(screen.queryByText(text,{exact:true})).not.toBeInTheDocument()
  await act(async()=>check.release())
  await screen.findByText('private-evidence.csv')
})
it('keeps the click that refocused the window and navigates only after the check succeeds',async()=>{
  const {me}=setup();await screen.findByText('private-evidence.csv')
  const check=held();me.mockImplementationOnce(()=>check.pending)
  const reads=vi.mocked(fetch).mock.calls.length
  // Window focus starts the check before the press is delivered (as in Chrome).
  act(()=>fireEvent(window,new Event('focus')))
  await screen.findByRole('progressbar',{name:'Checking account access'})
  fireEvent.pointerDown(heldRow('Client requests'),{button:0});fireEvent.click(heldRow('Client requests'))
  expect(screen.queryByRole('heading',{name:'Client requests',level:1})).not.toBeInTheDocument()
  expect(vi.mocked(fetch).mock.calls).toHaveLength(reads)
  await act(async()=>check.release())
  await screen.findByRole('heading',{name:'Client requests',level:1})
  expect(screen.getByRole('link',{name:'Client requests'})).toHaveAttribute('aria-current','page')
})
it('never queues or replays a press on held page content',async()=>{
  const {me}=setup();await screen.findByText('private-evidence.csv')
  const check=held();me.mockImplementationOnce(()=>check.pending)
  act(()=>fireEvent(window,new Event('focus')))
  await screen.findByRole('progressbar',{name:'Checking account access'})
  const main=screen.getByRole('main')
  for(const target of [main,...main.querySelectorAll<HTMLElement>('*')]){fireEvent.pointerDown(target,{button:0});fireEvent.pointerUp(target,{button:0});fireEvent.click(target)}
  // A press that starts on page content and ends on a sidebar row is not navigation either;
  // the browser sends its click to the common ancestor, not to the row.
  fireEvent.pointerDown(main,{button:0});fireEvent.pointerUp(heldRow('Client requests'),{button:0});fireEvent.click(document.body)
  await act(async()=>check.release())
  await screen.findByRole('heading',{name:'Evidence library',level:1})
  expect(screen.getByRole('link',{name:'Evidence library'})).toHaveAttribute('aria-current','page')
  expect(vi.mocked(fetch).mock.calls.filter(([,init])=>(init?.method??'GET')!=='GET')).toHaveLength(0)
})
it('discards a held press that began before Back and is released after it while the new check is pending',async()=>{
  const {me}=setup(['/batches','/evidence']);await screen.findByText('private-evidence.csv')
  const first=held(),second=held()
  me.mockImplementationOnce(()=>first.pending).mockImplementationOnce(()=>second.pending)
  act(()=>fireEvent(window,new Event('focus')))
  await screen.findByRole('progressbar',{name:'Checking account access'})
  fireEvent.pointerDown(heldRow('Client requests'),{button:0})
  await act(async()=>{history.go!(-1)})
  await waitFor(()=>expect(history.path).toBe('/batches'))
  await waitFor(()=>expect(me).toHaveBeenCalledTimes(3))
  expect(screen.getByRole('main')).toHaveAttribute('aria-busy','true')
  // Released on the same sidebar row while the check for /batches is still pending.
  fireEvent.pointerUp(heldRow('Client requests'),{button:0});fireEvent.click(heldRow('Client requests'))
  await act(async()=>{first.release();second.release()})
  await screen.findByRole('heading',{name:'Batches',level:1})
  await act(async()=>{await new Promise(resolve=>setTimeout(resolve,50))})
  expect(screen.getByRole('heading',{name:'Batches',level:1})).toBeInTheDocument()
  expect(screen.queryByRole('heading',{name:'Client requests',level:1})).not.toBeInTheDocument()
  expect(screen.getByRole('link',{name:'Batches'})).toHaveAttribute('aria-current','page')
})
it('discards a held navigation intent when the user moves back in history before the check completes',async()=>{
  const {me}=setup(['/batches','/evidence']);await screen.findByText('private-evidence.csv')
  const check=held();me.mockImplementationOnce(()=>check.pending)
  act(()=>fireEvent(window,new Event('focus')))
  await screen.findByRole('progressbar',{name:'Checking account access'})
  fireEvent.pointerDown(heldRow('Client requests'),{button:0});fireEvent.pointerUp(heldRow('Client requests'),{button:0});fireEvent.click(heldRow('Client requests'))
  await act(async()=>{history.go!(-1)})
  await screen.findByRole('heading',{name:'Batches',level:1})
  await act(async()=>check.release())
  await act(async()=>{await new Promise(resolve=>setTimeout(resolve,50))})
  expect(screen.getByRole('heading',{name:'Batches',level:1})).toBeInTheDocument()
  expect(screen.queryByRole('heading',{name:'Client requests',level:1})).not.toBeInTheDocument()
  expect(screen.getByRole('link',{name:'Batches'})).toHaveAttribute('aria-current','page')
})
it('discards a held navigation intent when the check confirms a different user with membership',async()=>{
  const {me}=setup();await screen.findByText('private-evidence.csv')
  const check=held();me.mockImplementationOnce(()=>check.pending)
  act(()=>fireEvent(window,new Event('focus')))
  await screen.findByRole('progressbar',{name:'Checking account access'})
  fireEvent.pointerDown(heldRow('Client requests'),{button:0});fireEvent.pointerUp(heldRow('Client requests'),{button:0});fireEvent.click(heldRow('Client requests'))
  const other={...profile,user:{id:'50000000-0000-4000-8000-000000000001',display_name:'Second owner',email:'second@example.test'}}
  me.mockImplementation(async()=>({profile:other,deadline:Date.now()+3600000}))
  await act(async()=>check.release(other))
  await screen.findByText('Second owner')
  await act(async()=>{await new Promise(resolve=>setTimeout(resolve,50))})
  expect(screen.getByRole('heading',{name:'Evidence library',level:1})).toBeInTheDocument()
  expect(screen.queryByRole('heading',{name:'Client requests',level:1})).not.toBeInTheDocument()
  expect(screen.queryByText('Private owner name')).not.toBeInTheDocument()
})
it.each([401,503])('discards held navigation intent when the check fails with %s',async status=>{
  const {me}=setup();await screen.findByText('private-evidence.csv')
  const check=held();me.mockImplementationOnce(()=>check.pending)
  act(()=>fireEvent(window,new Event('focus')))
  await screen.findByRole('progressbar',{name:'Checking account access'})
  fireEvent.pointerDown(heldRow('Client requests'),{button:0});fireEvent.click(heldRow('Client requests'))
  await act(async()=>check.reject(status))
  await screen.findByRole('heading',{name:status===401?'Welcome back.':'Account service unavailable'})
  expect(screen.queryByLabelText('Workspace menu')).not.toBeInTheDocument()
  if(status===503){
    await userEvent.click(screen.getByRole('button',{name:'Retry'}))
    await screen.findByText('private-evidence.csv')
    expect(screen.queryByRole('heading',{name:'Client requests',level:1})).not.toBeInTheDocument()
  }
})
it('returns keyboard focus to the same sidebar link after a recheck of the same page',async()=>{
  const {me}=setup();await screen.findByText('private-evidence.csv')
  act(()=>screen.getByRole('link',{name:'Batches'}).focus())
  const check=held();me.mockImplementationOnce(()=>check.pending)
  act(()=>fireEvent(window,new Event('focus')))
  await screen.findByRole('progressbar',{name:'Checking account access'})
  await act(async()=>check.release())
  await screen.findByText('private-evidence.csv')
  expect(document.activeElement).toBe(screen.getByRole('link',{name:'Batches'}))
})
