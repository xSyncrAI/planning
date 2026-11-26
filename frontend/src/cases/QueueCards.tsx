import {useEffect,useState} from 'react'
import {Alert,Box,Button,Typography} from '@mui/material'
import {createSummaryClient,SummaryError,type Summary} from '../overview/api'
export function QueueCards({org,batch,query,refresh,unauthorized,denied,onSelect}:{org:string;batch:string|null;query:URLSearchParams;refresh:number;unauthorized:()=>void;denied:()=>void;onSelect:(value:string)=>void}) {
 const [result,setResult]=useState<{data:Summary|null;error:SummaryError|null;loading:boolean}>({data:null,error:null,loading:true})
 const [retry,setRetry]=useState(0)
 useEffect(()=>{
  const controller=new AbortController()
  // eslint-disable-next-line react-hooks/set-state-in-effect -- Reset this independent request before retrying.
  setResult({data:null,error:null,loading:true})
  void createSummaryClient(org,controller.signal,unauthorized).read(batch).then(data=>{if(!controller.signal.aborted)setResult({data,error:null,loading:false})}).catch(e=>{if(!controller.signal.aborted){if(e instanceof SummaryError&&e.status===403)denied();setResult({data:null,error:e instanceof SummaryError?e:new SummaryError(),loading:false})}})
  return()=>controller.abort()
 },[org,batch,refresh,retry,unauthorized,denied])
 const d=result.data,m=d?.amount_under_review
 const selected=query.get('cohort')==='review_required'?'review':query.get('status')==='auto_cleared'?'clear':!query.has('status')&&!query.has('cohort')?'all':''
 const values=[d?.cases.total,d?.cases.outcomes.auto_cleared,d?.review_required.count,m?(m.eligible_case_count==='0'?'No invoice value under review':m.currencies.length?m.currencies.map(c=>`${c.amount} ${c.currency}`).join(' · '):'Value unavailable'):undefined]
 const help=[d?`Total created invoice cases · ${d.cases.processing.completed} completed processing`:'Total created invoice cases','Current accepted clearance','Includes awaiting information',m?`Invoice value, not discrepancy · ${m.included_case_count} included of ${m.eligible_case_count} eligible; ${m.excluded_case_count} excluded. Missing amount: ${m.missing_amount_count}; missing currency: ${m.missing_currency_count}`:'Invoice value, not discrepancy']
 return <Box component="section" aria-label="Queue summary" aria-busy={result.loading} sx={{mb:3}}>
  <Typography variant="body2" sx={{mb:1}}>Scope: {batch?`Batch ${batch}`:'Organization'}{d?` · Observed ${d.scope.observed_at}`:''}. Summary and table are separate live reads.</Typography>
  {result.error&&<Alert severity="warning" action={<Button onClick={()=>setRetry(n=>n+1)}>Retry summary</Button>}>Summary unavailable.{result.error.correlation&&` Reference: ${result.error.correlation}`}</Alert>}
  <Box sx={{display:'grid',gridTemplateColumns:{xs:'1fr',sm:'repeat(2,minmax(0,1fr))',lg:'repeat(4,minmax(0,1fr))'},gap:2}}>
   {['Invoices processed','Auto-cleared','Review required','Amount under review'].map((title,i)=>{const filter=['all','clear','review','review'][i];return <Button key={title} aria-pressed={selected===filter} onClick={()=>onSelect(filter)} variant="outlined" sx={{display:'block',textAlign:'left',p:2,minWidth:0,overflowWrap:'anywhere',borderWidth:selected===filter?2:1,bgcolor:selected===filter?'action.selected':'background.paper','&:focus-visible':{outline:'3px solid',outlineColor:'primary.main',outlineOffset:3}}}>
    <Typography component="span" sx={{display:'block',fontWeight:600}}>{title}</Typography><Typography component="span" sx={{display:'block',fontSize:'1.5rem',my:1}}>{values[i]??(result.loading?'Loading…':'Unavailable')}</Typography><Typography component="span" variant="caption" sx={{display:'block',color:'text.secondary'}}>{help[i]}</Typography>
   </Button>})}
  </Box>
 </Box>
}
