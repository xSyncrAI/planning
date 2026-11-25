import {useEffect,useRef,useState} from 'react'
import {stageIds,terminal,type Progress} from './api'

// Complete the 1.4-second movement, then leave one settled second to read.
export const MIN_STAGE_DISPLAY_MS=2400
const keyOf=(p:Progress)=>`${p.organization_id}:${p.submission_id}`
// Visit every stage without changing its reported state; execution never waits.
export function useStageDwell(progress:Progress|undefined,open:boolean) {
 const [cursor,setCursor]=useState(()=>progress?{key:keyOf(progress),index:0}:null)
 const clock=useRef<{key:string;index:number;at:number}|null>(null)
 const key=progress?keyOf(progress):null
 const index=progress?(cursor?.key===key?cursor.index:0):0
 useEffect(()=>{
  if(!open||!progress||progress.observation!=='available'){clock.current=null;return}
  const now=Date.now()
  if(clock.current?.key!==key||clock.current.index!==index)clock.current={key:key!,index,at:now}
  if(cursor?.key!==key){
   const timer=setTimeout(()=>setCursor({key:key!,index}),0)
   return()=>clearTimeout(timer)
  }
  const target=terminal(progress)?4:stageIds.indexOf(progress.active_stage)
  const next=index<target?index+1:-1
  if(next<0)return
  const timer=setTimeout(()=>setCursor({key:key!,index:next}),Math.max(0,MIN_STAGE_DISPLAY_MS-(now-clock.current.at)))
  return()=>clearTimeout(timer)
 },[progress,open,key,index,cursor])
 if(!progress||!open)return progress
 return {...progress,active_stage:stageIds[index]}
}
