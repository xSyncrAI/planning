import {useEffect,useState} from 'react'
import {Alert,Box,Button,Chip,Link,Paper,Stack,Typography} from '@mui/material'
import {object,uuid} from './api'
import {humanLabel} from './checkPresentation'
import {readDocumentNames} from './sourceReads'
import {SourceQuickLook,type CsvCitation} from './SourceQuickLook'

type Source={document_id:string;source_record_id:string;location:Record<string,string|number|null>;excerpt:string;incomplete:boolean;content_url:string}
const relations={
 supplier:{label:'Supplier',column:'supplier_name',evidence:'Cited supplier',reason:'Possible supplier alias.'},
 po:{label:'Purchase order',column:'po_number',evidence:'Cited PO',reason:'Possible purchase order reference.'},
 po_line:{label:'Purchase order line',column:'po_line_number',evidence:'Cited PO line',reason:'Possible purchase order line match.'},
}
type Advice={relation:keyof typeof relations;source:string;target_id:string|null;disposition:'suggestion'|'abstention';hypothesis:string;uncertainty:string;references:Source[]}
type Page={organization_id:string;case_id:string;analysis_id:string;current:boolean;state:string;failure_code:string|null;requested_model:string|null;returned_model:string|null;call_count:number;items:Advice[];next_cursor:string|null;next_url:string|null}
const states:Record<string,string>={
 disabled:'AI matching was off for this analysis.',
 not_needed:'Exact matches found. AI matching was not needed.',
 suggested:'Possible matches need review. Reconciliation checks show the recorded results.',
 abstained:'No match suggested. The available evidence was insufficient.',
 unavailable:'AI matching was unavailable.',
 failed:'AI matching failed. The rule-based results are still available.',
}
const bounded=(v:unknown,max=4096):v is string=>typeof v==='string'&&[...v].length<=max
function checked(value:unknown,org:string,caseId:string,analysisId:string):value is Page {
 if(!object(value)||value.organization_id!==org||value.case_id!==caseId||value.analysis_id!==analysisId||typeof value.current!=='boolean'||typeof value.state!=='string'||!Object.hasOwn(states,value.state)||![value.failure_code,value.requested_model,value.returned_model].every(v=>v===null||bounded(v))||!Number.isInteger(value.call_count)||Number(value.call_count)<0||Number(value.call_count)>8||!Array.isArray(value.items)||value.items.length>25)return false
 if(!value.items.every(v=>object(v)&&['supplier','po','po_line'].includes(String(v.relation))&&bounded(v.source,256)&&(v.target_id===null||typeof v.target_id==='string'&&uuid.test(v.target_id))&&['suggestion','abstention'].includes(String(v.disposition))&&(v.disposition==='suggestion')===(v.target_id!==null)&&bounded(v.hypothesis)&&['unconfirmed','insufficient_evidence'].includes(String(v.uncertainty))&&Array.isArray(v.references)&&v.references.length<=32&&v.references.every(c=>object(c)&&typeof c.document_id==='string'&&uuid.test(c.document_id)&&typeof c.source_record_id==='string'&&uuid.test(c.source_record_id)&&object(c.location)&&Object.values(c.location).every(x=>x===null||typeof x==='number'&&Number.isSafeInteger(x)||bounded(x,256))&&bounded(c.excerpt,512)&&typeof c.incomplete==='boolean'&&c.content_url===`/api/v1/organizations/${org}/documents/${c.document_id}/content`)))return false
 if((value.next_cursor===null)!==(value.next_url===null))return false
 if(value.next_url!==null){
  if(!bounded(value.next_url)||!bounded(value.next_cursor))return false
  const u=new URL(value.next_url,'http://case.local')
  if(u.origin!=='http://case.local'||u.pathname!==`/api/v1/organizations/${org}/cases/${caseId}/matching-assistance`||u.hash||u.searchParams.get('cursor')!==value.next_cursor||[...u.searchParams.keys()].some(k=>!['limit','cursor'].includes(k)||u.searchParams.getAll(k).length!==1))return false
 }
 return true
}
function sourceLabel({location}:Source){
 const column=typeof location.column==='string'?humanLabel(location.column):null
 const row=location.kind==='csv'&&typeof location.record==='number'?`Row ${location.record}`:null
 const page=location.kind==='pdf'&&typeof location.page==='number'?`Page ${location.page}`:null
 return [row??page,column].filter(Boolean).join(' · ')
}
const disclosureStyle={cursor:'pointer',width:'fit-content',fontWeight:600,color:'primary.main'} as const

export function MatchingAssistance({org,caseId,batchId,analysisId,unauthorized}:{org:string;caseId:string;batchId:string;analysisId:string;unauthorized:()=>void}){
 const [url,setUrl]=useState(`/api/v1/organizations/${org}/cases/${caseId}/matching-assistance`)
 const [page,setPage]=useState<Page|null>(null);const [error,setError]=useState(false)
 const [sourcesOpened,setSourcesOpened]=useState(false)
 const [names,setNames]=useState<Record<string,string>>({})
 const [preview,setPreview]=useState<CsvCitation|null>(null)
 useEffect(()=>{
  if(!sourcesOpened)return
  const controller=new AbortController()
  // References are already authorized. If names are unavailable, keep the document IDs and original links.
  void readDocumentNames(org,batchId,controller.signal,unauthorized).then(result=>{
   if(!controller.signal.aborted)setNames(result)
  }).catch(()=>{})
  return()=>controller.abort()
 },[org,batchId,unauthorized,sourcesOpened])
 useEffect(()=>{
  const controller=new AbortController()
  // eslint-disable-next-line react-hooks/set-state-in-effect -- Discard the previous scoped page before fetching.
  setPage(null);setError(false)
  void fetch(url,{credentials:'same-origin',cache:'no-store',signal:AbortSignal.any([controller.signal,AbortSignal.timeout(15000)])}).then(async r=>{
   controller.signal.throwIfAborted()
   if(r.status===401)unauthorized()
   const v:unknown=await r.json()
   if(!r.ok||!checked(v,org,caseId,analysisId))throw new Error('Invalid matching assistance')
   if(!controller.signal.aborted)setPage(v)
  }).catch(()=>{if(!controller.signal.aborted)setError(true)})
  return()=>controller.abort()
 },[url,org,caseId,analysisId,unauthorized])
 return <Paper data-testid="matching-assistance" variant="outlined" sx={{p:{xs:2,sm:3},my:2,overflowWrap:'anywhere'}}><Stack spacing={2}>
  <Typography id="suggested-matches" component="h2" variant="h2" tabIndex={-1}
   sx={{scrollMarginTop:100,'&:focus-visible':{outline:'2px solid',outlineColor:'primary.main',outlineOffset:4}}}>Suggested matches</Typography>
  {!page&&!error&&<Typography role="status">Loading suggested matches…</Typography>}
  {error&&<Alert severity="warning">Suggested matches could not be loaded. Refresh the case to confirm current results.</Alert>}
  {page&&<>
   {!page.current&&<Alert severity="warning">Historical suggestion. Changed evidence needs a new analysis.</Alert>}
   <Typography variant="body2" color="text.secondary">{states[page.state]}</Typography>
   {page.items.map((item,index)=>{
    const relation=relations[item.relation]
    const citedValues=[...new Set(item.references.filter(ref=>!ref.incomplete&&ref.location.kind==='csv'&&ref.location.column===relation.column&&ref.excerpt.trim()).map(ref=>ref.excerpt))]
    const suggested=item.disposition==='suggestion'
    return <Stack component="article" aria-label={relation.label} spacing={.75} key={item.relation+item.source+index} sx={{border:1,borderColor:'divider',borderRadius:1.5,p:1.5}}>
     <Stack direction="row" sx={{alignItems:'baseline',gap:1,flexWrap:'wrap'}}>
      <Typography component="h3" variant="subtitle2" sx={{fontWeight:700}}>{relation.label}</Typography>
      <Chip size="small" variant="outlined" color={suggested?'warning':'default'} label={suggested?'Unconfirmed':'No match suggested'}/>
     </Stack>
     <Typography variant="body2" color="text.secondary">{suggested
      ? citedValues.length===1?`${relation.evidence}: ${citedValues[0]}`:relation.reason
      : 'Insufficient evidence to recommend a match.'}</Typography>
     {item.references.length>0&&<Box component="details" onToggle={event=>{if(event.currentTarget.open)setSourcesOpened(true)}}>
      <Typography component="summary" variant="body2" sx={disclosureStyle}>View {item.references.length} {item.references.length===1?'source':'sources'}</Typography>
      <Stack component="ul" spacing={1} sx={{m:0,mt:1,pl:0,listStyle:'none'}}>
       {item.references.map((ref,i)=>{
        const filename=names[ref.document_id]??`Document ${ref.document_id.slice(0,8)}`
        const {kind,record,column}=ref.location
        const csv=kind==='csv'
        const citation=csv&&typeof record==='number'&&record>=2&&record<=100000&&typeof column==='string'&&column
         ?{documentId:ref.document_id,filename,record,column,excerpt:ref.excerpt,incomplete:ref.incomplete}:null
        return <Box component="li" key={ref.document_id+ref.source_record_id+i} sx={{p:1.25,bgcolor:'background.default',borderRadius:1}}>
         <Typography variant="body2" sx={{fontWeight:600}}>{filename}</Typography>
         <Typography component="blockquote" variant="body2" sx={{m:0,mt:.5,whiteSpace:'pre-wrap'}}>{ref.excerpt||'Empty source value'}{ref.incomplete?'…':''}</Typography>
         {sourceLabel(ref)&&<Typography variant="caption" color="text.secondary">{sourceLabel(ref)}</Typography>}
         <Stack direction="row" sx={{alignItems:'center',gap:1,flexWrap:'wrap',mt:.5}}>
          {citation&&<Button variant="outlined" size="small" aria-label={`Quick look: ${filename}, row ${record}, ${humanLabel(citation.column)}`} onClick={()=>setPreview(citation)}>Quick look</Button>}
          <Link href={ref.content_url} download variant="caption">{csv?'Download CSV':'Download original'}</Link>
         </Stack>
        </Box>
       })}
      </Stack>
     </Box>}
    </Stack>
   })}
   {page.next_url&&<Button onClick={()=>setUrl(page.next_url!)}>More recommendations</Button>}
   <Box component="details">
    <Typography component="summary" variant="body2" sx={disclosureStyle}>AI usage details</Typography>
    <Typography variant="body2" sx={{mt:1}}>{page.call_count} provider {page.call_count===1?'call':'calls'} recorded</Typography>
    {page.requested_model&&<Typography variant="body2">Requested model: {page.requested_model}</Typography>}
    {page.returned_model&&<Typography variant="body2">Returned model: {page.returned_model}</Typography>}
    {page.failure_code&&<Typography variant="body2">Failure: {humanLabel(page.failure_code)}</Typography>}
   </Box>
  </>}
 </Stack>{preview&&<SourceQuickLook org={org} citation={preview} unauthorized={unauthorized} onClose={()=>setPreview(null)}/>}</Paper>
}
