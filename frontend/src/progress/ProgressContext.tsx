import {useCallback,useContext,useEffect,useMemo,useRef,useState,type ContextType,type Dispatch,type ReactNode,type SetStateAction} from 'react'
import {Context,type Entry} from './context'
import {RuntimeContext} from '../session/context'
import {validExecution,validPage,validProgress,terminal,type Progress,type Ref} from './api'

type Session=NonNullable<ContextType<typeof RuntimeContext>>
type Request=(path:string)=>Promise<unknown>
type Entries=Dispatch<SetStateAction<Record<string,Entry>>>

// Reads for one scope (organization, enabled access, and the loop that owns signal).
// A 401 ends the session; a 403 withdraws all progress through deny().
function requester(session:Session,signal:AbortSignal,deny:()=>void):Request {
 return async path=>{
  const r=await fetch(path,{credentials:'same-origin',cache:'no-store',signal:AbortSignal.any([signal,AbortSignal.timeout(15000)])})
  if(r.status===401)session.endSession()
  if(r.status===403){deny();throw new Error('denied')}
  if(r.status===404)throw new Error('missing')
  if(!r.ok)throw new Error('unavailable')
  const v:unknown=await r.json();signal.throwIfAborted();return v
 }
}

// Refreshes one submission's detail. Results are written only while current() holds:
// the owning loop is not cancelled and access has not been withdrawn since it started.
async function refreshDetail(org:string,id:string,ref:Ref,request:Request,signal:AbortSignal,current:()=>boolean,setEntries:Entries):Promise<Progress|undefined>{
 const path=`/api/v1/organizations/${org}/batches/${ref.batch_id}/analysis-submissions/${ref.submission_id}`
 try{
  const v=await request(path+'/progress')
  if(!validProgress(v,org,ref))throw new Error('Invalid progress')
  if(current())setEntries(old=>{const existing=old[id];if(existing?.progress&&existing.progress.revision>v.revision)return old;return {...old,[id]:{ref,progress:v,execution:v.execution,error:false}}})
  return v
 }catch(error){
  if(signal.aborted)return
  // Released execution totals remain useful with an older stage endpoint.
  try{if(error instanceof Error&&error.message==='denied')throw error;const v=await request(path+'/execution');if(!validExecution(v)||ref.request_count!==undefined&&v.total!==ref.request_count)throw new Error('Invalid execution');if(current())setEntries(old=>({...old,[id]:{...old[id],ref,execution:v,error:true}}))}
  catch(failure){if(!signal.aborted&&current())setEntries(old=>({...old,[id]:failure instanceof Error&&['denied','missing'].includes(failure.message)?{ref,error:true}:{...old[id],ref,error:true}}))}
 }
}

export function ProgressProvider({org,enabled,children}:{org:string|null;enabled:boolean;children:ReactNode}) {
 const session=useContext(RuntimeContext)
 const [entries,setEntries]=useState<Record<string,Entry>>({}),[selected,setSelected]=useState<string|null>(null),[watched,setWatched]=useState<string|null>(null),[dialog,setDialog]=useState(false),[page,setPage]=useState<string|null>(null),[next,setNext]=useState<string|null>(null),[discoveryError,setDiscoveryError]=useState(false)
 const [discovered,setDiscovered]=useState<string[]>([])
 const latest=useRef(entries)
 useEffect(()=>{latest.current=entries},[entries])
 const watching=useRef(watched)
 useEffect(()=>{watching.current=watched},[watched])
 // Incremented when access is withdrawn (403): reads that started earlier, in either
 // loop, no longer write their results.
 const access=useRef(0)
 const deny=useCallback(()=>{access.current++;setEntries({});setDiscovered([]);setSelected(null);setDialog(false)},[])
 const [refreshToken,setRefreshToken]=useState(0)
 const select=useCallback((r:Ref,open=false)=>{setEntries(old=>old[r.submission_id]?old:{...old,[r.submission_id]:{ref:r}});setSelected(r.submission_id);if(open){setDialog(true);setRefreshToken(old=>old+1)}},[])
 // A page can follow one submission's status without selecting it for the workspace
 // banner. Selection stays a user or discovery decision, so opening a batch never
 // inserts the banner above a page that is already painted. The watched submission
 // has its own refresh loop, so a slow or failing read for the selected (banner)
 // submission never delays the page's status, and the other way round.
 const watch=useCallback((r:Ref)=>{setEntries(old=>old[r.submission_id]?old:{...old,[r.submission_id]:{ref:r}});setWatched(r.submission_id);return()=>setWatched(old=>old===r.submission_id?null:old)},[])
 // Discovery and the selected (banner) submission.
 useEffect(()=>{
  if(!org||!enabled||!session)return
  const controller=new AbortController();let timer:ReturnType<typeof setTimeout>|undefined,working=false,backoff=2500
  const fetched=new Set<string>()
  const request=requester(session,controller.signal,deny)
  const base=`/api/v1/organizations/${org}`
  async function refresh(){
   if(working||controller.signal.aborted||document.hidden)return
   working=true
   const scope=access.current,current=()=>!controller.signal.aborted&&access.current===scope
   try{
    const v=await request(base+'/analysis-progress'+(page?'?cursor='+encodeURIComponent(page):''))
    if(!validPage(v,org!))throw new Error('Invalid progress discovery')
    if(current()){
     setDiscoveryError(false);setNext(v.next_cursor);setDiscovered(v.items.map(p=>p.submission_id))
     setEntries(old=>{
      const keep:Record<string,Entry>={}
      for(const id of [selected,watching.current])if(id&&old[id])keep[id]=old[id]
      for(const p of v.items){const oldP=old[p.submission_id]?.progress;keep[p.submission_id]=oldP&&oldP.revision>p.revision?old[p.submission_id]:{ref:{batch_id:p.batch_id,submission_id:p.submission_id,request_count:p.execution.total},progress:p,execution:p.execution}}
      return keep
     })
     if(!selected&&v.items[0])setSelected(v.items[0].submission_id)
    }
    backoff=2500
   }catch{if(!controller.signal.aborted){setDiscoveryError(true);backoff=Math.min(backoff*2,30000)}}
   // A selected submission that is also watched is refreshed by the watch loop.
   const entry=selected&&selected!==watching.current?latest.current[selected]:undefined
   if(selected&&entry&&(!fetched.has(selected)||!(entry.progress&&terminal(entry.progress)))){
    fetched.add(selected)
    await refreshDetail(org!,selected,entry.ref,request,controller.signal,current,setEntries)
   }
   working=false
   if(!controller.signal.aborted)timer=setTimeout(()=>void refresh(),backoff)
  }
  function visibility(){if(!document.hidden){clearTimeout(timer);void refresh()}}
  void refresh();document.addEventListener('visibilitychange',visibility)
  return()=>{controller.abort();clearTimeout(timer);document.removeEventListener('visibilitychange',visibility)}
 },[org,enabled,selected,page,session,refreshToken,deny])
 // The watched submission: polled until terminal, cancelled when the watch ends, access
 // is withheld, or the organization changes.
 useEffect(()=>{
  if(!org||!enabled||!session||!watched)return
  const controller=new AbortController();let timer:ReturnType<typeof setTimeout>|undefined,working=false,backoff=2500,fetched=false
  const request=requester(session,controller.signal,deny)
  async function refresh(){
   const entry=latest.current[watched!]
   if(working||controller.signal.aborted||document.hidden||!entry||fetched&&entry.progress&&terminal(entry.progress))return
   working=true;fetched=true
   const scope=access.current
   const progress=await refreshDetail(org!,watched!,entry.ref,request,controller.signal,()=>!controller.signal.aborted&&access.current===scope,setEntries)
   working=false
   if(controller.signal.aborted||progress&&terminal(progress))return
   backoff=progress?2500:Math.min(backoff*2,30000)
   timer=setTimeout(()=>void refresh(),backoff)
  }
  function visibility(){if(!document.hidden){clearTimeout(timer);void refresh()}}
  void refresh();document.addEventListener('visibilitychange',visibility)
  return()=>{controller.abort();clearTimeout(timer);document.removeEventListener('visibilitychange',visibility)}
 },[org,enabled,watched,session,refreshToken,deny])
 const close=useCallback(()=>setDialog(false),[])
 const dismiss=useCallback(()=>{setDialog(false);setSelected(null)},[])
 const value=useMemo(()=>({entries,items:discovered.map(id=>entries[id]).filter(Boolean),selected,dialog,next,discoveryError,select,watch,close,dismiss,more:()=>setPage(next),first:()=>setPage(null),paged:page!==null}),[entries,discovered,selected,dialog,next,discoveryError,select,watch,close,dismiss,page])
 return <Context.Provider value={value}>{children}</Context.Provider>
}
