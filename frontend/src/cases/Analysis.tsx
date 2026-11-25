import { surfaces } from '../theme/theme'
import {useEffect,useState,type ReactNode} from 'react'
import {Accordion,AccordionDetails,AccordionSummary,Alert,Button,Paper,Stack,Typography} from '@mui/material'
import ExpandMore from '@mui/icons-material/ExpandMore'
import {Link} from 'react-router'
import {object,uuid,type CaseDetail} from './api'
import {checkField,sortFindings,type Finding} from './checkPresentation'
import {CheckCard} from './CheckCard'
import {headerFields,lineFields} from './correctionWrites'
import {usePaginationFocus} from './paginationFocus'

type Page={analysis_id:string|null;current:boolean;items:Finding[];next_url:string|null}
export function Analysis({org,caseId,analysisId,batchId,currency,invoice,canCorrect,suggestedMatches,unauthorized}:{org:string;caseId:string;analysisId:string;batchId:string;currency?:string|null;invoice?:CaseDetail;canCorrect?:boolean;suggestedMatches?:ReactNode;unauthorized:()=>void}){
 const [page,setPage]=useState<Page|null>(null);const [error,setError]=useState(false);const [busy,setBusy]=useState(false)
 const [firstPage,setFirstPage]=useState<Page|null>(null)
 const [url,setUrl]=useState(`/api/v1/organizations/${org}/cases/${caseId}/explanation`)
 const [trail,setTrail]=useState<string[]>([])
 const prefix=`/api/v1/organizations/${org}/cases/${caseId}`
 const pagination=usePaginationFocus()
 useEffect(()=>{
  const controller=new AbortController()
  // eslint-disable-next-line react-hooks/set-state-in-effect -- A new scoped page discards the prior response.
  setPage(null);setError(false);setBusy(true)
  void fetch(url,{credentials:'same-origin',cache:'no-store',signal:AbortSignal.any([controller.signal,AbortSignal.timeout(15000)])}).then(async r=>{
   controller.signal.throwIfAborted()
   if(r.status===401)unauthorized()
   const v:unknown=await r.json()
   if(!r.ok||!object(v)||v.organization_id!==org||v.case_id!==caseId||v.analysis_id!==analysisId||typeof v.current!=='boolean'||!Array.isArray(v.items)||v.items.length>100||new Set(v.items.map(f=>object(f)?f.id:null)).size!==v.items.length||!v.items.every(f=>object(f)&&typeof f.id==='string'&&uuid.test(f.id)&&typeof f.sentence==='string'&&[...f.sentence].length<=4096&&typeof f.incomplete==='boolean'&&f.sentence_url===`${prefix}/values/explanations/${f.id}`&&typeof f.check_type==='string'&&f.check_type.length<=4096&&(f.scope===undefined||['invoice','line','field','reference','po_line'].includes(f.scope as string))&&(f.issue_category===undefined||f.issue_category===null||['business','input','unsupported','processing'].includes(f.issue_category as string))&&['pass','fail','unable_to_evaluate'].includes(f.result as string)&&object(f.compared)&&Object.values(f.compared).every(x=>x===null||typeof x==='string'&&x.length<=4096))||!(v.next_url===null||typeof v.next_url==='string'&&validExplanationNext(v.next_url,prefix)))throw new Error('Invalid analysis')
   const loaded=v as unknown as Page
   if(!controller.signal.aborted){
    if(url===prefix+'/explanation')setFirstPage(loaded)
    else if(!loaded.current)setFirstPage(null)
    setPage(loaded);pagination.complete()
   }
  }).catch(()=>{if(!controller.signal.aborted){pagination.cancel();setFirstPage(null);setError(true)}}).finally(()=>{if(!controller.signal.aborted)setBusy(false)})
  return()=>controller.abort()
 },[url,org,caseId,analysisId,prefix,unauthorized,pagination])
 function denied(status:number){setPage(null);setFirstPage(null);setError(true);if(status===401)unauthorized()}
 const attention=sortFindings(page?.items.filter(f=>f.result!=='pass')??[])
 const firstAttention=sortFindings(firstPage?.items.filter(f=>f.result!=='pass')??[])
 const closed=invoice?.status==='rejected'||invoice?.status==='human_resolved'
 const priority=invoice&&firstPage?.current&&!closed
  ? firstAttention.find(f=>f.result==='fail'&&f.check_type==='duplicate_detection')
   ??firstAttention.find(f=>f.result==='fail'&&f.check_type==='input_validation')
   ??firstAttention.find(f=>f.result==='fail')
   ??firstAttention.find(f=>f.check_type==='supplier_identity'||f.check_type==='po_link')
   ??firstAttention[0]
  :undefined
 const correctionField=priority&&checkField(priority)
 const showCorrection=canCorrect&&correctionField&&(Object.hasOwn(headerFields,correctionField)||Object.hasOwn(lineFields,correctionField))
 const remaining=attention.filter(f=>f.id!==priority?.id)
 const duplicateContext=page?.current&&invoice?{invoice,unauthorized}:undefined
 const details=<Stack spacing={2}>
  <Typography id="reconciliation-checks" component={invoice?'h3':'h2'} variant={invoice?'subtitle1':'h2'} ref={pagination.target} tabIndex={-1} sx={{scrollMarginTop:100,'&:focus-visible':{outline:'2px solid',outlineColor:'primary.main',outlineOffset:4}}}>{invoice?'Check results':'Reconciliation checks'}</Typography>
  <Typography variant="body2" color="text.secondary">Comparisons retain the values from the accepted analysis. Missing information is not treated as zero.</Typography>
  {busy&&<Typography role="status">Loading reconciliation checks…</Typography>}
  {error&&<Alert severity="warning">The accepted explanation could not be loaded. Refresh the case to confirm current results.</Alert>}
  {page&&!page.current&&<Alert severity="warning">Historical analysis. Changed inputs need a new analysis before closure. These comparisons belong to the historical result.</Alert>}
  {page?.next_url&&<Alert severity="info">These checks are one page of the accepted analysis. More checks may need attention.</Alert>}
  {remaining.length>0&&<Typography component="h3" variant="subtitle1" sx={{fontWeight:600,fontSize:18}}>{priority?'Other checks needing attention':'Needs attention'}</Typography>}
  {remaining.map(f=><CheckCard key={f.id} finding={f} currency={page?.current?currency:undefined} onDenied={denied} duplicateContext={duplicateContext}/>)}
  {trail.length>0&&<Typography variant="body2">Page {trail.length+1} of the checks. Earlier pages may contain items needing attention; a passing page does not clear the case.</Typography>}
  {page&&page.items.length>0&&page.items.every(f=>f.result==='pass')&&<Typography>No checks on this page require attention.</Typography>}
  {page&&page.items.some(f=>f.result==='pass')&&<Accordion key={url} disableGutters slotProps={{transition:{unmountOnExit:true}}}>
   <AccordionSummary expandIcon={<ExpandMore/>}><Typography component="span" variant="subtitle1" sx={{fontWeight:600,fontSize:16}}>Passed checks ({page.items.filter(f=>f.result==='pass').length} on this page)</Typography></AccordionSummary>
   <AccordionDetails><Stack spacing={2}>{sortFindings(page.items.filter(f=>f.result==='pass')).map(f=><CheckCard key={f.id} finding={f} currency={page?.current?currency:undefined} onDenied={denied}/>)}</Stack></AccordionDetails>
  </Accordion>}
  {page&&!page.items.length&&<Typography>No grounded explanations are available for this accepted analysis.</Typography>}
  <Stack direction="row" sx={{gap:1,flexWrap:'wrap'}}>{trail.length>0&&<Button onClick={event=>{pagination.start(event.currentTarget);setUrl(trail.at(-1)!);setTrail(trail.slice(0,-1))}}>Previous checks</Button>}{page?.next_url&&<Button onClick={event=>{pagination.start(event.currentTarget);setTrail([...trail,url]);setUrl(page.next_url!)}}>More checks</Button>}<Button component={Link} to={`/batches/${batchId}`}>View source evidence</Button></Stack>
  <Typography variant="body2" color="text.secondary">Reconciliation clearance does not authorize payment.</Typography>
 </Stack>
 if(!invoice)return <Paper variant="outlined" sx={{p:{xs:2,sm:3},my:2,bgcolor:surfaces.explanation,color:surfaces.explanationText,overflowWrap:'anywhere'}}>{details}</Paper>
 return <>
  <Paper component="section" aria-label="Review next" variant="outlined" sx={{p:{xs:2,sm:3},my:2,bgcolor:surfaces.explanation,color:surfaces.explanationText,overflowWrap:'anywhere'}}>
   <Stack spacing={1.25}>
    <Typography component="h2" variant="h2">Review next</Typography>
    {priority?<CheckCard key={priority.id} finding={priority} currency={currency} onDenied={denied} duplicateContext={{invoice,unauthorized}}/>
     :<Typography color="text.secondary">{closed?'The review decision is recorded in Case history.'
      : error?'Refresh the case to recover its check results.'
      : !page&&!firstPage?'Loading the recorded results…'
      : !firstPage?.current?'The current inputs need a new reconciliation run.'
      : !firstPage.items.length||firstPage.next_url?'Open Reconciliation checks for the available results.'
      : 'No checks need attention.'}</Typography>}
    {showCorrection&&<Button variant="outlined" sx={{alignSelf:'flex-start'}} onClick={()=>{
     const heading=document.getElementById('correct-invoice-fields')
     heading?.focus({preventScroll:true})
     heading?.scrollIntoView({block:'start'})
    }}>Review correction options</Button>}
   </Stack>
  </Paper>
  {suggestedMatches}
  <Accordion variant="outlined" disableGutters slots={{heading:'h2'}} sx={{my:2,bgcolor:surfaces.explanation,color:surfaces.explanationText,overflowWrap:'anywhere'}}>
   <AccordionSummary aria-label="Reconciliation checks" expandIcon={<ExpandMore/>}>
    <Stack>
     <Typography component="span" variant="subtitle1" sx={{fontWeight:600}}>Reconciliation checks</Typography>
     {priority&&firstAttention.length>1&&<Typography variant="caption" color="text.secondary">
      {firstAttention.length-1} more {firstAttention.length===2?'check needs':'checks need'} attention{firstPage?.next_url?' on the first page':''}
     </Typography>}
    </Stack>
   </AccordionSummary>
   <AccordionDetails>{details}</AccordionDetails>
  </Accordion>
 </>
}

function validExplanationNext(value:string,prefix:string) {
 if(!value.startsWith(prefix+'/explanation?')||value.length>4096)return false
 const u=new URL(value,'http://case.local')
 return u.pathname===prefix+'/explanation'&&!u.hash&&!!u.searchParams.get('cursor')&&[...u.searchParams.keys()].every(k=>['cursor','limit'].includes(k)&&u.searchParams.getAll(k).length===1)
}
