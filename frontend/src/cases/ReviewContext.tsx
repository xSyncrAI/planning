import {useEffect,useState} from 'react'
import {Alert,Box,Button,Typography} from '@mui/material'
import AutoAwesomeOutlined from '@mui/icons-material/AutoAwesomeOutlined'
import FolderOutlined from '@mui/icons-material/FolderOutlined'
import DescriptionOutlined from '@mui/icons-material/DescriptionOutlined'
import {Link} from 'react-router'
import type {CaseRow} from './api'
import {parseReviewContext,type ReviewContextData} from './reviewContextRead'
import {resultText} from './queueResult'
export function ReviewContext({org,query,refresh,unauthorized,denied,onOpen}:{org:string;query:URLSearchParams;refresh:number;unauthorized:()=>void;denied:()=>void;onOpen:(row:CaseRow)=>void}) {
 const [state,setState]=useState<{data:ReviewContextData|null;error:boolean;loading:boolean}>({data:null,error:false,loading:true}),[retry,setRetry]=useState(0)
 useEffect(()=>{const controller=new AbortController();const q=new URLSearchParams(query);q.delete('limit');q.delete('cursor')
  // eslint-disable-next-line react-hooks/set-state-in-effect -- Replace the independent scoped observation on retry.
  setState({data:null,error:false,loading:true})
  void fetch(`/api/v1/organizations/${org}/cases/review-context?${q}`,{credentials:'same-origin',cache:'no-store',signal:AbortSignal.any([controller.signal,AbortSignal.timeout(15000)])}).then(async response=>{if(response.status===401)unauthorized();if(response.status===403)denied();if(!response.ok)throw new Error('Unavailable');const data=parseReviewContext(await response.json(),org,query);if(!controller.signal.aborted)setState({data,error:false,loading:false})}).catch(()=>{if(!controller.signal.aborted)setState({data:null,error:true,loading:false})})
  return()=>controller.abort()
 },[org,query,refresh,retry,unauthorized,denied])
 const d=state.data,c=d?.candidate,b=d?.batch
 return <>
 <Box component="aside" className="review-aside" aria-label="Supporting review context" aria-busy={state.loading}>
  <Box className="review-panel insight"><Typography component="h2"><AutoAwesomeOutlined aria-hidden="true"/> A closer look</Typography>
   {state.error?<Alert severity="warning" action={<Button onClick={()=>setRetry(n=>n+1)}>Retry context</Button>}>Review context unavailable.</Alert>:state.loading?<Typography role="status">Loading review context…</Typography>:c?<>
    <Typography className="insight-copy">{resultText(c.reconciliation_result)}. Review the linked records before making a decision.</Typography>
    <Typography className="focus-label">Suggested next review</Typography><Typography className="focus-supplier">{c.supplier_name??'Unknown supplier'}</Typography><Typography variant="caption">{c.invoice_number??'Unknown invoice'} · {c.invoice_total??'Unknown amount'} {c.currency??'Unknown currency'}</Typography>
    <Typography variant="caption" component="p">First actionable match in server order.</Typography>
    {d?.evidence.map((e,i)=><Button key={e.id} component="a" href={e.provenance_url} target="_blank" rel="noopener noreferrer" className="context-evidence"><DescriptionOutlined aria-hidden="true"/>{({invoice:'Invoice',po:'Purchase order',receipt:'Receipt',email:'Supplier email',supplier:'Supplier record'} as Record<string,string>)[e.record_kind??'']??`Source ${i+1}`} · {e.state}</Button>)}
    <Box component="details"><Typography component="summary" variant="caption">Source identities and observation</Typography><Typography variant="caption" component="p">Observed {d?.observed_at}. First actionable match in server order; context and table are separate live reads.</Typography>{d?.evidence.map(e=><Typography key={e.id} className="source-id">{e.document_id}</Typography>)}</Box>
    {d?.more_sources&&<Typography variant="caption">More sources are available in the case.</Typography>}
    <Button variant="outlined" fullWidth onClick={()=>onOpen(c)}>Review evidence</Button>
   </>:<Typography>No actionable cases match these filters. Waiting and closed cases may remain; this does not mean all review is complete.</Typography>}
   <Box className="review-note">Evidence supports review. A reviewer decides whether a scoped exception can be resolved.</Box>
  </Box>
  <Box className="review-panel processing-context"><Typography component="h2">Processing context</Typography><dl><dt>Business Pack</dt><dd>{c?.business_pack_id==='procure_to_pay'?'Procure-to-pay':c?.business_pack_id??'Unavailable'}</dd><dt>Pack version</dt><dd>{c?.pack_version??'Unavailable'}</dd><dt>Evidence mode</dt><dd>Synthetic only</dd></dl><Typography variant="caption">Processing completion does not finish human review.</Typography></Box>
 </Box>
 <Box className="review-panel review-batch-strip"><FolderOutlined aria-hidden="true"/><Box sx={{minWidth:0,flex:1}}><Typography component="h2">{b?`${b.basis==='selected_batch'?'Selected batch':'Suggested review’s batch'} · ${b.name}`:'Batch context'}</Typography><Typography variant="caption">{b?`${b.total} invoices · ${b.review} still require review · ${b.completed} processing completed · ${b.failed} failed. Counts cover this whole batch.`:state.loading?'Loading batch context…':state.error?'Batch context unavailable.':'No batch selected and no actionable suggestion. Select a batch to inspect its context.'}</Typography></Box>{b&&<><Typography className="batch-state">{b.total==='0'?'No invoice cases':b.completed===b.total?'Processing complete':'Processing incomplete'}</Typography><Button component={Link} to={'/batches/'+b.id}>View batch</Button></>}</Box>
 </>
}
