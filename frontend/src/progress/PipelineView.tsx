import {Alert,Box,Button,Checkbox,FormControlLabel,Typography,useMediaQuery} from '@mui/material'
import Check from '@mui/icons-material/Check'
import ShieldOutlined from '@mui/icons-material/ShieldOutlined'
import FactCheckOutlined from '@mui/icons-material/FactCheckOutlined'
import AccessTime from '@mui/icons-material/AccessTime'
import WarningAmber from '@mui/icons-material/WarningAmber'
import type {CSSProperties} from 'react'
import {type Entry,useProgress} from './context'
import {stageIds,terminal,type Execution,type Progress} from './api'
import {StageCarousel} from './StageCarousel'
import {StageIllustration} from './StageIllustration'
import {stages,states} from './stages'
import './pipeline.css'

const nouns=['validation','extraction','matching','reconciliation','outcome preparation']
export function RequestDistribution({execution,stale=false}:{execution:Execution|undefined;stale?:boolean}){
 const e=execution,parts=[['pending','Queued'],['running','Running'],['completed','Completed'],['failed','Failed']] as const
 const css=(key:string)=>key==='pending'?'queued':key
 return <section className="pipeline-workload" aria-label="Analysis request workload"><div className="workload-title"><h3>Analysis requests</h3><span>{e?`${e.total.toLocaleString()} total`:'Total unavailable'}</span></div>
  <div className="workload-stats">{parts.map(([key,label])=><div key={key} className={`workload-stat ${css(key)} ${e?.failed?'has-failures':''}`}><strong>{e?e[key].toLocaleString():'—'}</strong><span>{label}</span></div>)}</div>
  {e&&e.total>0&&<><div className="request-strip" role="img" aria-label={`Request distribution: ${e.completed} completed, ${e.running} running, ${e.failed} failed, ${e.pending} queued`}>{(['completed','running','failed','pending'] as const).filter(k=>e[k]>0).map(key=><span key={key} className={css(key)} style={{flexGrow:e[key],flexBasis:0}}/>)}</div>
   {e.total<=30&&<div className="request-tiles" aria-hidden="true">{(['completed','running','failed','pending'] as const).flatMap(key=>Array.from({length:e[key]},(_,i)=><span key={`${key}-${i}`} className={`request-tile ${css(key)}`}/>))}</div>}</>}
  <p className="cohort-caption">{!e?'Request totals are unavailable.':e.total===0?'No requests in this submission.':e.total<=30?'Each tile represents one analysis request.':'Aggregated requests keep large batches readable.'} {e&&e.total>0?'Workload distribution, not a time estimate.':''}{stale?' Counts are last observed.':''}</p>
  <div className="outcome-metrics"><div><strong>{e?.accepted?.toLocaleString()??'—'}</strong><span>Accepted outcomes</span></div><div><strong>{e?.outcome_pending?.toLocaleString()??'—'}</strong><span>Awaiting an outcome</span></div></div>
 </section>
}
export function PipelineView({entry,displayed,paused,onPause}:{entry:Entry;displayed:Progress|undefined;paused:boolean;onPause:(paused:boolean)=>void}){
 const runtime=useProgress()!,live=entry.progress,e=entry.execution,p=displayed
 const reduced=useMediaQuery('(prefers-reduced-motion: reduce)'),motionOff=reduced||paused
 const index=p?stageIds.indexOf(p.active_stage):0,stage=p?.stages[index],meta=stages[index]
 const finished=!!live&&terminal(live),recap=finished&&index<4
 const stageReadError=!!entry.reads?.stages?.error||!!entry.error,executionError=!!entry.reads?.execution?.error
 const missingStage=stageReadError||!p||p.observation==='unavailable'
 const stalled=live?.observation==='stalled'
 const running=!motionOff&&!missingStage&&!stalled&&live?.processing==='running'&&stage?.state==='running'
 const caption=recap?(stage?.state==='completed'?'Completed stage recap':'Processing finished · stage recap'):stage?.state==='completed'?'Completed stage':stage?.state==='blocked'?'Blocked by an earlier failure':!p?'Stage details unavailable':missingStage?'Last observed stage':stage?.state==='queued'?'Waiting for this stage':'Current stage'
 const explanation=recap?'Processing finished · Reviewing stage results':finished?'Open cases to review the results.':stage?.state==='completed'?(index===0?'All included files were checked before analysis began.':'Completed.'):stage?.state==='blocked'?'This stage cannot start for the blocked requests.':stage?.state==='failed'?'This stage did not complete successfully.':missingStage?'Detailed stage activity is unavailable. Showing the last observed stage.':stage?.state==='queued'?'Waiting for requests to start this stage.':meta.text
 const o=entry.outcomes,summaryStale=entry.reads?.outcomes?.error,summaryMismatch=!!o&&e?.accepted!==undefined&&o.accepted!==e.accepted
 const summaryStatus=entry.reads?.outcomes?.unsupported?'Accepted-run categories are unavailable on this deployment.':summaryStale?'Accepted-run outcome summary could not be refreshed. Showing last observed categories when available.':summaryMismatch?'Accepted-run summary is updating; observations have different coverage.':!o?'Accepted-run outcome categories are pending.':o.unavailable?`${o.unavailable} accepted outcome categories are unavailable.`:''
 return <div className={`pipeline ${motionOff?'motion-off':''}`} style={{'--scene-color':meta.color,'--scene-soft':meta.bg} as CSSProperties}>
  <div className="pipeline-live"><div><strong>{live?(finished?states[live.processing]:live.processing==='queued'?'Queued for analysis':stages[stageIds.indexOf(live.active_stage)].label):'Progress pending'}</strong><small>{e?`${e.completed} of ${e.total.toLocaleString()} requests finished execution · ${e.running} running`:'Recorded execution totals are unavailable.'}{executionError?' · Last observed':''}</small></div><span className={`pipeline-freshness ${missingStage||executionError||stalled?'warning':''}`}>{missingStage||executionError?<WarningAmber/>:stalled?<AccessTime/>:<Check/>}{executionError?'Updates unavailable':missingStage?'Stage updates unavailable':stalled?'No recent progress':'Updates available'}</span></div>
  <StageCarousel progress={p} paused={motionOff} explanation={false}/>
  {missingStage&&<Alert severity="warning" sx={{mb:2}}>Stage progress could not be refreshed. {executionError?'Execution counts are last observed; this does not indicate completion.':'Recorded execution totals remain readable; stage detail is unavailable.'}</Alert>}
  {stalled&&<Alert severity="info" sx={{mb:2}}>No recent stage advancement; work may still be running.</Alert>}
  {!!e&&(e.failed>0||(e.invalid??0)>0)&&<Alert severity="warning" sx={{mb:2}}>{e.failed} failed request{e.failed===1?'':'s'} · {e.invalid??0} results could not be accepted. {finished?'Processing has finished with failures.':'Other requests may continue.'}</Alert>}
  <div className="pipeline-grid"><section className="pipeline-scene-panel" aria-label={`${meta.label} illustration`}>
   <StageIllustration stage={stageIds[index]} running={!!running} done={finished&&live?.processing==='completed'}/>
   <div className="processing-explanation"><p className="cohort-caption">{caption}</p><h3>{finished&&index===4?states[live!.processing]:meta.label}</h3><p>{explanation}</p>{recap&&stage?.state==='completed'&&<p>Completed.</p>}
    {finished&&index===4&&o&&<div className="pipeline-result" aria-label="Recorded accepted run outcomes">{o.unavailable===o.accepted&&o.accepted>0?<span>Outcome categories unavailable</span>:<><span>{o.auto_cleared} {o.unavailable?'known auto-cleared':'auto-cleared'}</span><span>{o.review_required} {o.unavailable?'known review-required':'need review'}</span>{o.human_resolved>0&&<span>{o.human_resolved} human-resolved</span>}</>}{o.unavailable>0&&<span>{o.unavailable} categories unknown</span>}</div>}
   </div>
  </section><RequestDistribution execution={e} stale={executionError}/></div>
  {summaryStatus&&<Typography variant="body2" sx={{mt:1}}>{summaryStatus}</Typography>}
  {o&&finished&&<Typography className="outcome-asof" variant="caption" component="p" sx={{mt:1}}>Recorded accepted run outcomes · {new Date(o.observed_at).toLocaleString()}{summaryStale?' · Last observed':''}. Current case review may have changed.</Typography>}
  <section className="pipeline-activity"><h3>{executionError?'Last observed batch activity':'Batch activity'}</h3><div className="activity-items"><span className="activity-item"><ShieldOutlined/>{live?`${stageReadError?'Last observed: ':''}${live.files.ready} of ${live.files.included} source files ready`:'File readiness unavailable'}</span><span className="activity-item"><FactCheckOutlined/>{e?.accepted===undefined?'Accepted outcomes unavailable':`${e.accepted} outcomes available`}</span><span className="activity-item"><AccessTime/>{e?`${e.outcome_pending} awaiting an outcome`:'Outcome state unavailable'}</span></div></section>
  <FormControlLabel sx={{mt:1}} control={<Checkbox size="small" checked={paused} onChange={(_,value)=>onPause(value)}/>} label={<Typography variant="body2">Pause motion{reduced?' · system reduced motion is enabled':''}</Typography>}/>
  <Box component="details" className="pipeline-details"><Typography component="summary" variant="body2">Processing details</Typography>
   {p?.stages.some(s=>s.running>0)&&<p>{p.stages.filter(s=>s.running>0).map(s=>`${s.running} of ${s.total??'an unavailable total'} ${s.unit} in ${nouns[stageIds.indexOf(s.stage)]}`).join('; ')}.</p>}
   {p?.progress_version==='batch-progress-v1'&&<p>Legacy stage telemetry: blocked participant counts are unavailable. Queued-looking stage details may include work prevented by an earlier failure.</p>}
   {p?.stages.some(s=>s.total===null)&&<p>Some stage totals are unavailable. File and request counts describe separate cohorts.</p>}
   {p&&<p>{p.files.ready} of {p.files.included} included files with security checks complete · {p.files.pending} pending · {p.files.failed} failed · {p.files.excluded} excluded. Intake checks may have finished before analysis started.</p>}
   {e&&<p>{e.pending} pending · {e.running} running · {e.failed} failed · {e.completed} completed requests. {e.accepted===undefined?'Accepted outcomes unavailable':`${e.accepted} accepted outcomes`} · {e.outcome_pending} awaiting outcome · {e.historical??'Unavailable'} historical · {e.invalid??'Unavailable'} invalid · {e.superseded} superseded.</p>}
   {!!p&&<p>{p.stages.filter(s=>s.blocked).map(s=>`${stages[stageIds.indexOf(s.stage)].label}: ${s.blocked} blocked ${s.unit}`).join('; ')}</p>}
   {p&&<p>Last stage progress: {p.last_progress_at?new Date(p.last_progress_at).toLocaleString():'Unavailable'}. Last observation: {p.observed_at?new Date(p.observed_at).toLocaleString():'Unavailable'}.</p>}
   <p>Execution totals last retrieved: {entry.reads?.execution?.receivedAt?new Date(entry.reads.execution.receivedAt).toLocaleString():'Unavailable'}.</p>
   <p>Processing completion and human review completion are separate. Reconciliation clearance never authorizes payment.</p>
  </Box>
  <Box component="details" className="pipeline-details" open={runtime.activityOpen} onToggle={event=>{if(event.currentTarget.open!==runtime.activityOpen)runtime.setActivityOpen(event.currentTarget.open)}}><Typography component="summary" variant="body2">Request activity</Typography>
   {runtime.activityOpen&&<>
    {entry.reads?.activity?.error&&<p>Request activity {entry.reads.activity.unsupported?'is unavailable on this deployment.':'could not be refreshed. Last observed rows are retained.'}</p>}
    {!entry.activity&&!entry.reads?.activity?.error&&<p>Loading recorded request activity…</p>}
    {entry.activity&&<><table><caption>Selected-submission observations · not a chronological event history</caption><thead><tr><th>Request</th><th>Observed stages</th><th>Execution / reason</th></tr></thead><tbody>{entry.activity.items.map(item=><tr key={item.request_id}><td>{item.request_id.slice(0,8)}</td><td>{item.observation?item.observation.stages.map(s=>`${stages[stageIds.indexOf(s.stage)].label}: ${s.state}`).join('; '):'Stage observation unavailable'}</td><td>{item.processing??'Unavailable'}{item.reason?` · ${item.reason.replaceAll('_',' ')}`:''}{item.observation&&<><br/>{new Date(item.observation.last_progress_at).toLocaleString()}</>}</td></tr>)}</tbody></table>{entry.activity.items.length===0&&<p>No request observations on this page.</p>}</>}
    {runtime.activityCursor&&<Button onClick={runtime.activityFirst}>First requests</Button>}{entry.activity?.next_cursor&&<Button onClick={runtime.activityMore}>More requests</Button>}
   </>}
  </Box>
  <Button size="small" onClick={runtime.refresh} sx={{mt:1}}>Refresh progress</Button>
 </div>
}
