import {useEffect,useRef} from 'react'
import {Alert,Box,Button,Dialog,DialogActions,DialogContent,DialogTitle,FormControl,InputLabel,MenuItem,Select,Stack,Typography,useMediaQuery} from '@mui/material'
import ShieldOutlined from '@mui/icons-material/ShieldOutlined'
import DocumentScannerOutlined from '@mui/icons-material/DocumentScannerOutlined'
import LinkOutlined from '@mui/icons-material/LinkOutlined'
import BalanceOutlined from '@mui/icons-material/BalanceOutlined'
import FactCheckOutlined from '@mui/icons-material/FactCheckOutlined'
import {Link} from 'react-router'
import {useProgress} from './context'
import {useStageDwell} from './useStageDwell'
import {stageIds,terminal,type Progress} from './api'

const stages=[
 {label:'Validate evidence',text:'Checking supported files and preparing source references.',color:'#146b65',bg:'#effaf7',Icon:ShieldOutlined},
 {label:'Extract invoice fields',text:'Reading invoice values and retaining their source citations.',color:'#3859a5',bg:'#f0f4ff',Icon:DocumentScannerOutlined},
 {label:'Match supporting records',text:'Connecting suppliers, purchase orders and receipts; ambiguity stays unresolved.',color:'#7951a0',bg:'#f7f0ff',Icon:LinkOutlined},
 {label:'Run reconciliation checks',text:'Comparing prices, quantities, arithmetic and required evidence.',color:'#a9472c',bg:'#fff4ed',Icon:BalanceOutlined},
 {label:'Prepare outcomes',text:'Validating results and recording application outcomes for review.',color:'#246d51',bg:'#eefaf0',Icon:FactCheckOutlined},
]
const nouns=['validation','extraction','matching','reconciliation','outcome preparation']
const states={queued:'Queued',running:'Processing',completed:'Processing completed',partial_failure:'Processing completed with failures',failed:'Processing failed'}
export function StageCarousel({progress}:{progress:Progress|undefined}) {
 const reduced=useMediaQuery('(prefers-reduced-motion: reduce)')
 const index=progress?stageIds.indexOf(progress.active_stage):0
 const active=stages[index]
 const completed=progress?.stages[index].state==='completed'
 const final=!!progress&&terminal(progress)&&index===4
 const floating=!!progress&&!completed&&progress.processing==='running'&&progress.observation==='available'&&!reduced
 return <>
  <Box role="group" aria-label="Processing stages" sx={{position:'relative',height:205,overflow:'hidden',my:2,maskImage:'linear-gradient(to right,transparent,#000 10%,#000 90%,transparent)'}}>
   <Box sx={{position:'absolute',left:'50%',top:24,display:'flex',gap:'32px',transform:`translateX(calc(-50px - ${index} * 132px))`,transition:reduced?'none':'transform 1.4s cubic-bezier(.22,.8,.25,1)'}}>
    {stages.map(({Icon,label,color,bg},i)=><Box key={label} role="group" aria-label={progress?`${label}: ${progress.stages[i].state}; ${progress.stages[i].completed} completed, ${progress.stages[i].running} running, ${progress.stages[i].failed} failed ${progress.stages[i].unit}; total ${progress.stages[i].total??'unavailable'}`:label} aria-current={i===index?'step':undefined} sx={{width:100,flex:'none',textAlign:'center',opacity:1,transform:`scale(${i===index?1:.78})`,transition:reduced?'none':'opacity 1.4s ease, transform 1.4s cubic-bezier(.22,.8,.25,1)'}}>
     <Box sx={{width:88,height:88,mx:'auto',display:'grid',placeItems:'center',borderRadius:3,border:'1px solid',borderColor:color+'45',background:`linear-gradient(145deg,#fff,${bg})`,color,opacity:i===index?1:.4,transition:reduced?'none':'opacity 1.4s ease',boxShadow:`0 12px 24px ${color}26,0 3px 7px #15293408`,animation:floating&&i===index?'progress-float 4s ease-in-out infinite':'none','@keyframes progress-float':{'0%,100%':{translate:'0 0'},'50%':{translate:'0 -5px'}}}}><Icon aria-hidden sx={{fontSize:42}}/></Box>
     <Typography variant="caption" component="span" sx={{display:'block',mt:2,fontWeight:i===index?600:400,color:i===index?'text.primary':'text.secondary',lineHeight:1.4}}>{label}</Typography>
    </Box>)}
   </Box>
  </Box>
  <Box sx={{textAlign:'center'}}>
   {progress&&terminal(progress)&&!final&&<Typography variant="caption" color="text.secondary">Processing finished · {progress.processing==='completed'?'Reviewing stage results':'Reviewing stage results'}</Typography>}
   <Typography component="h3" variant="h6">{final?states[progress!.processing]:active.label}</Typography>
   <Typography color="text.secondary" variant="body2">{final?'Open cases to review the results.':completed?'Completed.':progress?.stages[index].state==='unavailable'?'Stage details were not observed.':progress?.stages[index].state==='failed'?'This stage did not complete successfully.':progress?.stages[index].state==='blocked'?'This stage was blocked by an earlier failure.':progress?.stages[index].state==='queued'?(terminal(progress)?'Stage details were not observed.':'Waiting for invoices to start this stage.'):active.text}</Typography>
  </Box>
 </>
}
export function ProgressWorkspace(){
 const runtime=useProgress()!
 const entry=runtime.selected?runtime.entries[runtime.selected]:undefined
 const incoming=entry?.error&&entry.progress?{...entry.progress,observation:"unavailable" as const}:entry?.progress
 const displayed=useStageDwell(incoming,runtime.dialog)
 const banner=useRef<HTMLButtonElement>(null),trigger=useRef<HTMLElement|null>(null)
 const prior=useRef(runtime.dialog)
 useEffect(()=>{
  if(runtime.dialog&&!prior.current)trigger.current=document.activeElement as HTMLElement
  if(!runtime.dialog&&prior.current){const target=trigger.current?.isConnected?trigger.current:banner.current;target?.focus()}
  prior.current=runtime.dialog
 },[runtime.dialog])
 if(!entry)return runtime.discoveryError?<Typography role="status" aria-label="Batch progress unavailable" variant="body2" sx={{mb:2}}>Batch progress discovery is unavailable. Open a batch to inspect its recorded state.</Typography>:null
 const p=displayed,e=entry.execution
 const status=p?states[p.processing]:'Progress pending'
 const meaningful=p?`${p.active_stage}:${p.processing}:${p.observation}`:'pending'
 const activeCounts=p?.stages.filter(s=>s.running>0)
 return <>
  <Box component="section" aria-label="Batch processing" sx={{p:2,mb:3,border:'1px solid',borderColor:'divider',borderRadius:2,bgcolor:'background.paper',overflowWrap:'anywhere'}}>
   <Stack direction="row" sx={{alignItems:'center',justifyContent:'space-between',gap:1,flexWrap:'wrap'}}>
    <Box><Typography variant="subtitle2">Batch {entry.ref.batch_id.slice(0,8)} · {status}</Typography><Typography variant="body2" color="text.secondary">{p&&terminal(p)?<>Status of this batch run. <Link to={`/review?batch_id=${entry.ref.batch_id}`}>View current invoice results</Link></>:entry.progress?stages[stageIds.indexOf(entry.progress.active_stage)].label:'Stage details are unavailable.'}</Typography></Box>
    <Button ref={banner} onClick={()=>runtime.select(entry.ref,true)}>View progress</Button>
   </Stack>
   {(runtime.items.length>1||runtime.items.some(i=>i.ref.submission_id!==runtime.selected))&&<FormControl size="small" sx={{mt:1,width:'100%',maxWidth:360}}><InputLabel id="progress-batch-label">Active batch</InputLabel><Select labelId="progress-batch-label" label="Active batch" value={runtime.items.some(i=>i.ref.submission_id===runtime.selected)?runtime.selected:''} onChange={event=>{const selected=runtime.entries[String(event.target.value)];if(selected)runtime.select(selected.ref)}}>{runtime.items.map(i=><MenuItem key={i.ref.submission_id} value={i.ref.submission_id}>Batch {i.ref.batch_id.slice(0,8)}</MenuItem>)}</Select></FormControl>}
   {runtime.paged&&<Button onClick={runtime.first}>First active batches</Button>}
   {runtime.next&&<Button onClick={runtime.more}>More active batches</Button>}
   {runtime.discoveryError&&<Typography variant="caption">Active batch discovery is unavailable. Last observed information is retained.</Typography>}
   {p&&terminal(p)&&<Button onClick={runtime.dismiss}>Dismiss progress</Button>}
  </Box>
  <Dialog open={runtime.dialog} onClose={runtime.close} fullWidth maxWidth="sm" aria-labelledby="progress-title" disableRestoreFocus>
   <DialogTitle id="progress-title">Batch processing</DialogTitle>
   <DialogContent sx={{overflowWrap:'anywhere'}}>
    <Typography variant="body2">You can continue browsing while processing runs.</Typography>
    <StageCarousel key={entry.ref.submission_id} progress={p}/>
    <Typography role="status" aria-live="polite" sx={{position:'absolute',width:1,height:1,overflow:'hidden',clipPath:'inset(50%)'}} key={meaningful}>{p&&<Box component="span" sx={{position:'absolute',width:1,height:1,overflow:'hidden',clipPath:'inset(50%)'}}>{stages[stageIds.indexOf(p.active_stage)].label} · </Box>}{status}{p?.observation==='stalled'?' · No recent stage advancement; work may still be running.':p?.observation==='unavailable'?' · Observation unavailable.':''}</Typography>
    {(entry.error||!p||p.observation==='unavailable')&&<Alert severity="warning" sx={{mt:2}}>Stage progress could not be refreshed. Last observed state is retained; this does not indicate completion.</Alert>}
    {p?.observation==='stalled'&&<Alert severity="info" sx={{mt:2}}>No recent stage advancement; work may still be running.</Alert>}
    <Box component="details" sx={{mt:2}}>
     <Typography component="summary" variant="body2" sx={{cursor:'pointer',color:'text.secondary'}}>Processing details</Typography>
    {activeCounts&&activeCounts.length>0&&<Typography variant="body2" sx={{textAlign:'center',mt:1}}>{activeCounts.map(s=>`${s.running} of ${s.total??"an unavailable total"} ${s.unit} in ${nouns[stageIds.indexOf(s.stage)]}`).join('; ')}.</Typography>}
    {p?.stages.some(s=>s.total===null)&&<Typography variant="body2" sx={{mt:1}}>Some stage totals are unavailable. File and request counts describe separate cohorts.</Typography>}
    {p&&<Typography variant="body2" sx={{mt:2}}>{p.files.ready} of {p.files.included} included files with security checks complete · {p.files.pending} pending · {p.files.failed} failed · {p.files.excluded} excluded. Intake checks may have finished before analysis started.</Typography>}
    {e&&<Typography variant="body2" sx={{mt:1}}>{e.pending} pending · {e.running} running · {e.failed} failed · {e.completed} completed requests. {e.accepted===undefined?"Accepted outcomes unavailable":`${e.accepted} accepted outcomes`} · {e.outcome_pending} awaiting outcome · {e.historical===undefined?"Historical count unavailable":`${e.historical} historical`} · {e.invalid===undefined?"Invalid count unavailable":`${e.invalid} invalid`} · {e.superseded} superseded.</Typography>}
    {p&&<Typography variant="caption" component="p">Last stage progress: {p.last_progress_at?new Date(p.last_progress_at).toLocaleString():'Unavailable'}. Last observation: {p.observed_at?new Date(p.observed_at).toLocaleString():'Unavailable'}.</Typography>}
    <Typography variant="caption" component="p">Processing completion and human review completion are separate. Reconciliation clearance never authorizes payment.</Typography>
    </Box>
   </DialogContent>
   <DialogActions sx={{flexWrap:'wrap',gap:1}}><Button component={Link} to={`/review?batch_id=${entry.ref.batch_id}`} onClick={runtime.close}>View cases</Button><Button onClick={runtime.close}>Continue browsing</Button></DialogActions>
  </Dialog>
 </>
}
