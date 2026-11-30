import {useCallback,useContext,useEffect,useMemo,useRef,useState,type ReactNode} from 'react'
import {Context,type Entry,type ReadState} from './context'
import {RuntimeContext} from '../session/context'
import {joinActivity,validActivity,validExecution,validOutcomes,validPage,validProgress,terminal,type Ref} from './api'

class ReadFailure extends Error { readonly status:number; constructor(status:number){super(String(status));this.status=status} }
const now=()=>new Date().toISOString()
const unsupported=(e:unknown)=>e instanceof ReadFailure&&[404,405,501].includes(e.status)
type Read=(path:string,extra?:AbortSignal)=>Promise<unknown>
type Patch=(key:string,change:(entry:Entry)=>Entry)=>void
type EndpointSupport={legacyV2:boolean}

const record=(e:Entry,key:keyof NonNullable<Entry['reads']>,value:ReadState):Entry=>({...e,reads:{...e.reads,[key]:value}})

function createRead(signal:AbortSignal,active:()=>boolean,deny:(status:number)=>void):Read {
 return async(path,extra)=>{
  const r=await fetch(path,{credentials:'same-origin',cache:'no-store',signal:AbortSignal.any([signal,AbortSignal.timeout(15000),...(extra?[extra]:[])])})
  extra?.throwIfAborted()
  if(!active())throw new DOMException('Progress scope changed','AbortError')
  if(r.status===401||r.status===403)deny(r.status)
  if(!r.ok)throw new ReadFailure(r.status)
  const value:unknown=await r.json()
  extra?.throwIfAborted()
  if(!active())throw new DOMException('Progress scope changed','AbortError')
  return value
 }
}

async function readStages(org:string,entry:Entry,path:string,request:Read,patch:Patch,active:()=>boolean,support:EndpointSupport,force:boolean) {
 const key=entry.ref.submission_id
 try{
  let value:unknown
  if(entry.reads?.stages?.unsupported&&!force)throw new ReadFailure(404)
  if(!support.legacyV2){
   try{value=await request(path+'/progress/v2')}
   catch(error){if(!unsupported(error))throw error;support.legacyV2=true}
  }
  if(support.legacyV2&&active())value=await request(path+'/progress')
  if(!validProgress(value,org,entry.ref))throw new Error('Invalid progress')
  patch(key,e=>{
   if(e.progress&&e.progress.revision>value.revision)return e
   return {...e,progress:value,execution:value.execution,error:false,reads:{...e.reads,execution:{receivedAt:now()},stages:{receivedAt:now()}}}
  })
  return false
 }catch(error){
  if(!active())return false
  const missing=unsupported(error)
  patch(key,e=>record({...e,error:true},'stages',{...e.reads?.stages,error:true,unsupported:missing}))
  try{
   const value=await request(path+'/execution')
   if(!validExecution(value)||entry.ref.request_count!==undefined&&value.total!==entry.ref.request_count)throw new Error('Invalid execution')
   patch(key,e=>record({...e,execution:value},'execution',{receivedAt:now()}))
  }catch(executionFailure){if(active()){
   if(executionFailure instanceof ReadFailure&&executionFailure.status===404)patch(key,e=>({ref:e.ref,error:true,reads:{execution:{error:true},stages:{error:true}}}))
   else patch(key,e=>record(e,'execution',{...e.reads?.execution,error:true}))
  }}
  return !missing
 }
}
export function ProgressProvider({org,enabled,children}:{org:string|null;enabled:boolean;children:ReactNode}) {
 const session=useContext(RuntimeContext)
 const [entries,setEntries]=useState<Record<string,Entry>>({}),[selected,setSelected]=useState<string|null>(null),[dialog,setDialog]=useState(false),[page,setPage]=useState<string|null>(null),[next,setNext]=useState<string|null>(null),[discoveryError,setDiscoveryError]=useState(false)
 const [watched,setWatched]=useState<string|null>(null)
 const [discovered,setDiscovered]=useState<string[]>([]),[refreshToken,setRefreshToken]=useState(0)
 const [activityOpen,setActivity]=useState(false),[activityCursor,setActivityCursor]=useState<string|null>(null)
 const latest=useRef(entries),activityAbort=useRef<AbortController|null>(null)
 const watching=useRef(watched),authority=useRef(0)
 useEffect(()=>{latest.current=entries},[entries])
 useEffect(()=>{watching.current=watched},[watched])
 const deny=useCallback((status:number)=>{
  authority.current++
  if(status===401)session?.endSession()
  setEntries({});setDiscovered([]);setSelected(null);setDialog(false);setActivity(false)
 },[session])
 const watch=useCallback((ref:Ref)=>{
  const id=ref.submission_id
  setEntries(old=>old[id]?old:{...old,[id]:{ref}})
  setWatched(id)
  return ()=>setWatched(current=>current===id?null:current)
 },[])
 const refresh=useCallback(()=>setRefreshToken(n=>n+1),[])
 const setActivityOpen=useCallback((open:boolean)=>{activityAbort.current?.abort();setActivity(open);setActivityCursor(null)},[])
 const select=useCallback((r:Ref,open=false)=>{
  setEntries(old=>old[r.submission_id]?old:{...old,[r.submission_id]:{ref:r}})
  setSelected(r.submission_id);setActivityOpen(false)
  if(open){setDialog(true);setRefreshToken(n=>n+1)}
 },[setActivityOpen])
 useEffect(()=>{
  if(!org||!enabled||!session)return
  const controller=new AbortController();let timer:ReturnType<typeof setTimeout>|undefined,working=false,backoff=2500,forceDetail=true,forceSummary=true
  const scope=authority.current,support={legacyV2:false}
  const active=()=>!controller.signal.aborted&&authority.current===scope
  const patch:Patch=(key,change)=>setEntries(old=>!old[key]||!active()?old:{...old,[key]:change(old[key])})
  const request=createRead(controller.signal,active,status=>{deny(status);controller.abort()})
  const base=`/api/v1/organizations/${org}`
  async function observe(){
   if(working||!active()||document.hidden)return
   working=true;let failed=false
   try{
    const v=await request(base+'/analysis-progress'+(page?'?cursor='+encodeURIComponent(page):''))
    if(!validPage(v,org!))throw new Error('Invalid discovery')
    setDiscoveryError(false);setNext(v.next_cursor);setDiscovered(v.items.map(p=>p.submission_id))
    setEntries(old=>{
     if(!active())return old
     const keep:Record<string,Entry>={}
     for(const id of [selected,watching.current])if(id&&old[id])keep[id]=old[id]
     for(const p of v.items){
      const prior=old[p.submission_id],oldP=prior?.progress
      if(oldP&&oldP.revision>p.revision){keep[p.submission_id]=prior;continue}
      // v1 discovery must not erase v2 blocked counts or optional read state.
      const progress=oldP?.progress_version==='batch-progress-v2'?{...oldP,execution:p.execution,processing:p.processing}:p
      keep[p.submission_id]={...prior,ref:{batch_id:p.batch_id,submission_id:p.submission_id,request_count:p.execution.total},progress,execution:p.execution,reads:{...prior?.reads,execution:{receivedAt:now()},...(progress===p?{stages:{receivedAt:now()}}:{})}}
     }
     return keep
    })
    if(!selected&&v.items[0])setSelected(v.items[0].submission_id)
   }catch{if(active()){setDiscoveryError(true);failed=true}}
   const entry=selected?latest.current[selected]:undefined
   if(entry&&active()){
    const key=entry.ref.submission_id,path=base+`/batches/${entry.ref.batch_id}/analysis-submissions/${key}`
    const mismatch=entry.outcomes&&entry.execution?.accepted!==undefined&&entry.outcomes.accepted!==entry.execution.accepted
    if(key!==watching.current&&(forceDetail||mismatch||entry.reads?.stages?.error||!entry.progress||!terminal(entry.progress))){
     const probeStages=forceDetail
     forceDetail=false
     if(await readStages(org!,entry,path,request,patch,active,support,probeStages))failed=true
    }
    const summaryDone=entry.outcomes&&(!entry.execution||entry.execution.accepted===undefined||entry.outcomes.accepted===entry.execution.accepted)
    if(active()&&(forceSummary||!entry.reads?.outcomes?.unsupported&&(!entry.progress||!terminal(entry.progress)||!summaryDone||entry.reads?.outcomes?.error))){
     forceSummary=false
     try{
      const v=await request(path+'/progress/outcomes')
      if(!validOutcomes(v,org!,entry.ref))throw new Error('Invalid outcomes')
      patch(key,e=>record({...e,outcomes:v},'outcomes',{receivedAt:now()}))
     }catch(error){
      if(active()){
       if(!unsupported(error))failed=true
       patch(key,e=>record(e,'outcomes',{...e.reads?.outcomes,error:true,unsupported:unsupported(error)}))
      }
     }
    }
    if(active()&&dialog&&activityOpen){
     const child=new AbortController();activityAbort.current=child
     try{
      const suffix='?limit=25'+(activityCursor?'&cursor='+encodeURIComponent(activityCursor):'')
      const v=await request(path+'/progress/requests'+suffix,child.signal)
      if(!validActivity(v,org!))throw new Error('Invalid activity')
      const executionPage=await request(path+'/execution/requests'+suffix,child.signal)
      const activity=joinActivity(v,executionPage)
      if(!activity)throw new Error('Invalid request execution')
      if(!child.signal.aborted)patch(key,e=>record({...e,activity},'activity',{receivedAt:now()}))
     }catch(error){if(active()&&!child.signal.aborted){if(!unsupported(error))failed=true;patch(key,e=>record(e,'activity',{...e.reads?.activity,error:true,unsupported:unsupported(error)}))}}
    }
   }
   working=false
   if(active()){backoff=failed?Math.min(backoff*2,30000):2500;timer=setTimeout(()=>void observe(),backoff)}
  }
  function visibility(){if(!document.hidden){clearTimeout(timer);void observe()}}
  void observe();document.addEventListener('visibilitychange',visibility)
  return()=>{controller.abort();activityAbort.current?.abort();clearTimeout(timer);document.removeEventListener('visibilitychange',visibility)}
 },[org,enabled,selected,page,session,refreshToken,dialog,activityOpen,activityCursor,deny])

 // The batch status card follows its own submission without opening the workspace banner.
 // Its detail polling is independent of the selected submission and its optional reads.
 useEffect(()=>{
  if(!org||!enabled||!watched)return
  const controller=new AbortController()
  const scope=authority.current,support={legacyV2:false}
  const active=()=>!controller.signal.aborted&&authority.current===scope
  const patch:Patch=(key,change)=>setEntries(old=>!old[key]||!active()?old:{...old,[key]:change(old[key])})
  const request=createRead(controller.signal,active,status=>{deny(status);controller.abort()})
  let timer:ReturnType<typeof setTimeout>|undefined,working=false,first=true,backoff=2500
  async function observe(){
   const entry=latest.current[watched!]
   if(!active()||document.hidden||working||!entry||!first&&entry.progress&&terminal(entry.progress)&&!entry.reads?.stages?.error)return
   working=true
   const path=`/api/v1/organizations/${org}/batches/${entry.ref.batch_id}/analysis-submissions/${watched}`
   const failed=await readStages(org!,entry,path,request,patch,active,support,first)
   first=false;working=false
   if(active()){backoff=failed?Math.min(backoff*2,30000):2500;timer=setTimeout(()=>void observe(),backoff)}
  }
  function visibility(){if(!document.hidden){clearTimeout(timer);void observe()}}
  void observe();document.addEventListener('visibilitychange',visibility)
  return()=>{controller.abort();clearTimeout(timer);document.removeEventListener('visibilitychange',visibility)}
 },[org,enabled,watched,refreshToken,deny])
 const close=useCallback(()=>{setDialog(false);setActivityOpen(false)},[setActivityOpen])
 const dismiss=useCallback(()=>{close();setSelected(null)},[close])
 const activityMore=useCallback(()=>{activityAbort.current?.abort();setActivityCursor(selected?entries[selected]?.activity?.next_cursor??null:null)},[selected,entries])
 const activityFirst=useCallback(()=>{activityAbort.current?.abort();setActivityCursor(null)},[])
 const value=useMemo(()=>({entries,items:discovered.map(id=>entries[id]).filter(Boolean),selected,dialog,next,discoveryError,select,watch,close,dismiss,more:()=>setPage(next),first:()=>setPage(null),paged:page!==null,activityOpen,setActivityOpen,activityCursor,activityMore,activityFirst,refresh}),[entries,discovered,selected,dialog,next,discoveryError,select,watch,close,dismiss,page,activityOpen,setActivityOpen,activityCursor,activityMore,activityFirst,refresh])
 return <Context.Provider value={value}>{children}</Context.Provider>
}
