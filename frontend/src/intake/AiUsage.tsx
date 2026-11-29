import { useCallback, useEffect, useRef, useState } from 'react'
import { Alert, Box, Button, Paper, Stack, Typography } from '@mui/material'
import { type BatchUsage, type IntakeClient } from './api'

export function AiUsage({client,batchId,signal}:{client:IntakeClient;batchId:string;signal:AbortSignal}) {
  const [data,setData]=useState<BatchUsage|null>(null)
  const [failed,setFailed]=useState(false)
  const [loading,setLoading]=useState(false)
  const serial=useRef(0)
  const refresh=useCallback(async()=>{
    const current=++serial.current
    setLoading(true)
    try {const value=await client.usage(batchId);if(!signal.aborted&&serial.current===current){setData(value);setFailed(false)}}
    catch {if(!signal.aborted&&serial.current===current){setData(null);setFailed(true)}}
    finally {if(!signal.aborted&&serial.current===current)setLoading(false)}
  },[client,batchId,signal])
  useEffect(()=>{
    let stopped=false;let timer:ReturnType<typeof setTimeout>|undefined
    const poll=async()=>{if(stopped||signal.aborted)return;if(document.visibilityState!=='hidden')await refresh();if(!stopped&&!signal.aborted)timer=setTimeout(()=>void poll(),10_000)}
    void poll()
    // Invalidate outstanding reads; this ref is a request counter, not a DOM ref.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    return()=>{stopped=true;clearTimeout(timer);serial.current++}
  },[refresh,signal])
  const number=(n:number)=>n.toLocaleString()
  const partial=!!data?.unknown_usage_calls
  return <Paper component="section" aria-label="AI usage" variant="outlined" sx={{p:2.5,mb:3}}>
    <Stack direction="row" sx={{justifyContent:'space-between',alignItems:'center',gap:2,flexWrap:'wrap'}}><Typography variant="h2">AI usage</Typography><Button disabled={loading} onClick={()=>void refresh()}>Refresh AI usage</Button></Stack>
    {failed?<Alert severity="info">AI usage is unavailable. Refresh to try again.</Alert>:!data?<Typography role="status">Loading AI usage…</Typography>:<>
      <Stack direction={{xs:'column',sm:'row'}} sx={{gap:{xs:1,sm:4},my:2}}>
        {([['LLM call attempts',data.call_count],['Input tokens',data.input_tokens],['Output tokens',data.output_tokens],['Total tokens',data.total_tokens]] as const).map(([label,value])=><Box key={label}><Typography variant="body2" color="text.secondary">{label}{partial&&label!=='LLM call attempts'?' (known)':''}</Typography><Typography sx={{fontWeight:600,fontSize:'1.4rem'}}>{number(value)}</Typography></Box>)}
      </Stack>
      {data.stages.map(s=><Typography key={s.stage} variant="body2">{s.stage[0].toUpperCase()+s.stage.slice(1)}: {number(s.call_count)} calls · {number(s.input_tokens+s.output_tokens)}{s.unknown_usage_calls?' known':''} tokens</Typography>)}
      {partial&&<Alert severity="info" sx={{mt:1}}>{number(data.unknown_usage_calls)} call attempts have unknown token usage.{data.unconfirmed_calls?` ${number(data.unconfirmed_calls)} attempts have no confirmed response and may not have reached the provider.`:''}</Alert>}
      <Typography variant="caption" color="text.secondary" sx={{display:'block',mt:1}}>Includes retries and earlier analyses of this batch. Cached results count once. Updates every 10 seconds while this page is visible.</Typography>
    </>}
  </Paper>
}
