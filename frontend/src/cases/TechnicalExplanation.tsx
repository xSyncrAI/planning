import {useEffect,useState,useRef} from 'react'
import {Alert,Button,Typography} from '@mui/material'
import {object} from './api'
import type {Finding} from './checkPresentation'

export function TechnicalExplanation({finding,onDenied}:{finding:Finding;onDenied?:(status:number)=>void}){
 const [text,setText]=useState(finding.sentence);const [error,setError]=useState(false);const [busy,setBusy]=useState(false)
 const active=useRef<AbortController|null>(null)
 useEffect(()=>()=>active.current?.abort(),[])
 async function expand(){
  if(busy)return
  const controller=new AbortController();active.current=controller;setBusy(true);setError(false)
  try{
   let next:string|null=finding.sentence_url;let full='';let expected=0
   for(let page=0;next!==null&&page<26;page++){
    const r=await fetch(next,{credentials:'same-origin',cache:'no-store',signal:AbortSignal.any([controller.signal,AbortSignal.timeout(15000)])})
    controller.signal.throwIfAborted()
    if(r.status===401||r.status===403){onDenied?.(r.status);throw new Error('Access unavailable')}
    const v:unknown=await r.json()
    if(!r.ok||!object(v)||typeof v.text!=='string'||[...v.text].length>4096||v.offset!==expected||!(v.next_url===null||typeof v.next_url==='string'&&v.next_url===finding.sentence_url+'?offset='+v.next_offset)||v.next_url!==null&&v.next_offset!==expected+[...v.text].length)throw new Error('Invalid explanation fragment')
    full+=v.text;expected+=[...v.text].length;next=v.next_url as string|null
    if([...full].length>100000)throw new Error('Explanation limit')
   }
   if(next!==null)throw new Error('Incomplete explanation')
   if(!controller.signal.aborted)setText(full)
  }catch{if(!controller.signal.aborted)setError(true)}finally{if(!controller.signal.aborted)setBusy(false)}
 }
 return <><Typography>{text}</Typography>{finding.incomplete&&text===finding.sentence&&<Button disabled={busy} onClick={()=>void expand()}>{busy?'Loading explanation…':'Read full explanation'}</Button>}{error&&<Alert severity="warning">The full explanation could not be loaded. The current excerpt is retained.</Alert>}</>
}
