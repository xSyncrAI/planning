import {TechnicalExplanation} from './TechnicalExplanation'
import {surfaces} from '../theme/theme'
import {useEffect,useRef,useState,type ReactNode} from 'react'
import {Accordion,AccordionDetails,AccordionSummary,Alert,Box,Button,Paper,Stack,Typography} from '@mui/material'
import ExpandMore from '@mui/icons-material/ExpandMore'
import {Link} from 'react-router'
import type {CaseDetail} from './api'
import {checkField,checkTitle,checkSummary} from './checkPresentation'
import {CheckCard} from './CheckCard'
import {headerFields,lineFields} from './correctionWrites'
import {usePaginationFocus} from './paginationFocus'
import {savedReadingIntent,saveCheckIntent,registerReviewCapture,restoreReviewPosition,type CheckIntent} from './reviewRecovery'
import {parseOutcomes,type OutcomePage} from './outcomeReads'

export function Analysis({org,caseId,analysisId,batchId,currency,invoice,canCorrect,suggestedMatches,unauthorized,initiallyExpanded=false}:{org:string;caseId:string;analysisId:string;batchId:string;currency?:string|null;invoice?:CaseDetail;canCorrect?:boolean;suggestedMatches?:ReactNode;initiallyExpanded?:boolean;unauthorized:()=>void}){
 const [saved]=useState(()=>savedReadingIntent(caseId)?.checks)
 const recovered=saved?.analysisId===analysisId?saved:undefined
 const intent=useRef<CheckIntent|null>(null)
 const prefix=`/api/v1/organizations/${org}/cases/${caseId}`
 const [page,setPage]=useState<OutcomePage|null>(null)
 const [first,setFirst]=useState<OutcomePage|null>(null)
 const [url,setUrl]=useState(recovered?.url??prefix+'/check-outcomes')
 const [trail,setTrail]=useState<string[]>(recovered?.trail??[])
 const [error,setError]=useState(false)
 const [busy,setBusy]=useState(false)
 const [expanded,setExpanded]=useState(recovered?.expanded??(!invoice||initiallyExpanded))
 const [refresh,setRefresh]=useState(0)
 const pagination=usePaginationFocus()
 const warningFocus=usePaginationFocus()
 useEffect(()=>registerReviewCapture(()=>{if(intent.current)saveCheckIntent(caseId,intent.current)}),[caseId])
 useEffect(()=>{intent.current={analysisId,url,trail,expanded};saveCheckIntent(caseId,intent.current)},[analysisId,url,trail,expanded])
 const focusCheck=useRef<string|null>(null)
 useEffect(()=>{
  if(expanded&&page&&focusCheck.current){const card=document.getElementById(`check-${focusCheck.current}`);if(card){card.focus();focusCheck.current=null}}
 },[expanded,page])
 useEffect(()=>{
  const controller=new AbortController()
  // eslint-disable-next-line react-hooks/set-state-in-effect -- Scoped observations are discarded while a replacement loads.
  setPage(null);setError(false);setBusy(true)
  void fetch(url,{credentials:'same-origin',cache:'no-store',signal:AbortSignal.any([controller.signal,AbortSignal.timeout(15000)])}).then(async r=>{
   controller.signal.throwIfAborted()
   if(r.status===401)unauthorized()
   if(!r.ok)throw new Error('Outcome unavailable')
   const loaded=parseOutcomes(await r.json(),org,caseId,analysisId,invoice)
   controller.signal.throwIfAborted()
   if(url===prefix+'/check-outcomes')setFirst(loaded)
   else if(first&&(loaded.resolution_observation!==first.resolution_observation||loaded.case_version!==first.case_version||loaded.current!==first.current))throw new Error('Changed observation')
   setPage(loaded);pagination.complete();warningFocus.cancel();if(recovered)restoreReviewPosition()
  }).catch(()=>{if(!controller.signal.aborted){setFirst(null);setPage(null);setError(true);pagination.cancel();warningFocus.complete()}}).finally(()=>{if(!controller.signal.aborted)setBusy(false)})
  return()=>controller.abort()
 // first is the pinned initial observation; replacing a page must not refetch it.
 // eslint-disable-next-line react-hooks/exhaustive-deps
 },[url,org,caseId,analysisId,invoice?.input_revision,invoice?.version,prefix,unauthorized,pagination,warningFocus,refresh])
 function denied(status:number){setPage(null);setFirst(null);setError(true);if(status===401)unauthorized()}
 const closed=invoice?.status==='rejected'||invoice?.status==='human_resolved'
 const priority=first?.current&&!closed?first.items.find(f=>f.display_state==='review_needed'||f.display_state==='not_evaluated'):undefined
 const explained=first?.items.find(f=>typeof f.sentence==='string'&&f.sentence.trim().length>0)
 const correctionField=priority&&checkField(priority)
 const showCorrection=canCorrect&&correctionField&&(Object.hasOwn(headerFields,correctionField)||Object.hasOwn(lineFields,correctionField))
 const summary=page?.coverage_available?`${page.totals.passed} of ${page.totals.applicable} reported checks passed`:null
 function openPriority(){focusCheck.current=priority?.id??null;setExpanded(true);if(trail.length){setUrl(prefix+'/check-outcomes');setTrail([])}else if(expanded){document.getElementById(`check-${priority?.id}`)?.focus();focusCheck.current=null}}
 const details=<Stack spacing={1.5}>
  <Typography id="reconciliation-checks" component={invoice?'h3':'h2'} variant="subtitle1" ref={pagination.target} tabIndex={-1} sx={{fontWeight:600,scrollMarginTop:100,'&:focus-visible':{outline:'2px solid',outlineColor:'primary.main',outlineOffset:4}}}>{invoice?'Check results':'Reconciliation checks'}</Typography>
  {busy&&<Typography role="status">Loading reconciliation checks…</Typography>}
  {error&&<Alert severity="warning"><Typography component="h3" ref={warningFocus.target} tabIndex={-1}>Checks unavailable</Typography>The accepted check results could not be loaded. Refresh the case to confirm current results.<Button onClick={()=>{setUrl(prefix+'/check-outcomes');setTrail([]);setRefresh(n=>n+1)}}>Refresh checks</Button></Alert>}
  {page&&!page.current&&<Alert severity="warning">Historical analysis. Changed inputs need a new analysis before closure. These comparisons and totals belong to the historical result.</Alert>}
  {page&&<Stack spacing={.5}>
   <Typography component="p" variant="subtitle1" sx={{fontWeight:700}}>{page.coverage_available?(page.totals.applicable==='0'?'No applicable reported checks':summary):page.coverage_reason==='no_reported_checks'?'No reported checks are available':'Reported-check totals unavailable'}</Typography>
   {page.coverage_available&&<Typography variant="body2">{page.totals.review_needed} need review · {page.totals.not_evaluated} not evaluated · {page.totals.human_resolved} human-resolved · {page.totals.not_applicable} not applicable (excluded)</Typography>}
   <Typography variant="body2" color="text.secondary">Counts cover reported checks across this case, not every possible rule. Human resolutions do not count as deterministic passes. Comparisons retain accepted values; missing information is not zero.</Typography>
  </Stack>}
  {page?.items.map(f=><CheckCard compact={initiallyExpanded} key={f.id} finding={f} currency={page.current?currency:undefined} onDenied={denied} duplicateContext={page.current&&invoice?{invoice,unauthorized}:undefined}/>)}
  {page?.next_url&&<Typography variant="body2">More reported checks are available. Totals cover the complete reported cohort.</Typography>}
  {trail.length>0&&<Typography variant="body2">Page {trail.length+1} of the checks. Earlier pages may contain items needing attention; a passing page does not clear the case.</Typography>}
  <Stack direction="row" sx={{gap:1,flexWrap:'wrap'}}>{trail.length>0&&<Button id="case-checks-previous" onClick={event=>{pagination.start(event.currentTarget);warningFocus.start(event.currentTarget);setUrl(trail.at(-1)!);setTrail(trail.slice(0,-1))}}>Previous checks</Button>}{page?.next_url&&<Button id="case-checks-more" onClick={event=>{pagination.start(event.currentTarget);warningFocus.start(event.currentTarget);setTrail([...trail,url]);setUrl(page.next_url!)}}>More checks</Button>}<Button component={Link} to={`/batches/${batchId}`}>View source evidence</Button></Stack>
  <Typography variant="body2" color="text.secondary">Reconciliation clearance does not authorize payment.</Typography>
 </Stack>
 if(!invoice)return <Paper variant="outlined" sx={{p:{xs:2,sm:3},my:2,bgcolor:surfaces.explanation,color:surfaces.explanationText,overflowWrap:'anywhere'}}>{details}</Paper>
 return <>
  <Paper component="section" aria-label="Review next" variant="outlined" sx={{p:{xs:2,sm:3},my:2,bgcolor:surfaces.explanation,color:surfaces.explanationText,overflowWrap:'anywhere'}}><Stack spacing={1.25}>
   <Typography component="h2" variant="h2">Evidence-backed explanation</Typography>
   {first&&!first.current&&<Typography variant="caption">Historical accepted explanation</Typography>}
   {explained?<><Typography variant="body2">{checkSummary(explained)}</Typography><Box component="details"><Typography component="summary" variant="caption">Recorded explanation and provenance</Typography><TechnicalExplanation finding={explained} onDenied={denied}/></Box></>:<Typography variant="body2">{busy?'Loading accepted explanation…':'An accepted explanation is unavailable on this bounded page. Inspect the reported checks and sources.'}</Typography>}
   <Button onClick={()=>{const heading=document.getElementById('case-source-heading');heading?.focus();heading?.scrollIntoView({block:'start'})}}>Inspect source evidence</Button>
   {priority?<Button onClick={openPriority} sx={{alignSelf:'flex-start',textAlign:'left'}}>Inspect {checkTitle(priority)}</Button>:<Typography color="text.secondary">{closed?'The review decision is recorded in Case history.':error?'Refresh the case to recover its check results.':!first?'Loading the recorded results…':!first.current?'The current inputs need a new reconciliation run.':!first.coverage_available?'Reported-check coverage is unavailable.':'No reported checks need attention.'}</Typography>}
   {showCorrection&&<Button variant="outlined" sx={{alignSelf:'flex-start'}} onClick={()=>{const heading=document.getElementById('correct-invoice-fields');heading?.focus({preventScroll:true});heading?.scrollIntoView({block:'start'})}}>Review correction options</Button>}
  </Stack></Paper>
  {suggestedMatches}
  <Accordion expanded={expanded} onChange={(_,value)=>setExpanded(value)} variant="outlined" disableGutters slots={{heading:'h2'}} sx={{my:2,bgcolor:surfaces.explanation,color:surfaces.explanationText,overflowWrap:'anywhere'}}>
   <AccordionSummary aria-label="Reconciliation checks" expandIcon={<ExpandMore/>}><Stack><Typography component="span" variant="subtitle1" sx={{fontWeight:600}}>Reconciliation checks</Typography><Typography variant="caption" color="text.secondary">{page?(page.current?'':'Historical · ')+(summary??'Reported-check totals unavailable'):busy?'Loading reported checks…':'Results unavailable'}</Typography></Stack></AccordionSummary>
   <AccordionDetails>{details}</AccordionDetails>
  </Accordion>
 </>
}
