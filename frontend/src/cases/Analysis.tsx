import {surfaces} from '../theme/theme'
import {useEffect,useRef,useState,type ReactNode} from 'react'
import {Accordion,AccordionDetails,AccordionSummary,Alert,Box,Button,Paper,Stack,Typography} from '@mui/material'
import ExpandMore from '@mui/icons-material/ExpandMore'
import {Link} from 'react-router'
import type {CaseDetail} from './api'
import {checkField,checkTitle,checkSummary,comparisonRows,type Finding} from './checkPresentation'
import {CheckCard} from './CheckCard'
import {headerFields,lineFields} from './correctionWrites'
import {usePaginationFocus} from './paginationFocus'
import {savedReadingIntent,saveCheckIntent,registerReviewCapture,restoreReviewPosition,type CheckIntent} from './reviewRecovery'
import {parseOutcomes,type OutcomePage} from './outcomeReads'

function offersInvoiceCorrection(finding: Finding) {
 if (finding.result !== 'fail') return false
 if (finding.check_type === 'input_validation' && finding.scope === 'field') {
  const field = checkField(finding)
  // Field outcomes can identify the editable field without a persisted line ID.
  return field !== null && (Object.hasOwn(headerFields, field) || Object.hasOwn(lineFields, field))
 }
 if (finding.scope === 'invoice') return finding.check_type === 'invoice_total_arithmetic'
 return finding.scope === 'line' && !!finding.line_id &&
  (finding.check_type === 'unit_price_vs_po' || finding.check_type === 'line_arithmetic')
}
const moneyComparisons = new Set(['invoice_price', 'po_price', 'price_variance', 'stated_total', 'expected_total', 'stated_line_amount', 'expected_line_amount'])

function jumpToSection(id: string) {
 const heading = document.getElementById(id)
 heading?.focus({preventScroll:true})
 heading?.scrollIntoView({block:'start'})
}

export function Analysis({org,caseId,analysisId,batchId,currency,invoice,canCorrect,suggestedMatches,unauthorized,initiallyExpanded=false}:{org:string;caseId:string;analysisId:string;batchId:string;currency?:string|null;invoice?:CaseDetail;canCorrect?:boolean;suggestedMatches?:ReactNode;initiallyExpanded?:boolean;unauthorized:()=>void}){
 const [saved]=useState(()=>savedReadingIntent(caseId)?.checks)
 const recovered=saved?.analysisId===analysisId?saved:undefined
 const intent=useRef<CheckIntent|null>(null)
 const prefix=`/api/v1/organizations/${org}/cases/${caseId}`
 const [page,setPage]=useState<OutcomePage|null>(null)
 const [first,setFirst]=useState<OutcomePage|null>(null)
 const firstUrl=prefix+'/check-outcomes'
 const [url,setUrl]=useState(recovered?.url??firstUrl)
 const [trail,setTrail]=useState<string[]>(recovered?.trail??[])
 const [error,setError]=useState(false)
 const [busy,setBusy]=useState(false)
 const [expanded,setExpanded]=useState(recovered?.expanded??(!invoice||initiallyExpanded))
 const [refresh,setRefresh]=useState(0)
 const pagination=usePaginationFocus()
 const warningFocus=usePaginationFocus()
 useEffect(()=>registerReviewCapture(()=>{if(intent.current)saveCheckIntent(caseId,intent.current)}),[caseId])
 useEffect(()=>{intent.current={analysisId,url,trail,expanded};saveCheckIntent(caseId,intent.current)},[caseId,analysisId,url,trail,expanded])
 const focusCheck=useRef<string|null>(null)
 useEffect(()=>{
  if(expanded&&page&&focusCheck.current){const card=document.getElementById(`check-${focusCheck.current}`);if(card){card.focus();focusCheck.current=null}}
 },[expanded,page])
 useEffect(()=>{
  const controller=new AbortController()
  // eslint-disable-next-line react-hooks/set-state-in-effect -- Scoped observations are discarded while a replacement loads.
  setPage(null);setError(false);setBusy(true)
  async function read(target:string){
   const response=await fetch(target,{credentials:'same-origin',cache:'no-store',signal:AbortSignal.any([controller.signal,AbortSignal.timeout(15000)])})
   controller.signal.throwIfAborted()
   if(response.status===401)unauthorized()
   if(!response.ok)throw new Error('Outcome unavailable')
   return parseOutcomes(await response.json(),org,caseId,analysisId,invoice)
  }
  void Promise.all([read(url),url===firstUrl?null:first??read(firstUrl)]).then(([loaded,initial])=>{
   controller.signal.throwIfAborted()
   if(initial&&(loaded.resolution_observation!==initial.resolution_observation||loaded.case_version!==initial.case_version||loaded.current!==initial.current))throw new Error('Changed observation')
   setFirst(initial??loaded)
   setPage(loaded);pagination.complete();warningFocus.cancel();if(recovered)restoreReviewPosition()
  }).catch(()=>{if(!controller.signal.aborted){setFirst(null);setPage(null);setError(true);pagination.cancel();warningFocus.complete()}}).finally(()=>{if(!controller.signal.aborted)setBusy(false)})
  return()=>controller.abort()
 // first is the pinned initial observation; replacing a page must not refetch it.
 // eslint-disable-next-line react-hooks/exhaustive-deps
 },[url,org,caseId,analysisId,invoice?.input_revision,invoice?.version,firstUrl,unauthorized,pagination,warningFocus,refresh])
 function denied(status:number){setPage(null);setFirst(null);setError(true);if(status===401)unauthorized()}
 const closed=invoice?.status==='rejected'||invoice?.status==='human_resolved'
 const issues=first?.current&&!closed?first.items.filter(f=>f.display_state==='review_needed'||f.display_state==='not_evaluated'):[]
 const issueCount=first?.current&&!closed&&first.coverage_available
  ? BigInt(first.totals.review_needed!)+BigInt(first.totals.not_evaluated!)
  : null
 const summary=page?.coverage_available?`${page.totals.passed} of ${page.totals.applicable} reported checks passed`:null
 function inspectCheck(finding:Finding){
  const card=expanded&&!trail.length?document.getElementById(`check-${finding.id}`):null
  if(card){card.focus();return}
  focusCheck.current=finding.id
  setExpanded(true)
  if(trail.length){setUrl(prefix+'/check-outcomes');setTrail([])}
 }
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
  {page?.items.map(f=><CheckCard key={f.id} finding={f} currency={page.current?currency:undefined} onDenied={denied} duplicateContext={page.current&&invoice?{invoice,unauthorized}:undefined}/>)}
  {page?.next_url&&<Typography variant="body2">More reported checks are available. Totals cover the complete reported cohort.</Typography>}
  {trail.length>0&&<Typography variant="body2">Page {trail.length+1} of the checks. Earlier pages may contain items needing attention; a passing page does not clear the case.</Typography>}
  <Stack direction="row" sx={{gap:1,flexWrap:'wrap'}}>{trail.length>0&&<Button id="case-checks-previous" onClick={event=>{pagination.start(event.currentTarget);warningFocus.start(event.currentTarget);setUrl(trail.at(-1)!);setTrail(trail.slice(0,-1))}}>Previous checks</Button>}{page?.next_url&&<Button id="case-checks-more" onClick={event=>{pagination.start(event.currentTarget);warningFocus.start(event.currentTarget);setTrail([...trail,url]);setUrl(page.next_url!)}}>More checks</Button>}<Button component={Link} to={`/batches/${batchId}`}>View source evidence</Button></Stack>
  <Typography variant="body2" color="text.secondary">Reconciliation clearance does not authorize payment.</Typography>
 </Stack>
 if(!invoice)return <Paper variant="outlined" sx={{p:{xs:2,sm:3},my:2,bgcolor:surfaces.explanation,color:surfaces.explanationText,overflowWrap:'anywhere'}}>{details}</Paper>
 return <>
  <Paper component="section" aria-label="Review next" variant="outlined" sx={{p:{xs:2,sm:3},my:2,bgcolor:surfaces.explanation,color:surfaces.explanationText,overflowWrap:'anywhere'}}><Stack spacing={1.25}>
   <Typography component="h2" variant="h2">Review next</Typography>
   {issues.length>0?<Stack spacing={1.5}>
    {issueCount!==null&&<Typography variant="body2">{issueCount.toString()} {issueCount===1n?'check needs attention':'checks need attention'}</Typography>}
    {issues.slice(0,3).map(finding=><Box component="article" key={finding.id} sx={{p:1.5,border:1,borderColor:'divider',borderRadius:2,bgcolor:'background.paper'}}>
     <Typography component="h3" variant="subtitle1" sx={{fontWeight:600}}>{checkTitle(finding)}</Typography>
     <Typography variant="body2">{checkSummary(finding)}</Typography>
     {comparisonRows(finding).slice(0,4).map(row=><Typography component="div" variant="body2" key={row.key}>{row.label}: {row.value}{currency&&row.value!=='Not available'&&moneyComparisons.has(row.key)?` ${currency}`:''}</Typography>)}
     <Stack direction="row" sx={{gap:1,flexWrap:'wrap',mt:.5}}>
      <Button onClick={()=>inspectCheck(finding)}>Inspect {checkTitle(finding)}</Button>
      <Button onClick={()=>jumpToSection('case-source-heading')}>View source evidence</Button>
      {canCorrect&&offersInvoiceCorrection(finding)&&<Button onClick={()=>jumpToSection('correct-invoice-fields')}>Review correction options</Button>}
     </Stack>
    </Box>)}
    {issueCount!==null&&issueCount>3n&&<Typography variant="body2">Open Reconciliation checks to see the rest.</Typography>}
    {canCorrect&&<Button sx={{alignSelf:'flex-start'}} onClick={()=>jumpToSection('case-decisions-heading')}>Go to case decisions</Button>}
   </Stack>:<Typography color="text.secondary">{closed?'See Case history for the recorded decision.':error?'Refresh the case to load its checks.':!first?'Loading reconciliation results…':!first.current?'Rerun analysis to check the current invoice values.':!first.coverage_available?'Check totals are unavailable.':issueCount&&issueCount>0n?'Open Reconciliation checks to see the issues.':'No reported checks need attention.'}</Typography>}
  </Stack></Paper>
  {suggestedMatches}
  <Accordion expanded={expanded} onChange={(_,value)=>setExpanded(value)} variant="outlined" disableGutters slots={{heading:'h2'}} sx={{my:2,bgcolor:surfaces.explanation,color:surfaces.explanationText,overflowWrap:'anywhere'}}>
   <AccordionSummary aria-label="Reconciliation checks" expandIcon={<ExpandMore/>}><Stack><Typography component="span" variant="subtitle1" sx={{fontWeight:600}}>Reconciliation checks</Typography><Typography variant="caption" color="text.secondary">{page?(page.current?'':'Historical · ')+(summary??'Reported-check totals unavailable'):busy?'Loading reported checks…':'Results unavailable'}</Typography></Stack></AccordionSummary>
   <AccordionDetails>{details}</AccordionDetails>
  </Accordion>
 </>
}
