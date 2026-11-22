import {useEffect,useState} from 'react'
import {Alert,Box,Button,Chip,Link,Paper,Stack,Table,TableBody,TableCell,TableContainer,TableHead,TableRow,Typography} from '@mui/material'
import {object,uuid} from './api'
import {humanLabel} from './checkPresentation'
import {readDocumentNames} from './sourceReads'
import {SourceQuickLook,type CsvCitation} from './SourceQuickLook'

type Source={document_id:string;source_record_id:string;location:Record<string,string|number|null>;excerpt:string;incomplete:boolean;content_url:string}
const relations={
 supplier:{label:'Supplier',column:'supplier_name',reason:'Possible supplier alias.'},
 po:{label:'Purchase order',column:'po_number',reason:'Possible purchase order reference.'},
 po_line:{label:'Purchase order line',column:'po_line_number',reason:'Possible purchase order line match.'},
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

function evidenceTable(items:Advice[]){
 const sources=new Map<string,{documentId:string;record:number|null;url:string;csv:boolean;values:Map<string,Map<string,Source>>}>()
 const fields=new Map<string,string>()
 for(const {references} of items){
  for(const ref of references){
   const {kind,record,column}=ref.location
   const csv=kind==='csv'
   const row=csv&&typeof record==='number'?record:null
   const key=JSON.stringify([ref.document_id,row])
   let source=sources.get(key)
   if(!source){
    source={documentId:ref.document_id,record:row,url:ref.content_url,csv,values:new Map()}
    sources.set(key,source)
   }
   const field=csv&&typeof column==='string'?column:JSON.stringify(Object.entries(ref.location).sort())
   fields.set(field,csv&&typeof column==='string'?humanLabel(column):sourceLabel(ref)||'Cited value')
   const values=source.values.get(field)??new Map<string,Source>()
   values.set(JSON.stringify([ref.excerpt,ref.incomplete]),ref)
   source.values.set(field,values)
  }
 }
 return {sources:[...sources.values()],fields:[...fields]}
}

export function MatchingAssistance({org,caseId,batchId,analysisId,unauthorized}:{org:string;caseId:string;batchId:string;analysisId:string;unauthorized:()=>void}){
 const [url,setUrl]=useState(`/api/v1/organizations/${org}/cases/${caseId}/matching-assistance`)
 const [page,setPage]=useState<Page|null>(null);const [error,setError]=useState(false)
 const [names,setNames]=useState<Record<string,string>>({})
 const [preview,setPreview]=useState<CsvCitation|null>(null)
 const {sources,fields}=evidenceTable(page?.items??[])
 const hasEvidence=sources.length>0
 useEffect(()=>{
  if(!hasEvidence)return
  const controller=new AbortController()
  // References are already authorized. If names are unavailable, keep the document IDs and original links.
  void readDocumentNames(org,batchId,controller.signal,unauthorized).then(result=>{
   if(!controller.signal.aborted)setNames(result)
  }).catch(()=>{})
  return()=>controller.abort()
 },[org,batchId,unauthorized,hasEvidence])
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
      ? citedValues.length===1?`Possible match: ${item.relation==='po_line'?'line ':''}${citedValues[0]}`:relation.reason
      : 'Insufficient evidence to recommend a match.'}</Typography>
    </Stack>
   })}
   {hasEvidence&&<Box>
    <Typography component="h3" variant="subtitle1" sx={{fontWeight:700,mb:1}}>Source evidence</Typography>
    <TableContainer role="region" aria-label="Source evidence comparison" tabIndex={0} sx={{border:1,borderColor:'divider',borderRadius:1.5}}>
     <Table size="small" aria-label="Cited values by source" sx={{minWidth:130+sources.length*150,tableLayout:'fixed'}}>
      <TableHead sx={{bgcolor:'background.default'}}><TableRow>
       <TableCell sx={{width:130}}>Field</TableCell>
       {sources.map(({documentId,record})=><TableCell key={`${documentId}:${record}`} sx={{verticalAlign:'top',overflowWrap:'anywhere'}}>
        <Typography variant="body2" sx={{fontWeight:700}}>{names[documentId]??`Document ${documentId.slice(0,8)}`}</Typography>
        {record!==null&&<Typography variant="caption" color="text.secondary">CSV row {record}</Typography>}
       </TableCell>)}
      </TableRow></TableHead>
      <TableBody>
       {fields.map(([field,label])=><TableRow key={field}>
        <TableCell component="th" scope="row">{label}</TableCell>
        {sources.map(source=>{
         const values=source.values.get(field)
         return <TableCell key={`${source.documentId}:${source.record}`} sx={{verticalAlign:'top',whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>
          {values?[...values.values()].map((ref,i)=><Box key={i}>{ref.excerpt||'Empty'}{ref.incomplete?'…':''}</Box>):<Box component="span" aria-label="Not cited" sx={{color:'text.secondary'}}>—</Box>}
         </TableCell>
        })}
       </TableRow>)}
       <TableRow>
        <TableCell component="th" scope="row">Source actions</TableCell>
        {sources.map(({documentId,record,url,csv,values})=>{
         const filename=names[documentId]??`Document ${documentId.slice(0,8)}`
         const cited=[...values.values()].flatMap(group=>[...group.values()].flatMap(ref=>
          typeof ref.location.column==='string'&&ref.location.column?[{column:ref.location.column,excerpt:ref.excerpt,incomplete:ref.incomplete}]:[]))
         const citation=csv&&record!==null&&record>=2&&record<=100000&&cited.length>0?{documentId,filename,record,fields:cited}:null
         return <TableCell key={`${documentId}:${record}`} sx={{verticalAlign:'top'}}>
          <Stack spacing={.5} sx={{alignItems:'flex-start'}}>
           {citation&&<Button variant="outlined" size="small" aria-label={`Quick look: ${filename}, row ${record}`} onClick={()=>setPreview(citation)}>Quick look</Button>}
           <Link href={url} download variant="caption">{csv?'Download CSV':'Download original'}</Link>
          </Stack>
         </TableCell>
        })}
       </TableRow>
      </TableBody>
     </Table>
    </TableContainer>
    <Typography variant="caption" color="text.secondary">— means this field was not cited from that source.</Typography>
   </Box>}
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
