import { useCallback, useEffect, useRef, useState } from 'react'
import { Alert, Box, Button, Paper, Stack, Typography } from '@mui/material'
import AutoAwesomeOutlined from '@mui/icons-material/AutoAwesomeOutlined'
import CallMadeOutlined from '@mui/icons-material/CallMadeOutlined'
import CallReceivedOutlined from '@mui/icons-material/CallReceivedOutlined'
import TollOutlined from '@mui/icons-material/TollOutlined'
import RefreshOutlined from '@mui/icons-material/RefreshOutlined'
import DescriptionOutlined from '@mui/icons-material/DescriptionOutlined'
import LinkOutlined from '@mui/icons-material/LinkOutlined'
import ChatBubbleOutline from '@mui/icons-material/ChatBubbleOutlined'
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
  return <Paper component="section" aria-label="AI usage" variant="outlined" sx={{p:2.5,mb:3,background:"linear-gradient(135deg, #faf9ff, #fff 55%)",borderTop:"3px solid #8a79c9"}}>
    <Stack direction="row" sx={{justifyContent:'space-between',alignItems:'center',gap:2,flexWrap:'wrap'}}><Stack direction="row" spacing={1.5} sx={{alignItems:"center"}}><Box sx={{display:"grid",placeItems:"center",width:42,height:42,borderRadius:2,bgcolor:"#eee9fb",color:"#6851a5"}}><AutoAwesomeOutlined/></Box><Typography variant="h2">AI usage</Typography></Stack><Button startIcon={<RefreshOutlined/>} disabled={loading} onClick={()=>void refresh()}>Refresh AI usage</Button></Stack>
    {failed?<Alert severity="info">AI usage is unavailable. Refresh to try again.</Alert>:!data?<Typography role="status">Loading AI usage…</Typography>:<>
      <Box sx={{display:'grid',gridTemplateColumns:{xs:'repeat(2,minmax(0,1fr))',md:'repeat(4,minmax(0,1fr))'},gap:1.5,my:2.5}}>
        {([
          ['LLM call attempts',data.call_count,AutoAwesomeOutlined,'#6851a5','#f1edfb'],
          ['Input tokens',data.input_tokens,CallReceivedOutlined,'#3859a5','#edf2ff'],
          ['Output tokens',data.output_tokens,CallMadeOutlined,'#247a78','#eaf6f5'],
          ['Total tokens',data.total_tokens,TollOutlined,'#946020','#fcf4e6'],
        ] as const).map(([label,value,Icon,color,bg])=><Box key={label} sx={{p:1.75,borderRadius:2,bgcolor:bg,border:'1px solid',borderColor:color+'25',minWidth:0}}>
          <Icon sx={{color,fontSize:22,mb:1}}/>
          <Typography variant="body2" color="text.secondary">{label}{partial&&label!=='LLM call attempts'?' (known)':''}</Typography>
          <Typography sx={{fontWeight:600,fontSize:{xs:'1.35rem',sm:'1.6rem'},color,fontVariantNumeric:'tabular-nums',overflowWrap:'anywhere',mt:.5}}>{number(value)}</Typography>
        </Box>)}
      </Box>
      <Stack direction={{xs:'column',sm:'row'}} sx={{gap:1,flexWrap:'wrap'}}>
        {data.stages.map(s=>{const Icon=s.stage==='matching'?LinkOutlined:s.stage==='extraction'?DescriptionOutlined:ChatBubbleOutline;return <Stack key={s.stage} direction="row" spacing={1} sx={{alignItems:"center",px:1.5,py:1,bgcolor:'#f6f8fb',border:'1px solid #e1e7ef',borderRadius:2}}><Icon sx={{fontSize:18,color:'#687992'}}/><Typography variant="body2">{s.stage[0].toUpperCase()+s.stage.slice(1)}: {number(s.call_count)} calls · {number(s.input_tokens+s.output_tokens)}{s.unknown_usage_calls?' known':''} tokens</Typography></Stack>})}
      </Stack>
      {partial&&<Alert severity="info" sx={{mt:1}}>{number(data.unknown_usage_calls)} call attempts have unknown token usage.{data.unconfirmed_calls?` ${number(data.unconfirmed_calls)} attempts have no confirmed response and may not have reached the provider.`:''}</Alert>}
      <Typography variant="caption" color="text.secondary" sx={{display:'block',mt:1}}>Includes retries and earlier analyses of this batch. Cached results count once. Updates every 10 seconds while this page is visible.</Typography>
    </>}
  </Paper>
}
