import {useCallback,useEffect,useLayoutEffect,useMemo,useRef,useState} from 'react'

// Focus only after an explicit pagination action has committed its new content.
// Private content and session state are never cached by this hook.
export function usePaginationFocus() {
 const target=useRef<HTMLHeadingElement>(null)
 const origin=useRef<HTMLElement|null>(null)
 const [completed,setCompleted]=useState(0)
 useEffect(()=>{
  const moved=(event:FocusEvent)=>{if(origin.current&&event.target!==origin.current&&event.target!==document.body)origin.current=null}
  document.addEventListener('focusin',moved)
  return()=>{document.removeEventListener('focusin',moved);origin.current=null}
 },[])
 useLayoutEffect(()=>{
  const button=origin.current;origin.current=null
  if(button&&(document.activeElement===button||document.activeElement===document.body))target.current?.focus()
 },[completed])
 const start=useCallback((button:HTMLElement)=>{origin.current=button},[])
 const complete=useCallback(()=>{if(origin.current)setCompleted(n=>n+1)},[])
 const cancel=useCallback(()=>{origin.current=null},[])
 return useMemo(()=>({target,start,complete,cancel}),[start,complete,cancel])
}
