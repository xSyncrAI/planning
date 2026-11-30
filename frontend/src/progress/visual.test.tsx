import {act,fireEvent,render,screen,waitFor,within} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {MemoryRouter} from 'react-router'
import {ThemeProvider} from '@mui/material'
import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {RuntimeContext} from '../session/context'
import {createSessionRuntime} from '../session/runtime'
import {theme} from '../theme/theme'
import {ProgressProvider} from './ProgressContext'
import {ProgressWorkspace} from './ProgressWorkspace'
import {PipelineView,RequestDistribution} from './PipelineView'
import {stageIds,validActivity,validOutcomes,validProgress,joinActivity,type Progress,type RunOutcomes} from './api'
const org='20000000-0000-4000-8000-000000000001',batch='30000000-0000-4000-8000-000000000001',id='40000000-0000-4000-8000-000000000001',caseId='50000000-0000-4000-8000-000000000001'
const stamp='2026-11-29T18:00:00Z',ref={batch_id:batch,submission_id:id,request_count:15}
function fixture():Progress{return {progress_version:'batch-progress-v2',organization_id:org,...ref,revision:1,observed_at:stamp,last_progress_at:stamp,observation:'available',processing:'completed',active_stage:'outcomes',files:{included:4,ready:4,pending:0,failed:0,excluded:0},execution:{total:15,pending:0,running:0,completed:15,failed:0,superseded:0,outcome_pending:0,accepted:15,historical:0,invalid:0,sync_available:true,reason_codes:[]},stages:stageIds.map((stage,i)=>({stage,state:'completed',unit:i===0?'files':'requests',total:i===0?4:15,completed:i===0?4:15,running:0,failed:0,queued:0,blocked:0}))}}
function outcome():RunOutcomes{return {summary_version:'accepted-run-outcomes-v1',organization_id:org,...ref,observed_at:stamp,basis:'recorded_run_acceptance',total:15,accepted:15,auto_cleared:6,review_required:8,human_resolved:1,unavailable:0,historical:0,invalid:0,superseded:0}}
let p=fixture(),summaryFailure=false,stageFailure=false,activityFailure=false,summaryRequests=0
const body=(v:unknown,status=200)=>new Response(JSON.stringify(v),{status})
beforeEach(()=>{
 p=fixture();summaryFailure=false;stageFailure=false;activityFailure=false;summaryRequests=0
 vi.stubGlobal('matchMedia',vi.fn((q:string)=>({matches:false,media:q,onchange:null,addListener:vi.fn(),removeListener:vi.fn(),addEventListener:vi.fn(),removeEventListener:vi.fn(),dispatchEvent:vi.fn()})))
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>{
  if(path.includes('/analysis-progress'))return body({items:[p],next_cursor:null})
  if(path.endsWith('/progress/outcomes')){summaryRequests++;return summaryFailure?body({},503):body(outcome())}
  if(path.includes('/progress/requests'))return activityFailure?body({},503):body({items:[{request_id:id,observation:null}],next_cursor:null})
  if(path.includes('/execution/requests'))return body({items:[{id,processing:'completed',last_error:null,case_id:caseId}],next_cursor:null})
  if(path.endsWith('/execution'))return body(p.execution)
  return stageFailure?body({},503):body(p)
 }))
})
afterEach(()=>{vi.unstubAllGlobals();vi.useRealTimers()})
function root(){return <MemoryRouter><RuntimeContext.Provider value={createSessionRuntime()}><ThemeProvider theme={theme}><ProgressProvider org={org} enabled><ProgressWorkspace/></ProgressProvider></ThemeProvider></RuntimeContext.Provider></MemoryRouter>}
it('validates v2 blocked accounting, outcome coverage and activity identities',()=>{
 expect(validProgress(p,org,ref)).toBe(true)
 const bad={...p,stages:p.stages.map(s=>({...s,blocked:1}))};expect(validProgress(bad,org,ref)).toBe(false)
 expect(validOutcomes(outcome(),org,ref)).toBe(true)
 expect(validOutcomes({...outcome(),auto_cleared:7},org,ref)).toBe(false)
 expect(validOutcomes({...outcome(),submission_id:caseId},org,ref)).toBe(false)
 expect(validActivity({items:[{request_id:id,observation:{organization_id:batch}}],next_cursor:null},org)).toBe(false)
 expect(joinActivity({items:[{request_id:id,observation:null}],next_cursor:null},{items:[{id:caseId,processing:'running',last_error:null}],next_cursor:null})).toBeNull()
})
it('bounds tiles, preserves unknowns, and handles zero requests without a full strip',()=>{
 const v=render(<RequestDistribution execution={undefined}/>);expect(screen.getByText('Total unavailable')).toBeVisible()
 v.rerender(<RequestDistribution execution={p.execution}/>);expect(v.container.querySelectorAll('.request-tile')).toHaveLength(15)
 v.rerender(<RequestDistribution execution={{...p.execution,total:1000,completed:1000}}/>);expect(v.container.querySelectorAll('.request-tile')).toHaveLength(0);expect(v.container.querySelectorAll('.request-strip span')).toHaveLength(1)
 v.rerender(<RequestDistribution execution={{...p.execution,total:0,completed:0,accepted:0}}/>);expect(v.container.querySelector('.request-strip')).toBeNull();expect(screen.getByText(/No requests/)).toBeVisible()
})
it('keeps terminal live status immediate while completed-stage recap stays static',async()=>{
 const user=userEvent.setup();render(root());await user.click(await screen.findByRole('button',{name:'View progress'}))
 const dialog=screen.getByRole('dialog');expect(dialog.querySelector('.pipeline-live strong')).toHaveTextContent('Processing completed')
 expect(within(dialog).getByText('Completed stage recap')).toBeVisible();expect(dialog.querySelector('.scene-running')).toBeNull()
 expect(within(dialog).getByRole('link',{name:'View cases'})).toHaveAttribute('href',`/review?batch_id=${batch}`)
 expect(dialog.querySelectorAll('.request-tile')).toHaveLength(15)
 await user.click(within(dialog).getByRole('checkbox',{name:'Pause motion'}));expect(dialog.querySelector('.pipeline')).toHaveClass('motion-off')
})
it('separates failed stage reads from valid execution and outcome reads',async()=>{
 stageFailure=true;render(root());await userEvent.setup().click(await screen.findByRole('button',{name:'View progress'}))
 expect(await screen.findByText(/Recorded execution totals remain readable/)).toBeVisible()
 expect(screen.getByText('15 total')).toBeVisible();expect(screen.queryByText(/Accepted-run outcome summary could not/)).toBeNull()
})
it('loads bounded request activity only on expansion and isolates its failures',async()=>{
 const user=userEvent.setup();render(root());await user.click(await screen.findByRole('button',{name:'View progress'}))
 expect(vi.mocked(fetch).mock.calls.some(([p])=>String(p).includes('/progress/requests'))).toBe(false)
 await user.click(screen.getByText('Request activity'))
 expect(await screen.findByRole('cell',{name:id.slice(0,8)})).toBeVisible()
 expect(vi.mocked(fetch).mock.calls.some(([p])=>String(p).includes('limit=25'))).toBe(true)
 activityFailure=true;await user.click(screen.getByRole('button',{name:'Refresh progress'}))
 expect(await screen.findByText(/Request activity could not be refreshed/)).toBeVisible();expect(screen.getByText('15 total')).toBeVisible()
 expect(screen.queryByText(/Accepted-run outcome summary could not/)).toBeNull()
})
it('recovers outcome summary after terminal execution without reopening and stops once recovered',async()=>{
 vi.useFakeTimers();summaryFailure=true;render(root())
 await act(async()=>{await vi.advanceTimersByTimeAsync(0)})
 expect(summaryRequests).toBeGreaterThan(0)
 summaryFailure=false
 await act(async()=>{await vi.advanceTimersByTimeAsync(5000)})
 const recovered=summaryRequests;expect(recovered).toBeGreaterThan(1)
 await act(async()=>{await vi.advanceTimersByTimeAsync(5000)})
 expect(summaryRequests).toBe(recovered)
 expect(vi.mocked(fetch).mock.calls.every(([,init])=>!init?.method||init.method==='GET')).toBe(true)
})
it('stops unsupported summary retries and supports an explicit refresh',async()=>{
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>path.endsWith('/progress/outcomes')?body({},404):body(path.includes('/analysis-progress')?{items:[p],next_cursor:null}:p)))
 const user=userEvent.setup();render(root());await user.click(await screen.findByRole('button',{name:'View progress'}))
 expect(await screen.findByText(/categories are unavailable on this deployment/)).toBeVisible()
 const before=vi.mocked(fetch).mock.calls.filter(([p])=>String(p).endsWith('/progress/outcomes')).length
 await user.click(screen.getByRole('button',{name:'Refresh progress'}))
 await waitFor(()=>expect(vi.mocked(fetch).mock.calls.filter(([p])=>String(p).endsWith('/progress/outcomes')).length).toBeGreaterThan(before))
})
it('does not show an active illustration during stalls or unavailable stage observation',async()=>{
 p={...p,processing:'running',observation:'stalled'};render(root());await userEvent.setup().click(await screen.findByRole('button',{name:'View progress'}))
 expect(screen.getByRole('dialog').querySelector('.scene-running')).toBeNull()
 p={...p,revision:2,observation:'unavailable'};act(()=>fireEvent(document,new Event('visibilitychange')))
 expect(await screen.findByText(/stage detail is unavailable/)).toBeVisible();expect(screen.getByRole('dialog').querySelector('.scene-running')).toBeNull()
})

it('shows human-resolved acceptance separately and retains explicit unknown coverage',()=>{
 const entry={ref,progress:p,execution:p.execution,outcomes:outcome()}
 const wrap=(value:typeof entry)=><MemoryRouter><ThemeProvider theme={theme}><ProgressProvider org={null} enabled={false}><PipelineView entry={value} displayed={p} paused={false} onPause={()=>{}}/></ProgressProvider></ThemeProvider></MemoryRouter>
 const v=render(wrap(entry));expect(screen.getByText('1 human-resolved',{exact:true})).toBeVisible();expect(screen.getByText('6 auto-cleared',{exact:true})).toBeVisible();expect(screen.getByText('8 need review',{exact:true})).toBeVisible()
 v.rerender(wrap({...entry,outcomes:{...outcome(),auto_cleared:0,review_required:0,human_resolved:0,unavailable:15}}))
 expect(screen.getByText('Outcome categories unavailable',{exact:true})).toBeVisible();expect(screen.queryByText('0 auto-cleared',{exact:true})).toBeNull()
})
it('distinguishes mixed blocked participants from queued stage work in badges',()=>{
 const live=fixture();live.processing='running';live.active_stage='matching';live.stages[2]={...live.stages[2],state:'running',completed:11,running:1,failed:0,blocked:2,queued:1}
 render(<MemoryRouter><ThemeProvider theme={theme}><ProgressProvider org={null} enabled={false}><PipelineView entry={{ref,progress:live,execution:live.execution}} displayed={live} paused={false} onPause={()=>{}}/></ProgressProvider></ThemeProvider></MemoryRouter>)
 expect(screen.getByText('1 active · 2 blocked',{exact:true})).toBeVisible()
})

it('keeps all-failed work distinct from successful processing or clearance',()=>{
 const live=fixture();live.processing='failed';live.execution={...live.execution,completed:0,failed:15,accepted:0};live.stages=live.stages.map((s,i)=>i===0?s:{...s,completed:0,failed:i===1?15:0,blocked:i>1?15:0,state:i===1?'failed':'blocked'})
 const v=render(<MemoryRouter><ThemeProvider theme={theme}><ProgressProvider org={null} enabled={false}><PipelineView entry={{ref,progress:live,execution:live.execution}} displayed={live} paused={false} onPause={()=>{}}/></ProgressProvider></ThemeProvider></MemoryRouter>)
 expect(screen.getByRole('heading',{name:'Processing failed'})).toBeVisible();expect(v.container.querySelector('.scene-result-seal')).toBeNull();expect(v.container.querySelector('.scene-running')).toBeNull();expect(screen.getByText(/15 failed requests/)).toBeVisible()
})

it('retains execution-only legacy fallback when both progress versions are unsupported',async()=>{
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>{
  if(path.includes('/analysis-progress'))return body({items:[],next_cursor:null})
  if(path.endsWith('/execution'))return body(p.execution)
  return body({},404)
 }))
 // Discover a selected reference through the normal initial discovery, then
 // emulate an older deployment that has only the execution read.
 const read=vi.mocked(fetch);read.mockImplementationOnce(async()=>body({items:[p],next_cursor:null}))
 render(root());await userEvent.setup().click(await screen.findByRole('button',{name:'View progress'}))
 await waitFor(()=>expect(screen.getByText('15 total')).toBeVisible())
 expect(screen.getByText(/Recorded execution totals remain readable/)).toBeVisible()
})
it('recovers a transient stage read failure even after a terminal discovery observation',async()=>{
 vi.useFakeTimers();stageFailure=true;render(root())
 await act(async()=>{await vi.advanceTimersByTimeAsync(0)})
 const reads=()=>vi.mocked(fetch).mock.calls.filter(([p])=>String(p).endsWith('/progress/v2')).length
 const failed=reads();expect(failed).toBeGreaterThan(0);stageFailure=false
 await act(async()=>{await vi.advanceTimersByTimeAsync(5000)})
 expect(reads()).toBeGreaterThan(failed)
 const recovered=reads();await act(async()=>{await vi.advanceTimersByTimeAsync(5000)})
 expect(reads()).toBe(recovered)
})
