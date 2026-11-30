import {useCallback,useContext,useEffect,useMemo,useRef,useState,type ReactNode} from 'react'
import {Context,type Entry} from './context'
import {RuntimeContext} from '../session/context'
import {validExecution,validPage,validProgress,terminal,type Ref} from './api'

export function ProgressProvider({org,enabled,children}:{org:string|null;enabled:boolean;children:ReactNode}) {
 const session=useContext(RuntimeContext)
 const [entries,setEntries]=useState<Record<string,Entry>>({}),[selected,setSelected]=useState<string|null>(null),[watched,setWatched]=useState<string|null>(null),[dialog,setDialog]=useState(false),[page,setPage]=useState<string|null>(null),[next,setNext]=useState<string|null>(null),[discoveryError,setDiscoveryError]=useState(false)
 const latest=useRef(entries)
 useEffect(()=>{latest.current=entries},[entries])
 const [discovered,setDiscovered]=useState<string[]>([])
 const [refreshToken,setRefreshToken]=useState(0)
 const select=useCallback((r:Ref,open=false)=>{setEntries(old=>old[r.submission_id]?old:{...old,[r.submission_id]:{ref:r}});setSelected(r.submission_id);if(open){setDialog(true);setRefreshToken(old=>old+1)}},[])
 // A page can follow one submission's status without selecting it for the workspace
 // banner. Selection stays a user or discovery decision, so opening a batch never
 // inserts the banner above a page that is already painted.
 const watch=useCallback((r:Ref)=>{setEntries(old=>old[r.submission_id]?old:{...old,[r.submission_id]:{ref:r}});setWatched(r.submission_id);return()=>setWatched(old=>old===r.submission_id?null:old)},[])
 useEffect(()=>{
  if(!org||!enabled||!session)return
  const controller=new AbortController();let timer:ReturnType<typeof setTimeout>|undefined,working=false,backoff=2500
  const fetched=new Set<string>()
  const request=async(path:string)=>{
   const r=await fetch(path,{credentials:'same-origin',cache:'no-store',signal:AbortSignal.any([controller.signal,AbortSignal.timeout(15000)])})
   if(r.status===401)session.endSession()
   if(r.status===403){setEntries({});setDiscovered([]);setSelected(null);setDialog(false);throw new Error('denied')}
   if(r.status===404)throw new Error('missing')
   if(!r.ok)throw new Error('unavailable')
   const v:unknown=await r.json();controller.signal.throwIfAborted();return v
  }
  const base=`/api/v1/organizations/${org}`
  async function refresh(){
   if(working||controller.signal.aborted||document.hidden)return
   working=true
   try{
    const v=await request(base+'/analysis-progress'+(page?'?cursor='+encodeURIComponent(page):''))
    if(!validPage(v,org!))throw new Error('Invalid progress discovery')
    setDiscoveryError(false);setNext(v.next_cursor);setDiscovered(v.items.map(p=>p.submission_id))
    setEntries(old=>{
     const keep:Record<string,Entry>={}
     for(const id of [selected,watched])if(id&&old[id])keep[id]=old[id]
     for(const p of v.items){const oldP=old[p.submission_id]?.progress;keep[p.submission_id]=oldP&&oldP.revision>p.revision?old[p.submission_id]:{ref:{batch_id:p.batch_id,submission_id:p.submission_id,request_count:p.execution.total},progress:p,execution:p.execution}}
     return keep
    })
    if(!selected&&v.items[0])setSelected(v.items[0].submission_id)
    backoff=2500
   }catch{if(!controller.signal.aborted){setDiscoveryError(true);backoff=Math.min(backoff*2,30000)}}
   for(const id of new Set([selected,watched].filter((x):x is string=>!!x))){
    const entry=latest.current[id]
    if(entry&&(!fetched.has(id)||!(entry.progress&&terminal(entry.progress)))){
     fetched.add(id)
     const path=base+`/batches/${entry.ref.batch_id}/analysis-submissions/${entry.ref.submission_id}`
     try{
      const v=await request(path+'/progress')
      if(!validProgress(v,org!,entry.ref))throw new Error('Invalid progress')
      setEntries(old=>{const current=old[id];if(current?.progress&&current.progress.revision>v.revision)return old;return {...old,[id]:{ref:entry.ref,progress:v,execution:v.execution,error:false}}})
     }catch(error){
      if(!controller.signal.aborted){
       // Released execution totals remain useful with an older stage endpoint.
       try{if(error instanceof Error&&error.message==='denied')throw error;const v=await request(path+'/execution');if(!validExecution(v)||entry.ref.request_count!==undefined&&v.total!==entry.ref.request_count)throw new Error('Invalid execution');setEntries(old=>({...old,[id]:{...old[id],ref:entry.ref,execution:v,error:true}}))}
       catch(failure){if(!controller.signal.aborted)setEntries(old=>({...old,[id]:failure instanceof Error&&['denied','missing'].includes(failure.message)?{ref:entry.ref,error:true}:{...old[id],ref:entry.ref,error:true}}))}
      }
     }
    }
   }
   working=false
   if(!controller.signal.aborted)timer=setTimeout(()=>void refresh(),backoff)
  }
  function visibility(){if(!document.hidden){clearTimeout(timer);void refresh()}}
  void refresh();document.addEventListener('visibilitychange',visibility)
  return()=>{controller.abort();clearTimeout(timer);document.removeEventListener('visibilitychange',visibility)}
 },[org,enabled,selected,watched,page,session,refreshToken])
 const close=useCallback(()=>setDialog(false),[])
 const dismiss=useCallback(()=>{setDialog(false);setSelected(null)},[])
 const value=useMemo(()=>({entries,items:discovered.map(id=>entries[id]).filter(Boolean),selected,dialog,next,discoveryError,select,watch,close,dismiss,more:()=>setPage(next),first:()=>setPage(null),paged:page!==null}),[entries,discovered,selected,dialog,next,discoveryError,select,watch,close,dismiss,page])
 return <Context.Provider value={value}>{children}</Context.Provider>
}
