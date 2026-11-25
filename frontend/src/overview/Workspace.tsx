import { surfaces } from '../theme/theme'
import {useEffect,useRef,useState,type ReactNode} from 'react'
import {Alert,Box,Button,Chip,Divider,LinearProgress,Paper,Stack,Typography} from '@mui/material'
import AddOutlined from '@mui/icons-material/AddOutlined'
import ArrowForwardOutlined from '@mui/icons-material/ArrowForwardOutlined'
import FactCheckOutlined from '@mui/icons-material/FactCheckOutlined'
import {Link,useNavigate} from 'react-router'
import {useAppSelector} from '../session/store'
import {useSessionRuntime} from '../session/context'
import {CaseError,type CaseRow} from '../cases/api'
import {createSummaryClient,exactMoney,reviewCandidate,queueUrl,reviewStatuses,SummaryError,type Summary,type Status,type Issue} from './api'
import {newBatchIntent} from '../intake/creationIntent'
const names:Record<string,string>={price:'Price differences',quantity:'Quantity differences',missing:'Missing purchase orders',duplicate:'Possible duplicates',extraction:'Uncertain extracted fields',unsupported:'Unsupported evidence',processing:'Processing issues',awaiting_review:'Awaiting review',awaiting_information:'Awaiting information',auto_cleared:'Auto-cleared',human_resolved:'Human resolved',never_analyzed:'Never analyzed',not_started:'Not started'}
const human=(s:string)=>names[s]??s.charAt(0).toUpperCase()+s.slice(1).replaceAll('_',' ')
const panel={p:2.5,border:`1px solid ${surfaces.border}`,boxShadow:surfaces.shadow,minWidth:0,overflowWrap:'anywhere'} as const
function Card({title,value,children,color}:{title:string;value:ReactNode;children?:ReactNode;color?:string}){return <Paper component="section" aria-label={title} sx={panel}><Typography component="h2" variant="body2" sx={{fontWeight:600,mb:1.5}}>{title}</Typography><Box sx={{fontSize:28,fontWeight:650,color:color??'text.primary',lineHeight:1.3,mb:1.5,fontVariantNumeric:'tabular-nums'}}>{value}</Box>{children}</Paper>}
function ReviewLinks({type}:{type?:Issue}){return <Stack direction="row" useFlexGap spacing={1} sx={{flexWrap:'wrap'}}>{reviewStatuses.map(status=><Button size="small" component={Link} key={status} to={queueUrl(status,type)} aria-label={`${type?human(type)+': ':''}${human(status)}`}>{human(status)}<ArrowForwardOutlined sx={{fontSize:16,ml:.5}}/></Button>)}</Stack>}
function SummaryView({data,children}:{data:Summary;children:ReactNode}){
 const {cases,review_required,attention,amount_under_review:m}=data
 return <>
  <Typography variant="body2" color="text.secondary" sx={{mb:2}}>All batches · Observed {new Date(data.scope.observed_at).toLocaleString()} · {cases.total} total invoice cases</Typography>
  {cases.total==='0'&&<Alert severity="info" sx={{mb:2}}>No invoice cases yet. Upload and finalize evidence, then start analysis from a supported batch. Finalized intake alone does not create cases.</Alert>}
  <Box sx={{display:'grid',gridTemplateColumns:{xs:'minmax(0,1fr)',sm:'repeat(2,minmax(0,1fr))',lg:'repeat(4,minmax(0,1fr))'},gap:2,mb:3}}>
   <Card title="Invoices processed" value={cases.processing.completed}><Typography variant="body2" color="text.secondary">of {cases.processing.denominator} invoice cases · Processing completed</Typography><Typography variant="caption">Processing completion does not mean clearance.</Typography></Card>
   <Card title="Auto-cleared" color="#28674b" value={cases.outcomes.auto_cleared}><Typography variant="body2" color="text.secondary">of {cases.outcomes.denominator} invoice cases · Current accepted clearance</Typography><Button component={Link} to={queueUrl('auto_cleared')} size="small">Inspect auto-cleared cases</Button></Card>
   <Card title="Review required" color="#8a5a16" value={review_required.count}><Typography variant="body2" color="text.secondary">of {review_required.denominator} invoice cases · Includes both statuses below</Typography><ReviewLinks/></Card>
   <Card title="Invoice value under review" value={m.currencies.length?m.currencies.map(c=><Typography key={c.currency} sx={{fontSize:22,fontWeight:650,overflowWrap:'anywhere'}}>{exactMoney(c.amount,c.currency)}</Typography>):<Typography sx={{fontWeight:600}}>{m.eligible_case_count==='0'?'No invoice value under review':'Value unavailable'}</Typography>}>
    <Typography variant="body2" color="text.secondary">Invoice value, not discrepancy or loss. Currencies are separate.</Typography>
    <Typography variant="caption" component="p">{m.included_case_count} included of {m.eligible_case_count} eligible review cases; {m.excluded_case_count} excluded.</Typography>
    <Typography variant="caption" component="p">Missing amount: {m.missing_amount_count}; missing currency: {m.missing_currency_count}. Missing counts may overlap.</Typography>
   </Card>
  </Box>
  <Box sx={{display:'grid',gridTemplateColumns:{xs:'minmax(0,1fr)',md:'minmax(0,1.7fr) minmax(0,1fr)'},gap:3,alignItems:'start'}}>
  <Paper component="section" aria-labelledby="attention-heading" sx={{...panel,mb:3}}><Typography id="attention-heading" variant="h2" component="h2">Where attention is needed</Typography><Typography variant="body2" color="text.secondary" sx={{mt:1,mb:2}}>Distinct review cases per category, out of {review_required.count} review-required cases. Categories overlap; do not add them together. Each link opens one status.</Typography>
   {attention.items.map((item,i)=><Box key={item.type}>{i>0&&<Divider/>}<Stack direction={{xs:'column',sm:'row'}} sx={{py:2,gap:1,justifyContent:'space-between',alignItems:{sm:'center'}}}><Box><Typography component="h3" sx={{fontWeight:600}}>{human(item.type)}</Typography><Typography variant="body2" color="text.secondary">{item.count} of {item.denominator} review cases</Typography></Box><Stack direction="row" useFlexGap spacing={1} sx={{flexWrap:'wrap'}}>{item.filters.map(f=><Button key={f.status} size="small" component={Link} to={queueUrl(f.status,f.type)} aria-label={`${human(item.type)}: ${human(f.status)}`}>{human(f.status)}<ArrowForwardOutlined sx={{fontSize:16,ml:.5}}/></Button>)}</Stack></Stack></Box>)}
  </Paper>{children}</Box>
 </>
}
function Context({data}:{data:Summary}){return <Paper component="section" aria-label="Processing context" sx={panel}><Typography component="h2" variant="h2" sx={{mb:1}}>Processing context</Typography><Typography variant="body2">{data.batches.total} batches · {data.cases.total} invoice cases</Typography><Typography variant="caption" component="p" sx={{mb:2}}>Processing, freshness and outcomes are separate views of the same cases.</Typography>
 {([['Batch states',data.batches.by_state],['Processing',data.cases.processing],['Analysis freshness',data.cases.freshness],['Current outcomes',data.cases.outcomes]] as const).map(([title,group])=><Box component="details" key={title} sx={{mb:1.5}}><Box component="summary" sx={{cursor:'pointer',fontWeight:600,'&:focus-visible':{outline:`3px solid ${surfaces.focus}`}}}>{title}</Box>{Object.entries(group).filter(([k])=>k!=='denominator').map(([key,value])=><Stack key={key} direction="row" sx={{justifyContent:'space-between',gap:1,py:.5}}>{title==='Current outcomes'?<Box component={Link} to={queueUrl(key as Status)} sx={{color:'primary.main'}}>{human(key)}</Box>:<Typography variant="body2">{human(key)}</Typography>}<Typography variant="body2">{value}</Typography></Stack>)}</Box>)}
 <Typography variant="caption">Clearance never authorizes payment.</Typography></Paper>}
type Result<T>={loading:boolean;value:T|null;error:SummaryError|CaseError|null}
export function OverviewWorkspace(){
 const org=useAppSelector(s=>s.workspace.selectedOrganization)!
 const generation=useAppSelector(s=>s.session.generation),epoch=useAppSelector(s=>s.workspace.privateEpoch)
 return <Scoped key={`${org}:${generation}:${epoch}`} org={org}/>
}
function Scoped({org}:{org:string}){
 const runtime=useSessionRuntime(),navigate=useNavigate()
 const profile=useAppSelector(s=>s.session.profile)!
 const membership=profile.memberships.find(m=>m.organization_id===org)!
 const [summary,setSummary]=useState<Result<Summary>>({loading:true,value:null,error:null})
 const [candidate,setCandidate]=useState<Result<CaseRow>>({loading:true,value:null,error:null})
 const [denied,setDenied]=useState(false)
 const requests=useRef<{summary?:AbortController;candidate?:AbortController}>({})
 const blocked=useRef(false)
 const [reloadSummary,setReloadSummary]=useState(0),[reloadCandidate,setReloadCandidate]=useState(0)
 useEffect(()=>{document.title='xSyncrAI · Overview';document.querySelector<HTMLElement>('main h1')?.focus()},[])
 function failure(e:unknown){
  if(e instanceof SummaryError||e instanceof CaseError){if(e.status===403){blocked.current=true;requests.current.summary?.abort();requests.current.candidate?.abort();setDenied(true);setSummary({loading:false,value:null,error:null});setCandidate({loading:false,value:null,error:null})}return e}
  return new SummaryError()
 }
 useEffect(()=>{
  const controller=new AbortController();requests.current.summary=controller
  // eslint-disable-next-line react-hooks/set-state-in-effect -- A disposable request clears the prior observation before reading.
  setSummary({loading:true,value:null,error:null})
  void createSummaryClient(org,controller.signal,()=>runtime.endSession()).read().then(value=>{if(!controller.signal.aborted&&!blocked.current)setSummary({loading:false,value,error:null})}).catch(e=>{if(!controller.signal.aborted&&!blocked.current){const error=failure(e);if(!blocked.current)setSummary({loading:false,value:null,error})}})
  return()=>controller.abort()
 },[org,runtime,reloadSummary])
 useEffect(()=>{
  const controller=new AbortController();requests.current.candidate=controller
  // eslint-disable-next-line react-hooks/set-state-in-effect -- Candidate reads have an independent disposable lifetime.
  setCandidate({loading:true,value:null,error:null})
  void reviewCandidate(org,controller.signal,()=>runtime.endSession()).then(value=>{if(!controller.signal.aborted&&!blocked.current)setCandidate({loading:false,value,error:null})}).catch(e=>{if(!controller.signal.aborted&&!blocked.current){const error=failure(e);if(!blocked.current)setCandidate({loading:false,value:null,error})}})
  return()=>controller.abort()
 },[org,runtime,reloadCandidate])
 function refresh(){requests.current.summary?.abort();requests.current.candidate?.abort();setSummary({loading:true,value:null,error:null});setCandidate({loading:true,value:null,error:null});setReloadSummary(n=>n+1);setReloadCandidate(n=>n+1)}
 function notice(error:SummaryError|CaseError,retry:()=>void,label:string){return <Alert severity="error" action={<Button onClick={retry} aria-label={`Retry ${label}`}>Retry</Button>}>{error.message}{error.correlation&&<Typography variant="caption" component="p">Reference: {error.correlation}</Typography>}</Alert>}
 const sidebar=<Stack spacing={3}>
    <Paper component="aside" aria-label="A case to inspect" sx={{...panel,bgcolor:surfaces.header}}><Stack direction="row" spacing={1} sx={{alignItems:'center',mb:2}}><FactCheckOutlined color="primary"/><Typography component="h2" variant="h2">A case to inspect</Typography></Stack>
     {candidate.loading?<Typography role="status">Loading review candidate…</Typography>:candidate.error?notice(candidate.error,()=>setReloadCandidate(n=>n+1),'candidate'):candidate.value?<><Chip size="small" label={human(candidate.value.status)} sx={{mb:1.5}}/><Typography component="h3" sx={{fontWeight:650}}>{candidate.value.supplier_name??'Unknown supplier'}</Typography><Typography sx={{my:1}}>{candidate.value.invoice_number??'Unknown invoice'} · {candidate.value.invoice_total===null?'Unknown amount':exactMoney(candidate.value.invoice_total,candidate.value.currency)}</Typography><Button component={Link} to={'/review/'+candidate.value.id} endIcon={<ArrowForwardOutlined/>}>Inspect case</Button><Typography variant="caption" component="p" sx={{mt:2}}>One case in server order; no priority ranking. Case inspection reads current evidence and analysis.</Typography></>:<Typography>No current review candidate.</Typography>}
     <Typography variant="caption" component="p" sx={{mt:2}}>Candidate and summary are separate live reads. Queue results may change after the summary observation.</Typography>
    </Paper>{summary.value&&<Context data={summary.value}/>}
 </Stack>
 return <Box sx={{minWidth:0,overflowWrap:'anywhere'}}>
  <Typography variant="overline" color="text.secondary">Workspace / Overview</Typography><Stack direction={{xs:'column',sm:'row'}} sx={{justifyContent:'space-between',gap:2,mt:1,mb:1}}><Box><Typography component="h1" variant="h1" tabIndex={-1}>Overview</Typography><Typography sx={{mt:1,fontSize:20}}>Your reconciliation workspace</Typography></Box><Stack direction="row" useFlexGap spacing={1} sx={{flexWrap:'wrap',alignSelf:'flex-start'}}>{!denied&&<Button onClick={refresh}>Refresh</Button>}{!denied&&membership.role==='owner'&&<Button variant="contained" startIcon={<AddOutlined/>} onClick={()=>navigate('/batches',{state:newBatchIntent(org,profile.user.id)})}>New batch</Button>}</Stack></Stack>
  <Typography color="text.secondary" sx={{mb:3}}>{membership.organization_name} · Organization-wide operational activity</Typography>
  {denied?<Alert severity="error" action={<Button onClick={()=>void runtime.check('/overview')}>Recheck access</Button>}>You no longer have access to this overview.</Alert>:<>
   <Box aria-busy={summary.loading} aria-label="Organization summary" sx={{mb:3}}>{summary.loading?<><LinearProgress/><Typography role="status" sx={{mt:1}}>Loading overview…</Typography></>:summary.error?notice(summary.error,()=>setReloadSummary(n=>n+1),'overview'):summary.value&&<SummaryView data={summary.value}>{sidebar}</SummaryView>}</Box>
   {!summary.value&&sidebar}
  </>}
 </Box>
}
