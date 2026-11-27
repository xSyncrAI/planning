import {useCallback,useEffect,useLayoutEffect,useMemo,useRef,useState} from 'react'

// Remember only focus nodes for the lifetime of an explicit read. If a reader
// moves into content replaced by that read, restore its heading; surviving
// deliberate focus elsewhere always wins. No private content is cached.
export function usePaginationFocus() {
 const target=useRef<HTMLHeadingElement>(null)
 const origin=useRef<HTMLElement|null>(null)
 const movedTo=useRef<HTMLElement|null>(null)
 const [completed,setCompleted]=useState(0)
 useEffect(()=>{
  const moved=(event:FocusEvent)=>{if(origin.current&&event.target instanceof HTMLElement&&event.target!==document.body)movedTo.current=event.target===origin.current?null:event.target}
  document.addEventListener('focusin',moved)
  return()=>{document.removeEventListener('focusin',moved);origin.current=null;movedTo.current=null}
 },[])
 useLayoutEffect(()=>{
  const button=origin.current,moved=movedTo.current;origin.current=null;movedTo.current=null
  if(button&&(!moved||!moved.isConnected)&&(document.activeElement===button||document.activeElement===document.body))target.current?.focus()
 },[completed])
 const start=useCallback((button:HTMLElement)=>{origin.current=button;movedTo.current=null},[])
 const complete=useCallback(()=>{if(origin.current)setCompleted(n=>n+1)},[])
 const cancel=useCallback(()=>{origin.current=null;movedTo.current=null},[])
 return useMemo(()=>({target,start,complete,cancel}),[start,complete,cancel])
}
