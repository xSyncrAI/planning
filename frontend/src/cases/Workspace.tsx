import {CaseComparison} from './CaseComparison'
import {ReviewContext} from './ReviewContext'
import {resultText} from './queueResult'
import SearchOutlined from '@mui/icons-material/SearchOutlined'
import {InputAdornment,Avatar} from '@mui/material'
import './queue.css'
import {QueueCards} from './QueueCards'
import MailOutline from '@mui/icons-material/MailOutlineOutlined'
import ErrorOutline from '@mui/icons-material/ErrorOutlineOutlined'
import { surfaces } from '../theme/theme'
import {Analysis} from './Analysis'
import {PdfExtraction} from './PdfExtraction'
import {CaseSources} from './CaseSources'
import {CaseHistory} from './CaseHistory'
import {CaseRunHistory} from './CaseRunHistory'
import {restoreReviewPosition,clearReviewRecovery} from './reviewRecovery'
import {CaseCorrection} from './CaseCorrection'
import {CaseRelationships} from './CaseRelationships'
import {CaseRerun} from './CaseRerun'
import {CaseDecisions} from './CaseDecisions'
import type {Receipt as CorrectionReceipt} from './historyReads'
import {usePaginationFocus} from './paginationFocus'
import {MatchingAssistance} from './MatchingAssistance'
import {useCallback,useEffect,useMemo,useRef,useState} from 'react'
import {Alert,Box,Button,Chip,Divider,LinearProgress,MenuItem,Paper,Stack,TextField,Typography} from '@mui/material'
import ArrowDownwardOutlined from '@mui/icons-material/ArrowDownwardOutlined'
import {DataGrid,useGridApiRef,type GridColDef} from '@mui/x-data-grid'
import {Link,useLocation,useNavigate,useParams} from 'react-router'
import {useAppSelector} from '../session/store'
import {useSessionRuntime} from '../session/context'
import {CaseError,createCaseClient,object,labels,types,type CaseRow,type CaseDetail,type CasePage} from './api'
import {context,defaultQuery,parseQuery,type QueueContext} from './query'
const human=(s:string|null)=>s ? labels[s]??s.replaceAll('_',' ') : 'Not analyzed'
const amount=(value:string|null,currency:string|null)=>value===null?'Unknown amount':`${value} ${currency??'Unknown currency'}`
function States({row}:{row:CaseRow}) {return <Stack spacing={.5}><Chip className={row.status==='awaiting_review'?'queue-review-badge':row.status==='awaiting_information'?'queue-waiting-badge':undefined} icon={row.status==='awaiting_information'?<MailOutline/>:row.status==='awaiting_review'?<ErrorOutline/>:undefined} size="small" label={labels[row.status]} sx={{alignSelf:'flex-start',fontSize:10}}/><Box component="details" className="row-state-details"><summary>Analysis details</summary><Typography variant="caption">Processing: {human(row.state.processing)}</Typography><Typography variant="caption" component="div">Analysis: {row.state.analysis_freshness??'Not analyzed'}</Typography>{row.state.analysis_freshness==='stale'&&row.state.last_accepted_outcome&&<Typography variant="caption">Historical: {human(row.state.last_accepted_outcome)}</Typography>}</Box></Stack>}


function CaseSummary({detail,owner,hasSuggestedMatches}:{detail:CaseDetail;owner:boolean;hasSuggestedMatches:boolean}) {
 const {state,accepted_analysis:analysis}=detail
 const historical=analysis?.current===false||state.analysis_freshness==='stale'
 const fields=[
  {label:'Invoice amount',value:amount(detail.invoice_total,detail.currency)},
  {label:'Purchase order',value:detail.po_number??'Unknown PO'},
  {label:'Invoice date',value:detail.invoice_date??'Unknown date'},
  {label:'Current issue',value:resultText(detail.reconciliation_result)},
  {label:'Input revision',value:detail.input_revision},
  {label:'Analysis run',value:analysis?(analysis.current?'Current accepted run':'Historical accepted run'):'Not analyzed'},
  {label:'Discrepancy / exposure',value:detail.discrepancy===null?'Not evaluated':amount(detail.discrepancy,detail.currency)},
 ]
 return <Paper component="section" className="case-summary" aria-labelledby="invoice-summary" variant="outlined" sx={{p:2,overflowWrap:'anywhere'}}>
  <Stack spacing={2}>
   <Stack direction={{xs:'column',sm:'row'}} sx={{gap:1.5,justifyContent:'space-between',alignItems:{xs:'flex-start',sm:'center'}}}>
    <Box sx={{minWidth:0}}>
     <Typography id="invoice-summary" component="h2" variant="h2" sx={{fontSize:{xs:'1.5rem',sm:'1.75rem'},lineHeight:1.2}}>{detail.invoice_number??'Unknown invoice'}</Typography>
     <Typography color="text.secondary" sx={{mt:.5}}>{detail.supplier_name??'Unknown supplier'}</Typography>
    </Box>
    <Chip label={labels[detail.status]} color={detail.status==='awaiting_review'||historical?'warning':'default'}/>
   </Stack>
   <Box component="dl" sx={{m:0,display:'flex',flexWrap:'wrap',gap:3}}>
    {fields.map(({label,value})=><Box key={label} sx={{minWidth:100,maxWidth:240}}>
     <Typography component="dt" variant="body2" color="text.secondary">{label}</Typography>
     <Typography component="dd" variant="subtitle1" sx={{m:0,mt:.25,fontWeight:600,fontSize:12,fontVariantNumeric:'tabular-nums'}}>{value}</Typography>
    </Box>)}
   </Box>
   <Stack direction={{xs:'column',sm:'row'}} sx={{gap:1,alignItems:{xs:'flex-start',sm:'center'},justifyContent:'space-between'}}>
    <Stack direction="row" sx={{gap:1,flexWrap:'wrap',color:'text.secondary'}}>
     <Typography variant="body2">{historical?'Analysis out of date':analysis?.current?'Analysis up to date':'No accepted analysis'}</Typography>
     <Typography variant="body2" aria-hidden="true">·</Typography>
     <Typography variant="body2">Processing: {human(state.processing)}</Typography>
    </Stack>
    {hasSuggestedMatches&&<Button variant="outlined" endIcon={<ArrowDownwardOutlined/>} onClick={()=>{
     const heading=document.getElementById('suggested-matches')
     heading?.focus({preventScroll:true})
     heading?.scrollIntoView({block:'start'})
    }}>
     Jump to suggested matches
    </Button>}
   </Stack>
   {historical&&<Typography variant="body2">Previous checks do not reflect the current inputs. Last accepted outcome: {human(state.last_accepted_outcome)}.</Typography>}
   {detail.status==='rejected'&&<Typography variant="body2">Rejected cases cannot be corrected.</Typography>}
   {!owner&&detail.status!=='rejected'&&<Typography variant="body2">Case inspection is read-only for your role.</Typography>}
   <Divider/>
   <Box component="details">
    <Typography component="summary" variant="body2" sx={{width:'fit-content',cursor:'pointer',color:'text.secondary',fontWeight:600}}>Analysis details</Typography>
    <Stack spacing={.5} sx={{pt:1,color:'text.secondary'}}>
     <Typography variant="body2">Business Pack: {detail.business_pack_id} · Version: {detail.pack_version}</Typography>
     <Typography variant="body2">Input revision: {detail.input_revision} · Concurrency version: {detail.version}</Typography>
     <Typography variant="body2">Current outcome: {state.current_outcome===null?'Unavailable for current inputs':human(state.current_outcome)}</Typography>
     <Typography variant="body2">Last accepted outcome (historical): {human(state.last_accepted_outcome)}</Typography>
     <Typography variant="body2">Accepted analysis: {analysis?(analysis.current?'Current':'Historical'):'Not analyzed'}</Typography>{analysis&&<Typography variant="body2">Accepted result identity: {analysis.id}. Logical run identities are available in Analysis runs.</Typography>}
    </Stack>
   </Box>
  </Stack>
 </Paper>
}
export function CaseWorkspace(){
 const org=useAppSelector(s=>s.workspace.selectedOrganization)!
 const generation=useAppSelector(s=>s.session.generation)
 const epoch=useAppSelector(s=>s.workspace.privateEpoch)
 const profile=useAppSelector(s=>s.session.profile)!
 const runtime=useSessionRuntime();const location=useLocation()
 // Route checks increment request generation; the privacy epoch changes only when authority context is discarded.
 const scope=`${profile.user.id}:${profile.expires_at}:${org}:${epoch}`
 return <Scoped key={`${org}:${generation}:${location.pathname}:${location.search}`} org={org} scope={scope} actorId={profile.user.id} owner={profile.memberships.find(m=>m.organization_id===org)?.role==='owner'} writable={profile.memberships.find(m=>m.organization_id===org)?.role!=='viewer'} unauthorized={()=>runtime.endSession()}/>
}
function Scoped({org,scope,actorId,owner,writable,unauthorized}:{org:string;scope:string;actorId:string;owner:boolean;writable:boolean;unauthorized:()=>void}){
 const location=useLocation();const navigate=useNavigate();const {caseId}=useParams()
 const parsed=useMemo(()=>parseQuery(location.search||defaultQuery),[location.search]);const query=parsed.query
 const currentUrl='/review?'+query.toString()
 const foreignContext=object(location.state)&&typeof location.state.scope==='string'&&location.state.scope!==scope
 const saved=useMemo(()=>context(location.state,scope,caseId?undefined:currentUrl),[location.state,scope,caseId,currentUrl])
 const [page,setPage]=useState<CasePage|null>(null);const [detail,setDetail]=useState<CaseDetail|null>(null)
 const [correction,setCorrection]=useState<CorrectionReceipt|null>(null);const correctionFocus=usePaginationFocus()
 const [decisionCommitted,setDecisionCommitted]=useState(false)
 const [rerunQueued,setRerunQueued]=useState(false);const {target:rerunHeading,start:rerunFocus,complete:showRerunNotice}=usePaginationFocus()
 const [denied,setDenied]=useState(false)
 const deny=useCallback(()=>{clearReviewRecovery();setDenied(true);setPage(null);setDetail(null)},[])
 const [error,setError]=useState<CaseError|null>(null);const [loading,setLoading]=useState(true);const [refresh,setRefresh]=useState(0)
 const [search,setSearch]=useState(query.get('q')??'')
 const [announcement,setAnnouncement]=useState('')
 const apiRef=useGridApiRef();const grid=useRef<HTMLDivElement>(null);const restored=useRef(false)
 // Keep auth callback out of request dependencies; the scope owns its lifetime.
 const [end]=useState(()=>unauthorized)
 const pageHeading=useRef<HTMLHeadingElement>(null)
 useEffect(()=>{if(detail)restoreReviewPosition()},[detail])
 useEffect(()=>{
  if(!caseId&&parsed.valid&&(foreignContext||!location.state)){const q=new URLSearchParams(query);if(foreignContext)q.delete('cursor');const url='/review?'+q;navigate(url,{replace:true,state:{scope,url,starts:[]}})}
 },[caseId,foreignContext,location.state,query,navigate,scope,parsed.valid])
 useEffect(()=>{
  const controller=new AbortController();
  // eslint-disable-next-line react-hooks/set-state-in-effect -- Reset the disposable request scope before retry.
  setLoading(true);setError(null);setPage(null);setDetail(null)
  if(denied||!caseId&&(!parsed.valid||foreignContext||!location.state)){setLoading(false);return()=>controller.abort()}
  const client=createCaseClient(org,controller.signal,end)
  void (caseId?client.detail(caseId).then(v=>{if(!controller.signal.aborted)setDetail(v)}):client.list(query).then(v=>{if(!controller.signal.aborted)setPage(v)})).catch(e=>{if(!controller.signal.aborted){if(e instanceof CaseError&&[403,404].includes(e.status))clearReviewRecovery();if(e instanceof CaseError&&e.status===403)deny();setError(e instanceof CaseError?e:new CaseError())}}).finally(()=>{if(!controller.signal.aborted)setLoading(false)})
  return()=>controller.abort()
 // Each mounted scope has an immutable query/case identity.
 },[org,caseId,refresh,query,parsed.valid,end,foreignContext,location.state,denied,deny])
 useEffect(()=>{document.title=`xSyncrAI · ${caseId?'Case inspection':'Review queue'}`},[caseId])
 const change=useCallback((name:string,value:string,replace=false)=>{const q=new URLSearchParams(query);q.delete('cursor');if(value)q.set(name,value);else q.delete(name);navigate('/review?'+q,{replace,state:{scope,url:'/review?'+q,starts:[]}})},[query,navigate,scope])
 useEffect(()=>{
  if(caseId||search===(query.get('q')??''))return
  if([...search].length>200)return
  const timer=setTimeout(()=>change('q',search,true),300);return()=>clearTimeout(timer)
 },[search,query,caseId,change])
 useEffect(()=>{
  if(!page||!saved?.row||restored.current)return
  restored.current=true
  let active=true
  const frame=requestAnimationFrame(()=>{
   const index=page.items.findIndex(r=>r.id===saved.row)
   if(index<0){document.querySelector<HTMLElement>('main h1')?.focus();setAnnouncement('Queue refreshed. The previously opened case is no longer on this page.');return}
   apiRef.current?.scroll({top:saved.top??0,left:saved.left??0})
   // The virtual row can be absent until the grid has measured its viewport.
   // Wait for its DOM node before focusing, without letting native focus scroll it away.
   let attempts=0
   const focus=()=>{
    if(!active)return
    const button=grid.current?.querySelector<HTMLElement>(`[data-id="${saved.row}"] button`)
    if(button){apiRef.current?.setCellFocus(saved.row!,'supplier_name');button.focus({preventScroll:true});window.scrollTo(0,saved.windowTop??0);return}
    if(++attempts<30){apiRef.current?.scrollToIndexes({rowIndex:index,colIndex:0});requestAnimationFrame(focus)}
   }
   requestAnimationFrame(focus)
  });return()=>{active=false;cancelAnimationFrame(frame)}
 },[page,saved,apiRef])
 function open(row:CaseRow){
  const scroll=apiRef.current?.getScrollPosition()??{top:0,left:0}
  const state:QueueContext={scope,url:currentUrl,starts:saved?.starts??[],row:row.id,...scroll,windowTop:window.scrollY}
  navigate(currentUrl,{replace:true,state});navigate('/review/'+row.id,{state})
 }
 function restart(){const q=new URLSearchParams(parsed.valid?query:defaultQuery);q.delete('cursor');navigate('/review?'+q,{replace:true,state:null});setRefresh(v=>v+1)}
 function selectCard(filter:string){
  const q=new URLSearchParams({limit:query.get('limit')??'25'});const batch=query.get('batch_id');if(batch)q.set('batch_id',batch)
  if(filter==='clear')q.set('status','auto_cleared');if(filter==='review')q.set('cohort','review_required')
  setSearch('');navigate('/review?'+q,{state:{scope,url:'/review?'+q,starts:[]}})
 }
 const cohort=query.get('cohort')==='review_required'?'Invoices requiring review':query.has('status')?labels[query.get('status')!]+' invoices':'All invoices'
 const refinements=[query.get('q')&&`Search: ${query.get('q')}`,query.get('type')&&`Exception: ${query.get('type')}`,query.get('supplier_id')&&`Supplier: ${query.get('supplier_id')}`,query.get('batch_id')&&`Batch: ${query.get('batch_id')}`].filter(Boolean).join(' · ')
 const columns:GridColDef<CaseRow>[]=([
  {field:'supplier_name',headerName:'Supplier / invoice',flex:25,minWidth:185,renderCell:({row})=><Stack direction="row" sx={{gap:1,alignItems:'center',minWidth:0,py:1}}><Avatar variant="rounded" sx={{width:31,height:31,fontSize:10,bgcolor:'#f2eee7',color:'#6d604e'}}>{row.supplier_name?.trim().split(/\s+/).slice(0,2).map(v=>v[0]).join('').toUpperCase()??'?'}</Avatar><Box sx={{minWidth:0}}><Button size="small" aria-label={`Open ${row.invoice_number??'case'} ${row.id}`} onClick={()=>open(row)} sx={{p:0,minWidth:0,fontSize:11,textDecoration:'underline',color:'text.primary',whiteSpace:'normal',overflowWrap:'anywhere',textAlign:'left',justifyContent:'flex-start'}}>{row.supplier_name??'Unknown supplier'}</Button><Typography sx={{fontSize:10,color:'text.secondary',whiteSpace:'normal',overflowWrap:'anywhere'}}>{row.invoice_number??'Unknown invoice'}</Typography><Typography sx={{fontSize:10,color:'text.secondary',whiteSpace:'normal',overflowWrap:'anywhere'}}>{row.po_number??'Unknown PO'}</Typography></Box></Stack>},
  {field:'reconciliation_result',headerName:'Reconciliation result',flex:21,minWidth:155,renderCell:({row})=><Typography sx={{fontSize:11,whiteSpace:'normal',overflowWrap:'anywhere',py:1}}>{resultText(row.reconciliation_result)}</Typography>},
  {field:'invoice_total',headerName:'Invoice amount',flex:16,minWidth:120,renderCell:({row})=><Typography sx={{fontSize:11,fontWeight:550,whiteSpace:'normal',overflowWrap:'anywhere',fontVariantNumeric:'tabular-nums'}}>{amount(row.invoice_total,row.currency)}</Typography>},
  {field:'discrepancy',headerName:'Discrepancy / exposure',flex:22,minWidth:165,renderCell:({row})=><Typography sx={{fontSize:11,whiteSpace:'normal',overflowWrap:'anywhere'}}>{row.discrepancy===null?'Not evaluated':amount(row.discrepancy,row.currency)}</Typography>},
  {field:'status',headerName:'Status',flex:16,minWidth:150,renderCell:({row})=><States row={row}/>},
 ] satisfies GridColDef<CaseRow>[]).map(c=>({...c,sortable:false,filterable:false,disableColumnMenu:true}))
 const starts=saved?.starts??[]
 const matchingAnalysis=detail?.accepted_analysis?.graph_version==='business-pipeline-v2'?detail.accepted_analysis:null
 const heading=<Stack spacing={1.25} sx={{mb:3.5}}><Typography className="review-eyebrow" variant="overline">Procure-to-pay / Reconciliation</Typography><Stack direction="row" sx={{gap:2,justifyContent:'space-between',alignItems:'flex-start'}}><Typography component="h1" aria-label={caseId?'Case inspection':'Review queue'} className="review-heading" variant="h1" ref={pageHeading} tabIndex={-1}>{caseId?(detail?<>{detail.invoice_number??'Unknown invoice'} <Box component="span" sx={{fontSize:16,fontWeight:400,color:'text.secondary'}}> / {detail.supplier_name??'Unknown supplier'}</Box></>:'Case inspection'):'A clearer view of every exception.'}</Typography>{caseId&&detail&&<Chip size="small" className={detail.status==='awaiting_review'?'queue-review-badge':detail.status==='awaiting_information'?'queue-waiting-badge':undefined} label={labels[detail.status]}/>} {!caseId&&<Button component={Link} to="/batches" variant="contained" sx={{flexShrink:0}}>{writable?'New batch':'Browse batches'}</Button>}</Stack>{!caseId&&<Typography sx={{fontSize:12}} color="text.secondary">Review invoices with the supporting evidence already connected.</Typography>}</Stack>
 return <Box className="review-workspace" aria-busy={loading} sx={{minWidth:0}}> {caseId&&<Button component={Link} to={saved?.url??'/review?'+defaultQuery} state={saved} sx={{mb:2}}>Back to queue</Button>}{heading}<Box role="status" aria-live="polite">{announcement}</Box>
 {!caseId&&!parsed.valid&&<Alert severity="warning" action={<Button onClick={restart}>Reset filters</Button>}>This queue URL has invalid filters. Reset filters to continue.</Alert>}
 {error&&!denied&&<Alert severity="error" sx={{mb:2,overflowWrap:'anywhere'}} action={<Button color="inherit" onClick={!caseId&&[409,422].includes(error.status)?restart:()=>setRefresh(v=>v+1)}>{!caseId&&[409,422].includes(error.status)?'Restart queue':'Retry'}</Button>}>{error.message}{error.correlation&&<Typography variant="caption" component="div">Reference: {error.correlation}</Typography>}</Alert>}
 {loading&&<Box role="status"><LinearProgress aria-label="Loading cases"/><Typography sx={{my:2}}>Loading {caseId?'case':'queue'}…</Typography></Box>}
 {correction&&<Alert severity="success"><Typography component="h2" variant="subtitle1" ref={correctionFocus.target} tabIndex={-1}>{correction.changed?'Correction recorded':'No input change recorded'}</Typography><Typography>{correction.changed?'Previous analyses for this batch are now stale. No checks were rerun.':'The server recorded an identical value; no new input revision or analysis was created.'} Input revision: {correction.input_revision}. Refresh to inspect the current case and history.</Typography><Button onClick={()=>{pageHeading.current?.focus();setCorrection(null);setRefresh(v=>v+1)}}>Refresh case</Button></Alert>}
 {rerunQueued&&<Alert severity="info"><Typography component="h2" variant="subtitle1" ref={rerunHeading} tabIndex={-1}>Rerun queued</Typography><Typography>Analysis has been queued for this invoice. Refresh the case to check its progress and any new findings.</Typography><Button onClick={()=>{pageHeading.current?.focus();setRerunQueued(false);setRefresh(v=>v+1)}}>Refresh case</Button></Alert>}
 {caseId&&detail&&!decisionCommitted&&<CaseSummary detail={detail} owner={owner} hasSuggestedMatches={!!matchingAnalysis}/>}
 {caseId&&detail&&!decisionCommitted&&<CaseComparison key={org+caseId+detail.version} invoice={detail} unauthorized={end}/>}
 <Box className={caseId?"case-workspace-grid":undefined}><Box className="case-source-column">
 {caseId&&!decisionCommitted&&detail?.extraction_url&&<PdfExtraction org={org} detail={detail} unauthorized={end} onRefresh={()=>setRefresh(v=>v+1)}/>}
 {caseId&&detail&&!decisionCommitted&&<CaseSources key={org+caseId+detail.version} org={org} caseId={caseId} batchId={detail.batch_id} context={{input_revision:detail.input_revision,case_version:detail.version,accepted_result_id:detail.accepted_analysis?.id??null,analysis_current:detail.accepted_analysis?.current??false}} currency={detail.currency} unauthorized={end}/>}
 {caseId&&detail&&!decisionCommitted&&<CaseHistory org={org} caseId={caseId} actorId={actorId} context={{input_revision:detail.input_revision,case_version:detail.version,accepted_result_id:detail.accepted_analysis?.id??null,analysis_current:detail.accepted_analysis?.current??false}} unauthorized={end} onRefresh={()=>setRefresh(v=>v+1)}/>}
 {caseId&&detail&&!decisionCommitted&&<CaseRunHistory org={org} caseId={caseId} unauthorized={end} onDenied={deny} onRefresh={()=>setRefresh(v=>v+1)}/>}
 </Box><Box className="case-review-column">
 {caseId&&!decisionCommitted&&detail?.accepted_analysis&&<Analysis initiallyExpanded key={org+caseId+detail.version+detail.accepted_analysis.id} org={org} caseId={caseId} analysisId={detail.accepted_analysis.id} batchId={detail.batch_id} currency={detail.currency} invoice={detail} canCorrect={owner&&detail.status!=='rejected'} unauthorized={end}
  suggestedMatches={matchingAnalysis&&<MatchingAssistance key={'matching'+org+caseId+matchingAnalysis.id} org={org} caseId={caseId} batchId={detail.batch_id} analysisId={matchingAnalysis.id} unauthorized={end}/>}/>}
 {caseId&&detail&&!decisionCommitted&&owner&&detail.status!=='rejected'&&<CaseCorrection org={org} detail={detail} actorId={actorId} unauthorized={end} onRefresh={()=>setRefresh(v=>v+1)} onSaved={(receipt,trigger)=>{correctionFocus.start(trigger);setCorrection(receipt);setDetail(null);correctionFocus.complete()}}/>}
 {caseId&&detail&&!decisionCommitted&&owner&&detail.status!=='rejected'&&<CaseRelationships org={org} detail={detail} actorId={actorId} unauthorized={end} onRefresh={()=>setRefresh(v=>v+1)} onSaved={(receipt,trigger)=>{correctionFocus.start(trigger);setCorrection(receipt);setDetail(null);correctionFocus.complete()}}/>}
 {caseId&&detail&&!decisionCommitted&&['queued','running'].includes(detail.state.processing)&&<Button onClick={()=>{pageHeading.current?.focus();setRefresh(v=>v+1)}}>Check analysis progress</Button>}
 {caseId&&detail&&!decisionCommitted&&owner&&detail.status!=='rejected'&&<CaseRerun key={detail.version} org={org} detail={detail} actorId={actorId} unauthorized={end} onRefresh={()=>{pageHeading.current?.focus();setRefresh(v=>v+1)}} onQueued={trigger=>{rerunFocus(trigger);setRerunQueued(true);setDetail(null);showRerunNotice()}}/>}
 {caseId&&detail&&!denied&&<CaseDecisions key={org+caseId+actorId+String(owner)} org={org} detail={detail} actorId={actorId} owner={owner} queueQuery={saved?.url.slice(8)??defaultQuery} unauthorized={end} onDenied={deny} onCommitted={()=>setDecisionCommitted(true)} onCurrent={d=>{setDetail(d);setDecisionCommitted(false)}} onNext={(next,query)=>{const q=new URLSearchParams(query);q.delete('cursor');const url='/review?'+q;navigate('/review/'+next,{state:{scope,url,starts:[]}})}} onQueue={()=>{const q=new URLSearchParams(saved?.url.slice(8)??defaultQuery);q.delete('cursor');const url='/review?'+q;navigate(url,{state:{scope,url,starts:[],decisionSaved:true}})}}/>}
 </Box></Box>
 {caseId&&decisionCommitted&&<Alert severity="info">Decision recorded. Earlier case views are hidden while current state is refreshed.</Alert>}
 {!caseId&&object(location.state)&&location.state.decisionSaved===true&&<Alert severity="success">Decision saved. No other actionable case was found, or you returned to the filtered queue. Queue results are current server observations.</Alert>}
 {denied&&<Alert severity="error" action={<Button onClick={()=>{setDenied(false);setRefresh(n=>n+1)}}>Retry</Button>}>You no longer have access to these cases.</Alert>}
 {!caseId&&parsed.valid&&!denied&&<QueueCards key={org+(query.get('batch_id')??'')} org={org} batch={query.get('batch_id')} query={query} refresh={refresh} unauthorized={end} denied={deny} onSelect={selectCard}/>}
 <Box className={!caseId?"review-queue-layout":undefined}>
 {!caseId&&parsed.valid&&!denied&&<Paper variant="outlined" className="queue-panel" sx={{overflow:'hidden',minWidth:0}}><Box className="queue-panel-controls"><Box className="queue-panel-heading"><Typography component="h2" variant="h2">Invoice review queue</Typography><Typography component="p" sx={{mt:.5,fontSize:11,color:'text.secondary'}}>{cohort}{refinements?` · ${refinements}`:''} · Select a summary card to filter</Typography></Box>
 <Stack className="queue-filterbar" direction={{xs:'column',sm:'row'}} spacing={1}><TextField size="small" slotProps={{input:{startAdornment:<InputAdornment position="start"><SearchOutlined sx={{fontSize:16}}/></InputAdornment>}}} fullWidth label="Search invoice, supplier or PO" value={search} helperText={[...search].length>200?'Use at most 200 characters for search.':undefined} error={[...search].length>200} onChange={e=>{setSearch(e.target.value)}}/><TextField size="small" sx={{minWidth:150,maxWidth:{sm:180}}} fullWidth select label="Exception type" value={query.get('type')??''} onChange={e=>change('type',e.target.value)}><MenuItem value="">All exception types</MenuItem>{types.map(t=><MenuItem key={t} value={t}>{human(t)}</MenuItem>)}</TextField></Stack>
 </Box>
 {!loading&&!error&&page?.items.length===0&&<Alert severity="info" sx={{m:2}}>{[...query.keys()].some(k=>!['limit','cursor'].includes(k))?'No cases match these filters. Try All cases or change the search.':'No cases yet. Finalize intake and start analysis from a batch to create cases.'}</Alert>}
 {!loading&&!error&&page&&page.items.length>0&&<Box ref={grid} role="region" aria-label="Invoice cases" sx={{height:580,width:'100%',minWidth:0}}><DataGrid className="invoice-queue" onRowClick={(params,event)=>{if(event.button!==0||event.altKey||event.ctrlKey||event.metaKey||event.shiftKey||window.getSelection()?.toString()||(event.target as Element).closest('button,a,input,select,textarea,[role="button"],[contenteditable="true"],summary,details'))return;open(params.row)}} apiRef={apiRef} rows={page.items} columns={columns} getRowHeight={()=>'auto'} getEstimatedRowHeight={()=>76} disableRowSelectionOnClick disableColumnFilter disableColumnSelector disableDensitySelector hideFooter paginationMode="server" rowCount={-1} paginationModel={{page:0,pageSize:Number(query.get('limit'))}} pageSizeOptions={[25,50,100]} sx={{border:0,'& .MuiDataGrid-cell':{display:'flex',alignItems:'center',py:1},'& .MuiDataGrid-columnHeaderTitle':{fontSize:9,fontWeight:600,textTransform:'uppercase',letterSpacing:'.04em'}}}/></Box>}
 <Stack direction={{xs:'column',sm:'row'}} sx={{p:2,gap:2,alignItems:{sm:'center'},borderTop:`1px solid ${surfaces.border}`}}><Typography variant="caption" sx={{flexGrow:1}}>{page?`${page.items.length} cases on this page · ${page.total_count} matching cases.`:'Matching count unavailable.'}</Typography><TextField select label="Page size" size="small" sx={{minWidth:110,flexShrink:0}} value={query.get('limit')??'25'} onChange={e=>change('limit',e.target.value)}>{[25,50,100].map(n=><MenuItem key={n} value={n}>{n}</MenuItem>)}</TextField><Button disabled={loading||!query.has('cursor')} onClick={()=>{const q=new URLSearchParams(query);const previous=starts.at(-1)??'';if(previous)q.set('cursor',previous);else q.delete('cursor');navigate('/review?'+q,{state:{scope,url:'/review?'+q,starts:starts.slice(0,-1)}})}}>{query.has('cursor')&&!starts.length?'First page':'Previous'}</Button><Button disabled={loading||!page?.next_cursor} onClick={()=>{const q=new URLSearchParams(query);q.set('cursor',page!.next_cursor!);navigate('/review?'+q,{state:{scope,url:'/review?'+q,starts:[...starts,query.get('cursor')??'']}})}}>Next</Button><Button disabled={loading} onClick={restart}>Refresh</Button></Stack>
 </Paper>}
 {!caseId&&parsed.valid&&!denied&&<ReviewContext org={org} query={query} refresh={refresh} unauthorized={end} denied={deny} onOpen={open}/>}
 </Box>
 {!caseId&&<Typography variant="body2" color="text.secondary" sx={{mt:2}}>Results reflect live server pages; Refresh returns to the newest page. Exposure is not realized loss.</Typography>}
 </Box>
}
