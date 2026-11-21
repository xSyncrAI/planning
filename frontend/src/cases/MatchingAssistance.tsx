import {useEffect,useState} from 'react'
import {Alert,Button,Chip,Link,Paper,Stack,Typography} from '@mui/material'
import {object,uuid} from './api'

type Source={document_id:string;source_record_id:string;location:Record<string,string|number|null>;excerpt:string;incomplete:boolean;content_url:string}
type Advice={relation:string;source:string;target_id:string|null;disposition:'suggestion'|'abstention';hypothesis:string;uncertainty:string;references:Source[]}
type Page={organization_id:string;case_id:string;analysis_id:string;current:boolean;state:string;failure_code:string|null;requested_model:string|null;returned_model:string|null;call_count:number;items:Advice[];next_cursor:string|null;next_url:string|null}
const states:Record<string,string>={disabled:'Deterministic analysis',not_needed:'Exact matches — live assistance not needed',suggested:'Live matching suggestion',abstained:'Live investigation abstained',unavailable:'Live assistance unavailable',failed:'Live investigation failed — deterministic results retained'}
const bounded=(v:unknown,max=4096):v is string=>typeof v==='string'&&[...v].length<=max
function checked(value:unknown,org:string,caseId:string,analysisId:string):value is Page {
 if(!object(value)||value.organization_id!==org||value.case_id!==caseId||value.analysis_id!==analysisId||typeof value.current!=='boolean'||typeof value.state!=='string'||!(value.state in states)||![value.failure_code,value.requested_model,value.returned_model].every(v=>v===null||bounded(v))||!Number.isInteger(value.call_count)||Number(value.call_count)<0||Number(value.call_count)>8||!Array.isArray(value.items)||value.items.length>25)return false
 if(!value.items.every(v=>object(v)&&['supplier','po','po_line'].includes(String(v.relation))&&bounded(v.source,256)&&(v.target_id===null||typeof v.target_id==='string'&&uuid.test(v.target_id))&&['suggestion','abstention'].includes(String(v.disposition))&&(v.disposition==='suggestion')===(v.target_id!==null)&&bounded(v.hypothesis)&&['unconfirmed','insufficient_evidence'].includes(String(v.uncertainty))&&Array.isArray(v.references)&&v.references.length<=32&&v.references.every(c=>object(c)&&typeof c.document_id==='string'&&uuid.test(c.document_id)&&typeof c.source_record_id==='string'&&uuid.test(c.source_record_id)&&object(c.location)&&Object.values(c.location).every(x=>x===null||typeof x==='number'&&Number.isSafeInteger(x)||bounded(x,256))&&bounded(c.excerpt,512)&&typeof c.incomplete==='boolean'&&c.content_url===`/api/v1/organizations/${org}/documents/${c.document_id}/content`)))return false
 if((value.next_cursor===null)!==(value.next_url===null))return false
 if(value.next_url!==null){
  if(!bounded(value.next_url)||!bounded(value.next_cursor))return false
  const u=new URL(value.next_url,'http://case.local')
  if(u.origin!=='http://case.local'||u.pathname!==`/api/v1/organizations/${org}/cases/${caseId}/matching-assistance`||u.hash||u.searchParams.get('cursor')!==value.next_cursor||[...u.searchParams.keys()].some(k=>!['limit','cursor'].includes(k)||u.searchParams.getAll(k).length!==1))return false
 }
 return true
}
export function MatchingAssistance({org,caseId,analysisId,unauthorized}:{org:string;caseId:string;analysisId:string;unauthorized:()=>void}){
 const [url,setUrl]=useState(`/api/v1/organizations/${org}/cases/${caseId}/matching-assistance`)
 const [page,setPage]=useState<Page|null>(null);const [error,setError]=useState(false)
 useEffect(()=>{
  const controller=new AbortController()
  // eslint-disable-next-line react-hooks/set-state-in-effect -- Discard the previous scoped page before fetching.
  setPage(null);setError(false)
  void fetch(url,{credentials:'same-origin',cache:'no-store',signal:AbortSignal.any([controller.signal,AbortSignal.timeout(15000)])}).then(async r=>{
   if(r.status===401)unauthorized()
   const v:unknown=await r.json()
   if(!r.ok||!checked(v,org,caseId,analysisId))throw new Error('Invalid matching assistance')
   if(!controller.signal.aborted)setPage(v)
  }).catch(()=>{if(!controller.signal.aborted)setError(true)})
  return()=>controller.abort()
 },[url,org,caseId,analysisId,unauthorized])
 return <Paper data-testid="matching-assistance" variant="outlined" sx={{p:{xs:2,sm:3},my:2,overflowWrap:'anywhere'}}><Stack spacing={2}>
  <Typography variant="h2">Matching assistance</Typography>
  {!page&&!error&&<Typography role="status">Loading matching assistance…</Typography>}
  {error&&<Alert severity="warning">Matching assistance could not be loaded. Refresh the case to confirm current results.</Alert>}
  {page&&<><Chip size="small" label={states[page.state]} sx={{alignSelf:'flex-start'}}/>
   {!page.current&&<Alert severity="warning">Historical suggestion. Changed evidence needs a new analysis.</Alert>}
   {page.failure_code&&<Alert severity="warning">{page.failure_code.replaceAll('_',' ')}. No successful live recommendation is claimed.</Alert>}
   <Typography variant="body2">{page.call_count} provider {page.call_count===1?'call':'calls'} recorded{page.requested_model?` · Requested model: ${page.requested_model}`:''}{page.returned_model?` · Returned model: ${page.returned_model}`:''}</Typography>
   {page.items.map((item,index)=><Stack spacing={1} key={item.relation+item.source+index}>
    <Typography variant="h3" sx={{fontSize:20}}>{item.relation==='po_line'?'PO line':item.relation==='po'?'Purchase order':'Supplier'}: {item.disposition==='suggestion'?'Unconfirmed suggestion':'Abstained'}</Typography>
    <Typography>{item.hypothesis}</Typography><Typography variant="body2">Uncertainty: {item.uncertainty.replaceAll('_',' ')}</Typography>
    {item.references.map((ref,i)=><Stack key={ref.document_id+ref.source_record_id+i} spacing={.5}>
     <Typography component="blockquote" sx={{m:0,pl:2,borderLeft:2,borderColor:'divider'}}>{ref.excerpt}</Typography>
     <Link href={ref.content_url}>Open supporting source {i+1}</Link>{ref.incomplete&&<Typography variant="caption">Excerpt shown; open the source for the complete text.</Typography>}
    </Stack>)}
   </Stack>)}
   {page.next_url&&<Button onClick={()=>setUrl(page.next_url!)}>More recommendations</Button>}
   <Typography variant="body2" color="text.secondary">Suggestions remain unconfirmed. Required identity checks still apply. Clearance never authorizes payment.</Typography>
  </>}
 </Stack></Paper>
}
