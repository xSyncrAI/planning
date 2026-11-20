import {useEffect,useState,useRef} from 'react'
import {Alert,Button,Chip,Paper,Stack,Typography} from '@mui/material'
import {Link} from 'react-router'
import {object,uuid} from './api'

type Finding={id:string;sentence:string;incomplete:boolean;sentence_url:string;check_type:string;result:string;compared:Record<string,string|null>}
type Page={analysis_id:string|null;current:boolean;items:Finding[];next_url:string|null}
function Sentence({finding}:{finding:Finding}){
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
export function Analysis({org,caseId,analysisId,batchId,unauthorized}:{org:string;caseId:string;analysisId:string;batchId:string;unauthorized:()=>void}){
 const [page,setPage]=useState<Page|null>(null);const [error,setError]=useState(false);const [busy,setBusy]=useState(false)
 const [url,setUrl]=useState(`/api/v1/organizations/${org}/cases/${caseId}/explanation`)
 const prefix=`/api/v1/organizations/${org}/cases/${caseId}`
 useEffect(()=>{
  const controller=new AbortController()
  // eslint-disable-next-line react-hooks/set-state-in-effect -- A new scoped page discards the prior response.
  setPage(null);setError(false);setBusy(true)
  void fetch(url,{credentials:'same-origin',cache:'no-store',signal:AbortSignal.any([controller.signal,AbortSignal.timeout(15000)])}).then(async r=>{
   if(r.status===401)unauthorized()
   const v:unknown=await r.json()
   if(!r.ok||!object(v)||v.organization_id!==org||v.case_id!==caseId||v.analysis_id!==analysisId||typeof v.current!=='boolean'||!Array.isArray(v.items)||v.items.length>100||!v.items.every(f=>object(f)&&typeof f.id==='string'&&uuid.test(f.id)&&typeof f.sentence==='string'&&[...f.sentence].length<=4096&&typeof f.incomplete==='boolean'&&f.sentence_url===`${prefix}/values/explanations/${f.id}`&&typeof f.check_type==='string'&&['pass','fail','unable_to_evaluate'].includes(f.result as string)&&object(f.compared)&&Object.values(f.compared).every(x=>x===null||typeof x==='string'&&x.length<=4096))||!(v.next_url===null||typeof v.next_url==='string'&&v.next_url.startsWith(prefix+'/explanation?')))throw new Error('Invalid analysis')
   if(!controller.signal.aborted)setPage(v as unknown as Page)
  }).catch(()=>{if(!controller.signal.aborted)setError(true)}).finally(()=>{if(!controller.signal.aborted)setBusy(false)})
  return()=>controller.abort()
 },[url,org,caseId,analysisId,prefix,unauthorized])
 return <Paper variant="outlined" sx={{p:{xs:2,sm:3},my:2,overflowWrap:'anywhere'}}><Stack spacing={2}>
  <Typography variant="h2">Evidence-backed explanation</Typography>
  {busy&&<Typography role="status">Loading reconciliation checks…</Typography>}
  {error&&<Alert severity="warning">The accepted explanation could not be loaded. Refresh the case to confirm current results.</Alert>}
  {page&&!page.current&&<Alert severity="warning">Historical analysis. Changed inputs need a new analysis before closure.</Alert>}
  {page?.items.map(f=><Stack key={f.id} spacing={1} sx={{pb:2,borderBottom:1,borderColor:'divider'}}>
   <Stack direction="row" spacing={1} sx={{alignItems:'center',flexWrap:'wrap'}}><Typography variant="h3" sx={{fontSize:20,fontWeight:600}}>{f.check_type.replaceAll('_',' ')}</Typography><Chip size="small" label={f.result==='unable_to_evaluate'?'Unable to evaluate':f.result==='pass'?'Passed':'Review required'} color={f.result==='pass'?'success':'warning'}/></Stack>
   <Sentence finding={f}/>
   {Object.entries(f.compared).map(([key,value])=><Typography variant="body2" key={key}>{key.replaceAll('_',' ')}: {value??'Unknown'}</Typography>)}
  </Stack>)}
  {page&&!page.items.length&&<Typography>No grounded explanations are available for this accepted analysis.</Typography>}
  <Stack direction="row" sx={{gap:1,flexWrap:'wrap'}}>{page?.next_url&&<Button onClick={()=>setUrl(page.next_url!)}>More checks</Button>}<Button component={Link} to={`/batches/${batchId}`}>View source evidence</Button></Stack>
  <Typography variant="body2" color="text.secondary">Reconciliation clearance does not authorize payment.</Typography>
 </Stack></Paper>
}
