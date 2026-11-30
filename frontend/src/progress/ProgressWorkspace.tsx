import {useEffect,useRef,useState} from 'react'
import {Box,Button,Dialog,DialogActions,DialogContent,DialogTitle,FormControl,InputLabel,IconButton,MenuItem,Select,Stack,Typography} from '@mui/material'
import {Link} from 'react-router'
import CloseOutlined from '@mui/icons-material/CloseOutlined'
import {useProgress} from './context'
import {useStageDwell} from './useStageDwell'
import {stageIds,terminal} from './api'
import {stages,states} from './stages'
import {PipelineView} from './PipelineView'
export {StageCarousel} from './StageCarousel'

export function ProgressWorkspace(){
 const runtime=useProgress()!
 const entry=runtime.selected?runtime.entries[runtime.selected]:undefined
 const incoming=entry?.error&&entry.progress?{...entry.progress,observation:"unavailable" as const}:entry?.progress
 const displayed=useStageDwell(incoming,runtime.dialog)
 const banner=useRef<HTMLButtonElement>(null),trigger=useRef<HTMLElement|null>(null)
 const [motion,setMotion]=useState<{key:string|null;paused:boolean}>({key:null,paused:false})
 const paused=motion.key===runtime.selected&&motion.paused
 const prior=useRef(runtime.dialog)
 useEffect(()=>{
  if(runtime.dialog&&!prior.current)trigger.current=document.activeElement as HTMLElement
  if(!runtime.dialog&&prior.current){const target=trigger.current?.isConnected?trigger.current:banner.current;target?.focus()}
  prior.current=runtime.dialog
 },[runtime.dialog])
 if(!entry)return runtime.discoveryError?<Typography role="status" aria-label="Batch progress unavailable" variant="body2" sx={{mb:2}}>Batch progress discovery is unavailable. Open a batch to inspect its recorded state.</Typography>:null
 const p=displayed,e=entry.execution
 const status=p?states[p.processing]:'Progress pending'
 const meaningful=incoming?`${incoming.active_stage}:${incoming.processing}:${incoming.observation}`:'pending'

 return <>
  <Box component="section" aria-label="Batch processing" sx={{p:2,mb:3,border:'1px solid',borderColor:'divider',borderRadius:2,bgcolor:'background.paper',overflowWrap:'anywhere'}}>
   <Stack direction="row" sx={{alignItems:'center',justifyContent:'space-between',gap:1,flexWrap:'wrap'}}>
    <Box><Typography variant="subtitle2">Batch {entry.ref.batch_id.slice(0,8)} · {status}</Typography><Typography variant="body2" color="text.secondary">{p&&terminal(p)?<>Status of this batch run. <Link to={`/review?batch_id=${entry.ref.batch_id}`}>View current invoice results</Link></>:entry.progress?stages[stageIds.indexOf(entry.progress.active_stage)].label:'Stage details are unavailable.'}</Typography></Box>
    {e&&<Typography variant="body2">{e.pending} queued · {e.running} running · {e.completed} completed · {e.failed} failed · {e.accepted??'Unavailable'} accepted outcomes</Typography>}
    <Button ref={banner} onClick={()=>runtime.select(entry.ref,true)}>View progress</Button>
   </Stack>
   {(runtime.items.length>1||runtime.items.some(i=>i.ref.submission_id!==runtime.selected))&&<FormControl size="small" sx={{mt:1,width:'100%',maxWidth:360}}><InputLabel id="progress-batch-label">Active batch</InputLabel><Select labelId="progress-batch-label" label="Active batch" value={runtime.items.some(i=>i.ref.submission_id===runtime.selected)?runtime.selected:''} onChange={event=>{const selected=runtime.entries[String(event.target.value)];if(selected)runtime.select(selected.ref)}}>{runtime.items.map(i=><MenuItem key={i.ref.submission_id} value={i.ref.submission_id}>Batch {i.ref.batch_id.slice(0,8)}</MenuItem>)}</Select></FormControl>}
   {runtime.paged&&<Button onClick={runtime.first}>First active batches</Button>}
   {runtime.next&&<Button onClick={runtime.more}>More active batches</Button>}
   {runtime.discoveryError&&<Typography variant="caption">Active batch discovery is unavailable. Last observed information is retained.</Typography>}
   {p&&terminal(p)&&<Button onClick={runtime.dismiss}>Dismiss progress</Button>}
  </Box>
  <Dialog open={runtime.dialog} onClose={runtime.close} fullWidth maxWidth="md" sx={{'& .MuiDialog-paper':{m:1.5,width:'calc(100% - 24px)',maxWidth:920,maxHeight:'94dvh',overflow:'hidden'}}} aria-labelledby="progress-title" disableRestoreFocus>
   <DialogTitle id="progress-title" sx={{display:'flex',alignItems:'center',justifyContent:'space-between',fontSize:18}}>Batch processing<IconButton aria-label="Close progress" onClick={runtime.close} size="small"><CloseOutlined fontSize="small"/></IconButton></DialogTitle>
   <DialogContent sx={{position:'relative',minHeight:0,overscrollBehavior:'contain',overflowWrap:'anywhere',bgcolor:'#f2f6fb',px:{xs:1.75,sm:3}}}>
    <Typography variant="body2">You can continue browsing while processing runs.</Typography>
    <PipelineView entry={entry} displayed={p} paused={paused} onPause={value=>setMotion({key:runtime.selected,paused:value})}/>
    {/* Explicit pixels: MUI interprets numeric width/height 1 as 100%. */}
    <Typography role="status" aria-live="polite" sx={{position:'absolute',top:0,left:0,width:'1px',height:'1px',p:0,m:0,whiteSpace:'nowrap',overflow:'hidden',clipPath:'inset(50%)'}} key={meaningful}>{status}{p?.observation==='stalled'?' · No recent stage advancement; work may still be running.':p?.observation==='unavailable'?' · Observation unavailable.':''}</Typography>
   </DialogContent>
   <DialogActions sx={{flexWrap:'wrap',gap:1}}><Button variant="contained" sx={{mr:'auto'}} component={Link} to={`/review?batch_id=${entry.ref.batch_id}`} onClick={runtime.close}>View cases</Button><Button onClick={runtime.close}>Continue browsing</Button></DialogActions>
  </Dialog>
 </>
}
