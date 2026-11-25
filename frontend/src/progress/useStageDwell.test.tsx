import {act,renderHook} from '@testing-library/react'
import {afterEach,expect,it,vi} from 'vitest'
import {MIN_STAGE_DISPLAY_MS,useStageDwell} from './useStageDwell'
import {stageIds,type Progress} from './api'
function progress(active:Progress['active_stage'],done=false):Progress {
 const target=stageIds.indexOf(active)
 return {submission_id:'run',organization_id:'org',observation:'available',active_stage:active,processing:done?'completed':'running',stages:stageIds.map((stage,i)=>({stage,state:done||i<target?'completed':i===target?'running':'queued',unit:'requests',total:1,completed:done||i<target?1:0,running:!done&&i===target?1:0,failed:0,queued:!done&&i>target?1:0}))} as Progress
}
afterEach(()=>vi.useRealTimers())
it('visits all five confirmed stages even when processing is already complete at first open',()=>{
 vi.useFakeTimers()
 const {result}=renderHook(()=>useStageDwell(progress('outcomes',true),true))
 for(let i=0;i<5;i++){
  expect(result.current?.active_stage).toBe(stageIds[i])
  if(i<4){act(()=>vi.advanceTimersByTime(MIN_STAGE_DISPLAY_MS-1));expect(result.current?.active_stage).toBe(stageIds[i]);act(()=>vi.advanceTimersByTime(1))}
 }
 expect(result.current?.processing).toBe('completed')
})
it('queues intermediate completed stages when a poll jumps from extraction to completion',()=>{
 vi.useFakeTimers()
 const {result,rerender}=renderHook(({p})=>useStageDwell(p,true),{initialProps:{p:progress('extraction')}})
 act(()=>vi.advanceTimersByTime(MIN_STAGE_DISPLAY_MS));expect(result.current?.active_stage).toBe('extraction')
 rerender({p:progress('outcomes',true)})
 for(const stage of ['matching','reconciliation','outcomes']){act(()=>vi.advanceTimersByTime(MIN_STAGE_DISPLAY_MS));expect(result.current?.active_stage).toBe(stage)}
})
it('visits missing telemetry stages without changing their reported state or resetting dwell',()=>{
 vi.useFakeTimers()
 const initial=progress('matching')
 initial.stages[0].state='unavailable';initial.stages[1].state='unavailable'
 const {result,rerender}=renderHook(({p})=>useStageDwell(p,true),{initialProps:{p:initial}})
 expect(result.current?.active_stage).toBe('readiness')
 expect(result.current?.stages[0].state).toBe('unavailable')
 act(()=>vi.advanceTimersByTime(600))
 const next=progress('outcomes',true);next.stages[3].state='unavailable'
 rerender({p:next});act(()=>vi.advanceTimersByTime(MIN_STAGE_DISPLAY_MS-600))
 expect(result.current?.active_stage).toBe('extraction')
 for(const stage of ['matching','reconciliation','outcomes']){act(()=>vi.advanceTimersByTime(MIN_STAGE_DISPLAY_MS));expect(result.current?.active_stage).toBe(stage)}
 expect(result.current?.stages[3].state).toBe('unavailable')
})
it('cancels the recap on close, unavailable observation or identity changes',()=>{
 vi.useFakeTimers()
 const {result,rerender}=renderHook(({p,open})=>useStageDwell(p,open),{initialProps:{p:progress('outcomes',true),open:true}})
 rerender({p:progress('outcomes',true),open:false});act(()=>vi.advanceTimersByTime(10000))
 expect(result.current?.active_stage).toBe('outcomes')
 rerender({p:{...progress('outcomes',true),submission_id:'other'},open:true})
 expect(result.current?.active_stage).toBe('readiness')
 rerender({p:{...progress('outcomes',true),submission_id:'other',observation:'unavailable'},open:true})
 expect(result.current?.observation).toBe('unavailable')
})

it('holds the presentation cursor during an observation outage instead of jumping to the backend stage',()=>{
 vi.useFakeTimers()
 const {result,rerender}=renderHook(({p})=>useStageDwell(p,true),{initialProps:{p:progress('extraction')}})
 expect(result.current?.active_stage).toBe('readiness')
 rerender({p:{...progress('outcomes',true),observation:'unavailable'}})
 act(()=>vi.advanceTimersByTime(15000))
 expect(result.current?.active_stage).toBe('readiness')
 rerender({p:progress('outcomes',true)})
 for(const stage of ['extraction','matching','reconciliation','outcomes']){act(()=>vi.advanceTimersByTime(MIN_STAGE_DISPLAY_MS));expect(result.current?.active_stage).toBe(stage)}
})

it('replays the recording: queued extraction, fifteen seconds, then outcomes without intermediate telemetry',()=>{
 vi.useFakeTimers()
 const initial=progress('extraction');initial.stages[1].state='queued'
 const {result,rerender}=renderHook(({p})=>useStageDwell(p,true),{initialProps:{p:initial}})
 expect(result.current?.active_stage).toBe('readiness')
 act(()=>vi.advanceTimersByTime(MIN_STAGE_DISPLAY_MS));
 act(()=>vi.advanceTimersByTime(15000-MIN_STAGE_DISPLAY_MS));expect(result.current?.active_stage).toBe('extraction')
 const next=progress('outcomes');next.stages[2].state='unavailable';next.stages[3].state='unavailable'
 rerender({p:next})
 act(()=>vi.advanceTimersByTime(0));expect(result.current?.active_stage).toBe('matching')
 act(()=>vi.advanceTimersByTime(MIN_STAGE_DISPLAY_MS-1));expect(result.current?.active_stage).toBe('matching')
 act(()=>vi.advanceTimersByTime(1));expect(result.current?.active_stage).toBe('reconciliation')
 act(()=>vi.advanceTimersByTime(MIN_STAGE_DISPLAY_MS));expect(result.current?.active_stage).toBe('outcomes')
})
