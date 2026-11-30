import {Box,Typography,useMediaQuery} from '@mui/material'
import {stageIds,terminal,type Progress,type Stage} from './api'
import {stages,states} from './stages'
function StageBadge({stage,finished}:{stage:Stage|undefined;finished:boolean}) {
 if(!stage)return null
 const counts=[stage.running?`${stage.running} ${finished?'last observed running':'active'}`:'',stage.failed?`${stage.failed} failed`:'',stage.blocked?`${stage.blocked} blocked`:''].filter(Boolean).join(' · ')
 const text=stage.total===null?'Unknown':stage.state==='completed'?'Complete':stage.state==='blocked'?'Blocked':counts||(stage.queued?(finished?'Not completed':'Waiting'):'Not observed')
 return <span className={`stage-activity ${stage.state==='completed'?'done':stage.failed||stage.blocked?'error':stage.running?'working':''}`}>{text}</span>
}
export function StageCarousel({progress,paused=false,explanation=true}:{progress:Progress|undefined;paused?:boolean;explanation?:boolean}) {
 const systemReduced=useMediaQuery('(prefers-reduced-motion: reduce)'),reduced=systemReduced||paused
 const index=progress?stageIds.indexOf(progress.active_stage):0
 const active=stages[index]
 const completed=progress?.stages[index].state==='completed'
 const final=!!progress&&terminal(progress)&&index===4
 const floating=!!progress&&!completed&&progress.stages[index].state==='running'&&progress.processing==='running'&&progress.observation==='available'&&!reduced
 return <>
  <Box className="processing-carousel" role="group" aria-label="Processing stages" sx={{position:'relative',height:164,overflow:'hidden',my:0,maskImage:'linear-gradient(to right,transparent,#000 10%,#000 90%,transparent)'}}>
   <Box sx={{position:'absolute',left:'50%',top:18,display:'flex',gap:'calc(var(--stage-stride) - 100px)',transform:`translateX(calc(-50px - ${index} * var(--stage-stride)))`,transition:reduced?'none':'transform 1.4s cubic-bezier(.22,.8,.25,1)'}}>
    {stages.map(({Icon,label,color,bg},i)=><Box key={label} role="group" aria-label={progress?`${label}: ${progress.stages[i].state}; ${progress.stages[i].completed} completed, ${progress.stages[i].running} running, ${progress.stages[i].failed} failed, ${progress.stages[i].blocked??'unavailable'} blocked ${progress.stages[i].unit}; total ${progress.stages[i].total??'unavailable'}`:label} aria-current={i===index?'step':undefined} sx={{width:100,flex:'none',textAlign:'center',opacity:1,transform:`scale(${i===index?1:.78})`,transition:reduced?'none':'opacity 1.4s ease, transform 1.4s cubic-bezier(.22,.8,.25,1)'}}>
     <Box sx={{width:64,height:64,mx:'auto',display:'grid',placeItems:'center',borderRadius:'17px',border:'1px solid',borderColor:color+'45',background:`linear-gradient(145deg,#fff,${bg})`,color,opacity:i===index?1:.6,transition:reduced?'none':'opacity 1.4s ease',boxShadow:`0 12px 24px ${color}26,0 3px 7px #15293408`,animation:floating&&i===index?'progress-float 4s ease-in-out infinite':'none','@keyframes progress-float':{'0%,100%':{translate:'0 0'},'50%':{translate:'0 -5px'}}}}><Icon aria-hidden sx={{fontSize:32}}/></Box>
     <Typography variant="caption" component="span" sx={{display:'block',mt:1,fontWeight:i===index?600:400,color:i===index?'text.primary':'text.secondary',lineHeight:1.4}}>{label}</Typography>
    <StageBadge stage={progress?.stages[i]} finished={!!progress&&terminal(progress)}/></Box>)}
   </Box>
  </Box>
  {explanation&&<Box sx={{textAlign:'center'}}>
   {progress&&terminal(progress)&&!final&&<Typography variant="caption" color="text.secondary">Processing finished · {progress.processing==='completed'?'Reviewing stage results':'Reviewing stage results'}</Typography>}
   <Typography component="h3" variant="h6">{final?states[progress!.processing]:active.label}</Typography>
   <Typography color="text.secondary" variant="body2">{final?'Open cases to review the results.':completed?'Completed.':progress?.stages[index].state==='unavailable'?'Stage details were not observed.':progress?.stages[index].state==='failed'?'This stage did not complete successfully.':progress?.stages[index].state==='blocked'?'This stage was blocked by an earlier failure.':progress?.stages[index].state==='queued'?(terminal(progress)?'Stage details were not observed.':'Waiting for invoices to start this stage.'):active.text}</Typography>
  </Box>}
 </>
}
