import {useEffect,useState} from 'react'
import {Alert,Box,Button,Typography} from '@mui/material'
import DescriptionOutlined from '@mui/icons-material/DescriptionOutlined'
import CheckCircleOutline from '@mui/icons-material/CheckCircleOutlineOutlined'
import WarningAmberOutlined from '@mui/icons-material/WarningAmberOutlined'
import BarChartOutlined from '@mui/icons-material/BarChartOutlined'
import {createSummaryClient,SummaryError,type Summary} from '../overview/api'
export function QueueCards({org,batch,query,refresh,unauthorized,denied,onSelect}:{org:string;batch:string|null;query:URLSearchParams;refresh:number;unauthorized:()=>void;denied:()=>void;onSelect:(value:string)=>void}) {
 const [result,setResult]=useState<{data:Summary|null;error:SummaryError|null;loading:boolean}>({data:null,error:null,loading:true})
 const [retry,setRetry]=useState(0)
 useEffect(()=>{
  const controller=new AbortController()
  // eslint-disable-next-line react-hooks/set-state-in-effect -- Replace this scoped read on retry.
  setResult({data:null,error:null,loading:true})
  void createSummaryClient(org,controller.signal,unauthorized).read(batch).then(data=>{if(!controller.signal.aborted)setResult({data,error:null,loading:false})}).catch(e=>{if(!controller.signal.aborted){if(e instanceof SummaryError&&e.status===403)denied();setResult({data:null,error:e instanceof SummaryError?e:new SummaryError(),loading:false})}})
  return()=>controller.abort()
 },[org,batch,refresh,retry,unauthorized,denied])
 const d=result.data,m=d?.amount_under_review
 const selected=query.get('cohort')==='review_required'?'review':query.get('status')==='auto_cleared'?'clear':!query.has('status')&&!query.has('cohort')?'all':''
 const values=[d?.cases.total,d?.cases.outcomes.auto_cleared,d?.review_required.count,m?(m.eligible_case_count==='0'?'No invoice value under review':m.currencies.length?m.currencies.map(c=>`${c.amount} ${c.currency}`).join(' · '):'Value unavailable'):undefined]
 const help=[d?`${d.cases.processing.completed} finished processing`:'Total invoice cases','Current accepted clearance','Includes awaiting information','Combined invoice value']
 const icons=[DescriptionOutlined,CheckCircleOutline,WarningAmberOutlined,BarChartOutlined]
 return <Box component="section" aria-label="Queue summary" aria-busy={result.loading} sx={{mb:3}}>
   {d&&d.cases.outcomes.stale!=='0'&&<Button onClick={()=>onSelect('stale')} sx={{mb:1}}>{d.cases.outcomes.stale} {d.cases.outcomes.stale==='1'?'invoice needs':'invoices need'} reanalysis</Button>}
  {result.error&&<Alert severity="warning" action={<Button onClick={()=>setRetry(n=>n+1)}>Retry summary</Button>}>Summary unavailable.{result.error.correlation&&` Reference: ${result.error.correlation}`}</Alert>}
  <Box className="queue-stats">
   {['Invoices in scope','Auto-cleared','Review required','Amount under review'].map((title,i)=>{const filter=['all','clear','review','review'][i],Icon=icons[i];return <Button className={'queue-stat'+(selected===filter?' selected':'')} key={title} aria-pressed={selected===filter} onClick={()=>onSelect(filter)}>
    <span className="queue-stat-top">{title}<Icon aria-hidden="true" sx={{fontSize:17}}/></span><span className={'queue-stat-value value-'+i}>{values[i]??(result.loading?'Loading…':'Unavailable')}</span><span className="queue-stat-help">{help[i]}</span>
   </Button>})}
  </Box>
  <Box component="details" className="queue-summary-details"><Typography component="summary" variant="caption">Summary scope and coverage</Typography><Typography variant="caption" component="p">Scope: {batch?`Batch ${batch}`:'Organization'}{d?` · Observed ${d.scope.observed_at}`:''}. Summary and table are separate live reads. {d&&`${d.cases.processing.completed} completed processing.`} {m&&`Invoice value, not discrepancy · ${m.included_case_count} included of ${m.eligible_case_count} eligible; ${m.excluded_case_count} excluded. Missing amount: ${m.missing_amount_count}; missing currency: ${m.missing_currency_count}`}</Typography></Box>
 </Box>
}
