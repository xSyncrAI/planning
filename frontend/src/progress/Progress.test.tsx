import {act,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import {useEffect} from 'react'
import userEvent from '@testing-library/user-event'
import {MemoryRouter,Link,Route,Routes} from 'react-router'
import {ThemeProvider} from '@mui/material'
import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {RuntimeContext} from '../session/context'
import {createSessionRuntime} from '../session/runtime'
import {theme} from '../theme/theme'
import {ProgressProvider} from './ProgressContext'
import {ProgressWorkspace,StageCarousel} from './ProgressWorkspace'
import {stageIds,validProgress,type Progress} from './api'
import {useProgress} from './context'
const org='20000000-0000-4000-8000-000000000001',batch='30000000-0000-4000-8000-000000000001',id='40000000-0000-4000-8000-000000000001'
function fixture(revision=1):Progress{return {progress_version:'batch-progress-v1',organization_id:org,batch_id:batch,submission_id:id,revision,observed_at:'2026-11-25T12:00:00Z',last_progress_at:'2026-11-25T11:59:59Z',observation:'available',processing:'running',active_stage:'matching',files:{included:1,excluded:1,ready:1,pending:0,failed:0},execution:{total:2,pending:0,running:2,failed:0,completed:0,superseded:0,outcome_pending:0,accepted:0,historical:0,invalid:0,sync_available:true,reason_codes:[]},stages:stageIds.map(stage=>({stage,state:stage==='readiness'||stage==='extraction'?'completed':stage==='matching'?'running':'queued',unit:stage==='readiness'?'files':'requests',total:stage==='readiness'?1:2,completed:stage==='readiness'?1:stage==='extraction'?2:0,running:stage==='matching'?2:0,failed:0,queued:stage==='reconciliation'||stage==='outcomes'?2:0}))}}
let current=fixture(),outage=false,reduced=false,discover=true
beforeEach(()=>{
 current=fixture();outage=false;reduced=false;discover=true
 vi.stubGlobal('matchMedia',vi.fn((q:string)=>({matches:q.includes('reduced-motion')&&reduced,media:q,onchange:null,addListener:vi.fn(),removeListener:vi.fn(),addEventListener:vi.fn(),removeEventListener:vi.fn(),dispatchEvent:vi.fn()})))
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>{
  if(outage)throw new TypeError('offline')
  if(path.endsWith('/progress/outcomes'))return new Response('{}',{status:404})
  return new Response(JSON.stringify(path.includes('/analysis-progress')?{items:discover?[current]:[],next_cursor:null}:current),{status:200})
 }))
})
afterEach(()=>{vi.unstubAllGlobals();vi.useRealTimers()})
function root(key=org){return <MemoryRouter><RuntimeContext.Provider value={createSessionRuntime()}><ThemeProvider theme={theme}><ProgressProvider key={key} org={key} enabled><ProgressWorkspace/><Link to="/other">Browse elsewhere</Link><Routes><Route path="/" element={<p>First route</p>}/><Route path="/other" element={<p>Other route</p>}/></Routes></ProgressProvider></ThemeProvider></RuntimeContext.Provider></MemoryRouter>}
it('discovers after reload, reopens progress and preserves background navigation',async()=>{
 const user=userEvent.setup();const view=render(root())
 await user.click(await screen.findByRole('button',{name:'View progress'}))
 const dialog=await screen.findByRole('dialog')
 await user.click(within(dialog).getByText('Processing details'))
 expect(within(dialog).getByText(/2 of 2 requests in matching/)).toBeVisible()
 expect(within(dialog).getByText(/1 of 1 included files/)).toBeVisible()
 await user.click(within(dialog).getByRole('button',{name:'Continue browsing'}))
 await waitFor(()=>expect(screen.queryByRole('dialog')).toBeNull())
 await user.click(screen.getByRole('link',{name:'Browse elsewhere'}))
 expect(screen.getByText('Other route')).toBeVisible()
 await user.click(screen.getByRole('button',{name:'View progress'}))
 expect(await screen.findByRole('dialog')).toBeVisible()
 view.unmount();render(root())
 expect(await screen.findByRole('button',{name:'View progress'})).toBeVisible()
 expect(screen.queryByRole('dialog')).toBeNull()
})
it('renders all five stage identities without timed replay and honors reduced motion',()=>{
 reduced=true
 const view=render(<ThemeProvider theme={theme}><StageCarousel progress={current}/></ThemeProvider>)
 for(const stage of stageIds){current={...current,active_stage:stage};view.rerender(<ThemeProvider theme={theme}><StageCarousel progress={current}/></ThemeProvider>);const active=view.container.querySelector('[aria-current="step"]');expect(active).toBeTruthy();expect(active).toHaveStyle({transition:'none'})}
 expect(screen.getByRole('group',{name:'Processing stages'}).querySelectorAll('[aria-current]')).toHaveLength(1)
 expect(screen.queryByText('Auto-play')).toBeNull();expect(screen.queryByRole('button',{name:'Next stage'})).toBeNull()
})
it('retains last known state on disconnect and recovers without a mutation',async()=>{
 const user=userEvent.setup();render(root())
 await user.click(await screen.findByRole('button',{name:'View progress'}))
 await user.click(screen.getByText('Processing details'))
 outage=true;act(()=>fireEvent(document,new Event('visibilitychange')))
 expect(await screen.findByText(/Stage progress could not be refreshed/)).toBeVisible()
 expect(screen.getByText(/2 of 2 requests in matching/)).toBeVisible()
 outage=false;current={...fixture(2),active_stage:'reconciliation'}
 act(()=>fireEvent(document,new Event('visibilitychange')))
 await waitFor(()=>expect(screen.queryByText(/Stage progress could not be refreshed/)).toBeNull())
 expect(vi.mocked(fetch).mock.calls.every(([,init])=>!init?.method||init.method==='GET')).toBe(true)
})
it('rejects foreign identities, malformed cohorts and duplicate stages',()=>{
 expect(validProgress(current,org)).toBe(true)
 expect(validProgress({...current,organization_id:batch},org)).toBe(false)
 expect(validProgress({...current,stages:Array(5).fill(current.stages[0])},org)).toBe(false)
 expect(validProgress({...current,stages:current.stages.map(s=>({...s,total:99}))},org)).toBe(false)
})
it('does not regress when a lower revision arrives',async()=>{
 const user=userEvent.setup();current={...fixture(10),active_stage:'reconciliation'};current.stages=current.stages.map((s,i)=>i<3?{...s,state:'completed',completed:s.total!,running:0,queued:0}:s);render(root())
 await user.click(await screen.findByRole('button',{name:'View progress'}))
 current=fixture(2);act(()=>fireEvent(document,new Event('visibilitychange')))
 await waitFor(()=>expect(vi.mocked(fetch).mock.calls.length).toBeGreaterThan(3))
 const dialog=screen.getByRole('dialog')
 await waitFor(()=>expect(within(dialog).getByRole('heading',{name:'Run reconciliation checks'})).toBeVisible(),{timeout:10000})
},15000)

it('clears cached progress after explicit authorization denial',async()=>{
 render(root());await screen.findByRole('button',{name:'View progress'})
 vi.stubGlobal('fetch',vi.fn(async()=>new Response('{}',{status:403})))
 act(()=>fireEvent(document,new Event('visibilitychange')))
 await waitFor(()=>expect(screen.queryByRole('button',{name:'View progress'})).toBeNull())
})
it('keeps multiple batches selectable across bounded discovery pages',async()=>{
 const user=userEvent.setup(),second={...fixture(2),batch_id:'50000000-0000-4000-8000-000000000001',submission_id:'60000000-0000-4000-8000-000000000001'},third={...fixture(3),batch_id:'70000000-0000-4000-8000-000000000001',submission_id:'80000000-0000-4000-8000-000000000001'}
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>new Response(JSON.stringify(path.includes('/analysis-progress')?path.includes('cursor=page2')?{items:[third],next_cursor:null}:{items:[current,second],next_cursor:'page2'}:path.includes(second.submission_id)?second:path.includes(third.submission_id)?third:current))))
 render(root());await user.click(await screen.findByRole('combobox',{name:'Active batch'}));await user.click(screen.getByRole('option',{name:'Batch 50000000'}))
 expect(await screen.findByText(/^Batch 50000000 ·/)).toBeVisible()
 await user.click(screen.getByRole('button',{name:'More active batches'}))
 await user.click(await screen.findByRole('combobox',{name:'Active batch'}));await user.click(screen.getByRole('option',{name:'Batch 70000000'}))
 expect(await screen.findByText(/^Batch 70000000 ·/)).toBeVisible()
 await user.click(screen.getByRole('button',{name:'First active batches'}));await waitFor(()=>expect(screen.queryByRole('button',{name:'First active batches'})).toBeNull())
})
it('does not repopulate another organization when an old request ignores cancellation',async()=>{
 let release!:(r:Response)=>void
 const pending=new Promise<Response>(resolve=>{release=resolve})
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>path.includes(org)?pending:new Response(JSON.stringify({items:[],next_cursor:null}))))
 const view=render(root());view.rerender(root(batch))
 await act(async()=>release(new Response(JSON.stringify({items:[current],next_cursor:null}))))
 expect(screen.queryByRole('button',{name:'View progress'})).toBeNull()
})
it('keeps the live region and focus stable for counter-only observations',async()=>{
 const user=userEvent.setup();render(root());await user.click(await screen.findByRole('button',{name:'View progress'}))
 const dialog=screen.getByRole('dialog'),status=within(dialog).getByRole('status'),button=within(dialog).getByRole('button',{name:'Continue browsing'})
 await user.click(within(dialog).getByText('Processing details'));button.focus();current={...fixture(9),execution:{...current.execution,pending:1,running:1}}
 act(()=>fireEvent(document,new Event('visibilitychange')))
 await waitFor(()=>expect(screen.getByText(/1 pending · 1 running/)).toBeVisible())
 expect(within(dialog).getByRole('status')).toBe(status);expect(status).toHaveAttribute('aria-live','polite');expect(button).toHaveFocus()
})
it('refreshes a terminal submission once when it is reopened',async()=>{
 const user=userEvent.setup();render(root());await user.click(await screen.findByRole('button',{name:'View progress'}))
 current={...fixture(5),stages:fixture().stages.map(s=>({...s,state:'completed',completed:s.total!,running:0,queued:0})),processing:'completed',active_stage:'outcomes',execution:{...current.execution,pending:0,running:0,completed:2,accepted:2}}
 act(()=>fireEvent(document,new Event('visibilitychange')))
 await waitFor(()=>expect(within(screen.getByRole("dialog")).getByRole("heading",{name:"Processing completed"})).toBeVisible(),{timeout:12000})
 await user.click(screen.getByRole('button',{name:'Continue browsing'}))
 await waitFor(()=>expect(screen.queryByRole('dialog')).toBeNull())
 current={...current,revision:6,execution:{...current.execution,superseded:1}}
 await user.click(screen.getByRole('button',{name:'View progress'}))
 await user.click(screen.getByText('Processing details'))
 expect(await screen.findByText(/1 superseded/)).toBeVisible()
},15000)

it('polls visible progress at 2.5-second intervals',async()=>{
 vi.useFakeTimers();render(root())
 await act(async()=>{await vi.advanceTimersByTimeAsync(0)})
 const initial=vi.mocked(fetch).mock.calls.length
 await act(async()=>{await vi.advanceTimersByTimeAsync(2499)})
 expect(vi.mocked(fetch).mock.calls).toHaveLength(initial)
 await act(async()=>{await vi.advanceTimersByTimeAsync(1)})
 expect(vi.mocked(fetch).mock.calls.length).toBeGreaterThan(initial)
})
it('keeps telemetry collapsed by default and reveals it on request',async()=>{
 const user=userEvent.setup();render(root());await user.click(await screen.findByRole('button',{name:'View progress'}))
 const dialog=screen.getByRole('dialog')
 expect(within(dialog).getByText(/Last stage progress:/)).not.toBeVisible()
 expect(within(dialog).getByText(/Reconciliation clearance never authorizes payment/)).not.toBeVisible()
 await user.click(within(dialog).getByText('Processing details'))
 expect(within(dialog).getByText(/Last stage progress:/)).toBeVisible()
 expect(within(dialog).getByText(/Reconciliation clearance never authorizes payment/)).toBeVisible()
})
function Watcher(){
 const runtime=useProgress()!,watch=runtime.watch
 useEffect(()=>watch({batch_id:batch,submission_id:id,request_count:2}),[watch])
 return <p>Watched {runtime.entries[id]?.progress?.processing??'pending'}</p>
}
it('follows a watched submission without selecting it for the banner, while discovery still shows active work',async()=>{
 discover=false
 render(<MemoryRouter><RuntimeContext.Provider value={createSessionRuntime()}><ThemeProvider theme={theme}><ProgressProvider org={org} enabled><ProgressWorkspace/><Watcher/></ProgressProvider></ThemeProvider></RuntimeContext.Provider></MemoryRouter>)
 expect(await screen.findByText('Watched running')).toBeVisible()
 expect(vi.mocked(fetch).mock.calls.some(([path])=>String(path).endsWith(`/analysis-submissions/${id}/progress/v2`))).toBe(true)
 expect(screen.queryByRole('region',{name:'Batch processing'})).not.toBeInTheDocument()
 // Active work found by discovery is still selected and shows its current progress.
 discover=true;current=fixture(2)
 act(()=>{document.dispatchEvent(new Event('visibilitychange'))})
 const banner=await screen.findByRole('region',{name:'Batch processing'})
 expect(within(banner).getByText(`Batch ${batch.slice(0,8)} · Processing`)).toBeVisible()
 expect(within(banner).getByText('Match supporting records')).toBeVisible()
})
it('refreshes a watched submission without waiting for a stalled read of the selected one',async()=>{
 const batchB='30000000-0000-4000-8000-000000000002',idB='40000000-0000-4000-8000-000000000002'
 const selectedB={...fixture(),batch_id:batchB,submission_id:idB}
 const stalled:string[]=[];let aborted=0
 vi.stubGlobal('fetch',vi.fn((path:string,init?:RequestInit)=>{
  if(path.includes('/analysis-progress'))return Promise.resolve(new Response(JSON.stringify({items:[selectedB],next_cursor:null}),{status:200}))
  if(path.includes(`/analysis-submissions/${idB}/`)){stalled.push(path);return new Promise<Response>((_,reject)=>init?.signal?.addEventListener('abort',()=>{aborted++;reject(new DOMException('Aborted','AbortError'))}))}
  return Promise.resolve(new Response(JSON.stringify(current),{status:200}))
 }))
 const tree=(watching:boolean)=><MemoryRouter><RuntimeContext.Provider value={runtime}><ThemeProvider theme={theme}><ProgressProvider org={org} enabled><ProgressWorkspace/>{watching&&<Watcher/>}</ProgressProvider></ThemeProvider></RuntimeContext.Provider></MemoryRouter>
 const runtime=createSessionRuntime()
 const view=render(tree(false))
 // B (selected by discovery for the banner) has a detail read that never answers.
 expect(await screen.findByText(`Batch ${batchB.slice(0,8)} · Processing`)).toBeVisible()
 await waitFor(()=>expect(stalled.some(p=>p.endsWith('/progress/v2'))).toBe(true))
 // A different submission (A) is watched by a page: its status arrives regardless.
 view.rerender(tree(true))
 expect(await screen.findByText('Watched running')).toBeVisible()
 expect(stalled.length-aborted).toBeGreaterThan(0)
 expect(screen.getByText(`Batch ${batchB.slice(0,8)} · Processing`)).toBeVisible()
 // Leaving cancels the outstanding read.
 view.unmount()
 expect(aborted).toBe(stalled.length)
})
it('does not let a watched read that started before access was withdrawn repopulate progress',async()=>{
 let answer!:()=>void
 vi.stubGlobal('fetch',vi.fn((path:string)=>{
  if(path.includes('/analysis-progress'))return Promise.resolve(new Response('{}',{status:403}))
  return new Promise<Response>(resolve=>{answer=()=>resolve(new Response(JSON.stringify(current),{status:200}))})
 }))
 render(<MemoryRouter><RuntimeContext.Provider value={createSessionRuntime()}><ThemeProvider theme={theme}><ProgressProvider org={org} enabled><ProgressWorkspace/><Watcher/></ProgressProvider></ThemeProvider></RuntimeContext.Provider></MemoryRouter>)
 await waitFor(()=>expect(answer).toBeTypeOf('function'))
 await waitFor(()=>expect(vi.mocked(fetch).mock.calls.some(([path])=>String(path).includes('/analysis-progress'))).toBe(true))
 await act(async()=>{await new Promise(resolve=>setTimeout(resolve,20))})
 await act(async()=>{answer();await new Promise(resolve=>setTimeout(resolve,20))})
 expect(screen.getByText('Watched pending')).toBeInTheDocument()
 expect(screen.queryByRole('region',{name:'Batch processing'})).not.toBeInTheDocument()
})
