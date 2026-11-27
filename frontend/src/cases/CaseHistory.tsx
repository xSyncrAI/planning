import {useEffect,useRef,useState} from 'react'
import {Alert,Box,Button,Paper,Stack,Tab,Tabs,Table,TableBody,TableCell,TableContainer,TableHead,TableRow,Typography} from '@mui/material'
import {humanLabel} from './checkPresentation'
import {historyReader,HistoryReadError,type Activity,type Correction,type CorrectionRecord,type HistoryPage,type RecordedValue} from './historyReads'
import {usePaginationFocus} from './paginationFocus'
import {savedReadingIntent,saveActivityIntent,registerReviewCapture,restoreReviewPosition,type ActivityIntent} from './reviewRecovery'
import type {ReadContext} from './sourceReads'

type Mode='activity'|'corrections'
type Props={org:string;caseId:string;actorId:string;context:ReadContext;unauthorized:()=>void;onRefresh:()=>void}
const focusStyle={'&:focus-visible':{outline:'2px solid',outlineColor:'primary.main',outlineOffset:4}}
const eventNames:Record<string,string>={case_created:'Case created',analysis_requested:'Analysis requested',analysis_transport_stored:'Analysis result received',analysis_accepted:'Analysis accepted',case_corrected:'Case values corrected'}
const actor=(value:string|null,you:string)=>value===null?'Actor not recorded':value===you?'Your account':'User '+value.slice(0,8)
const time=(value:string)=>new Date(value).toLocaleString(undefined,{timeZoneName:'short'})
function target(value:string){if(value==='links')return 'Evidence relationship';const line=/^lines\[[0-9a-f-]{36}\]\.([a-z_]+)$/.exec(value);if(line)return humanLabel(line[1])+' (invoice line)';return /^[a-z_]+$/.test(value)?humanLabel(value):'Recorded field'}
function valueLabel(value:RecordedValue){if(value===null)return 'No value (missing)';if(typeof value==='string')return value===''?'(Empty value)':value;if(typeof value==='number')return String(value);return humanLabel(value.state)+' relationship'}
function References({value}:{value:unknown}){return <Box component="details" sx={{mt:1}}><Typography component="summary" variant="body2">Record references</Typography><Typography component="pre" variant="caption" sx={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{JSON.stringify(value,null,2)}</Typography></Box>}

export function CaseHistory(props:Props){return <ScopedHistory key={JSON.stringify([props.org,props.caseId,props.actorId,props.context])} {...props}/>}
function ScopedHistory(props:Props){
 const [scope]=useState(()=>props)
 const [recovered]=useState(()=>savedReadingIntent(props.caseId)?.activity)
 const intent=useRef<ActivityIntent|null>(null)
 const [mode,setMode]=useState<Mode|null>(null);const [events,setEvents]=useState<HistoryPage<Activity>|null>(null);const [commands,setCommands]=useState<HistoryPage<Correction>|null>(null)
 const [record,setRecord]=useState<CorrectionRecord|null>(null);const [error,setError]=useState<string|null>(null);const [busy,setBusy]=useState(false)
 const [url,setUrl]=useState('');const [trail,setTrail]=useState<string[]>([]);const [opUrl,setOpUrl]=useState('');const [opTrail,setOpTrail]=useState<string[]>([])
 const active=useRef<AbortController|null>(null);const lock=useRef(false)
 const listFocus=usePaginationFocus(),detailFocus=usePaginationFocus(),operationFocus=usePaginationFocus(),errorFocus=usePaginationFocus()
 useEffect(()=>{const controller=new AbortController();active.current=controller;lock.current=false;return()=>controller.abort()},[scope])
 useEffect(()=>registerReviewCapture(()=>{if(intent.current)saveActivityIntent(scope.caseId,intent.current)}),[scope.caseId])
 useEffect(()=>{intent.current=!mode&&recovered?recovered:{mode,url,trail,commandId:record?.summary.id??null,operationUrl:opUrl,operationTrail:opTrail};saveActivityIntent(scope.caseId,intent.current)},[mode,url,trail,record,opUrl,opTrail,recovered])
 useEffect(()=>{
  const c=active.current;if(!c||!recovered?.mode)return
  const r=historyReader(scope.org,scope.caseId,scope.context,c.signal,scope.unauthorized);lock.current=true;setBusy(true)
  void (async()=>{let events:HistoryPage<Activity>|null=null,commands:HistoryPage<Correction>|null=null,value:CorrectionRecord|null=null
   if(recovered.mode==='activity')events=await r.activity(recovered.url||undefined)
   else{commands=await r.corrections(recovered.url||undefined);const command=commands.items.find(v=>v.id===recovered.commandId);if(command){value=await r.detail(command);if(recovered.operationUrl)value={...value,operations:await r.operations(command.id,recovered.operationUrl)}}}
   if(c.signal.aborted)return;setMode(recovered.mode);setEvents(events);setCommands(commands);setRecord(value);setUrl(recovered.url);setTrail(recovered.trail);setOpUrl(recovered.operationUrl);setOpTrail(recovered.operationTrail);restoreReviewPosition()
  })().catch(e=>{if(!c.signal.aborted)setError(e instanceof HistoryReadError?e.message:'History could not be restored. Refresh the case.')}).finally(()=>{if(!c.signal.aborted){lock.current=false;setBusy(false)}})
 },[scope,recovered])
 async function read(trigger:HTMLElement,action:(reader:ReturnType<typeof historyReader>)=>Promise<()=>void>,focus?:ReturnType<typeof usePaginationFocus>){
  const controller=active.current;if(lock.current||!controller||controller.signal.aborted)return
  lock.current=true;setBusy(true);setError(null);errorFocus.start(trigger);focus?.start(trigger)
  try{
   const apply=await action(historyReader(scope.org,scope.caseId,scope.context,controller.signal,scope.unauthorized))
   if(!controller.signal.aborted){apply();errorFocus.cancel();focus?.complete()}
  }catch(e){if(!controller.signal.aborted){focus?.cancel();setEvents(null);setCommands(null);setRecord(null);setError(e instanceof HistoryReadError?e.message:'Case history could not be loaded. Refresh the case or try again.');errorFocus.complete()}}
  finally{if(!controller.signal.aborted){lock.current=false;setBusy(false)}}
 }
 function load(kind:Mode,trigger:HTMLElement,next='',previous=false,paginate=false){
  if(lock.current)return
  if(kind!==mode){setEvents(null);setCommands(null);setRecord(null)}
  setMode(kind)
  void read(trigger,async reader=>{
   if(kind==='activity'){const p=await reader.activity(next||undefined);return()=>{setEvents(p);setCommands(null);setRecord(null);setUrl(next);setTrail(previous?trail.slice(0,-1):next?[...trail,url]:[])}}
   const p=await reader.corrections(next||undefined);return()=>{setCommands(p);setEvents(null);setRecord(null);setUrl(next);setTrail(previous?trail.slice(0,-1):next?[...trail,url]:[])}
  },paginate?listFocus:undefined)
 }
 function open(command:Correction,trigger:HTMLElement){
  if(lock.current)return
  if(record?.summary.id===command.id){setRecord(null);return}
  setRecord(null)
  void read(trigger,async reader=>{const v=await reader.detail(command);return()=>{setRecord(v);setOpUrl('');setOpTrail([])}},detailFocus)
 }
 function operations(trigger:HTMLElement,next='',previous=false){
  if(!record)return
  const current=record
  void read(trigger,async reader=>{const p=await reader.operations(current.summary.id,next||undefined);return()=>{setRecord({...current,operations:p});setOpUrl(next);setOpTrail(previous?opTrail.slice(0,-1):[...opTrail,opUrl])}},operationFocus)
 }
 const current=mode==='activity'?events:commands
 return <Paper variant="outlined" sx={{p:{xs:2,sm:3},my:2,minWidth:0,overflowWrap:'anywhere'}}><Stack spacing={2}>
  <Typography variant="h2">Case history</Typography>
  <Typography variant="body2" color="text.secondary">See recorded activity and why values changed. Historical entries do not establish the current outcome.</Typography>
  <Tabs value={mode??false} aria-label="Case history views" onChange={(event,kind:Mode)=>{if(!lock.current&&event.currentTarget instanceof HTMLElement)load(kind,event.currentTarget)}}><Tab id="case-activity-tab" label="Activity" value="activity" aria-controls="case-history-content" aria-disabled={busy}/><Tab id="case-corrections-tab" label="Corrections" value="corrections" aria-controls="case-history-content" aria-disabled={busy}/></Tabs>
  <Box id="case-history-content" role={mode?'tabpanel':undefined} aria-label={mode==='activity'?'Activity':'Corrections'} aria-busy={busy}><Stack spacing={2}>
  {busy&&<Typography role="status">Loading case history…</Typography>}
  {error&&<Alert severity="warning"><Typography component="h3" variant="subtitle1" ref={errorFocus.target} tabIndex={-1} sx={focusStyle}>History unavailable</Typography>{error}<Box><Button onClick={scope.onRefresh}>Refresh case</Button></Box></Alert>}
  {!mode&&<Typography>Select Activity or Corrections to load recorded history.</Typography>}
  {current&&<Box><Stack spacing={2}>
   <Typography component="h3" variant="subtitle1" ref={listFocus.target} tabIndex={-1} sx={{fontWeight:600,...focusStyle}}>{mode==='activity'?'Case activity':'Recorded corrections'}</Typography>
   <Typography variant="body2">Oldest first · Page {trail.length+1}. Only loaded records are shown; times include your local time zone.</Typography>
   {events?.items.map(item=><Box component="article" aria-label={eventNames[item.event_type]??humanLabel(item.event_type)} key={item.id} sx={{border:1,borderColor:'divider',borderRadius:1,p:2}}><Typography component="h4" variant="subtitle1">{eventNames[item.event_type]??humanLabel(item.event_type)}</Typography><Typography><time dateTime={item.created_at}>{time(item.created_at)}</time></Typography><Typography variant="body2">Recorded by: {actor(item.actor_id,scope.actorId)}</Typography>{item.decision_kind&&<Typography variant="body2">Recorded decision: {humanLabel(item.decision_kind)}</Typography>}<References value={item}/></Box>)}
   {commands?.items.map(item=><Box component="article" aria-label={item.changed?'Recorded correction':'Recorded no-op'} key={item.id} sx={{border:1,borderColor:'divider',borderRadius:1,p:2}}><Typography component="h4" variant="subtitle1">{item.changed?'Values changed':'No input change'}</Typography><Typography><time dateTime={item.created_at}>{time(item.created_at)}</time></Typography><Typography variant="body2">Recorded by: {actor(item.actor_id,scope.actorId)} · Input revision {item.receipt.input_revision}</Typography><Button aria-disabled={busy} id={'history-command-'+item.id} aria-expanded={record?.summary.id===item.id} onClick={e=>{if(!lock.current)open(item,e.currentTarget)}}>{record?.summary.id===item.id?'Close correction details':'View correction details'}</Button><References value={item}/></Box>)}
   {!current.items.length&&<Typography>{mode==='activity'?'No activity records on this page.':'No correction commands on this page.'}</Typography>}
   <Stack direction="row" sx={{gap:1,flexWrap:'wrap'}}>{trail.length>0&&<Button id="case-history-previous" aria-disabled={busy} onClick={e=>{if(!lock.current)load(mode!,e.currentTarget,trail.at(-1)!,true,true)}}>Previous history page</Button>}{current.next_url&&<Button id="case-history-more" aria-disabled={busy} onClick={e=>{if(!lock.current)load(mode!,e.currentTarget,current.next_url!,false,true)}}>More history</Button>}</Stack>
  </Stack></Box>}
  {record&&<Box component="section" aria-label="Correction details"><Stack spacing={2}>
   <Typography component="h3" variant="subtitle1" ref={detailFocus.target} tabIndex={-1} sx={{fontWeight:600,...focusStyle}}>Correction details</Typography>
   <Typography component="h4" variant="subtitle2">Recorded rationale</Typography><Typography sx={{whiteSpace:'pre-wrap'}}>{record.rationale||'(Empty recorded rationale)'}</Typography>
   <Typography variant="body2">These are the values recorded at the time of this correction. Later corrections may supersede them. No currency is inferred for historical values.</Typography>
   <Typography component="h4" variant="subtitle2" ref={operationFocus.target} tabIndex={-1} sx={focusStyle}>Changes in this correction</Typography>
   {record.operations.items.map(op=><Box key={op.id} sx={{border:1,borderColor:'divider',borderRadius:1,p:2}}><Typography component="h5" variant="subtitle2">{target(op.target)}</Typography><TableContainer><Table size="small" aria-label={target(op.target)+' change'} sx={{tableLayout:'fixed'}}><TableHead><TableRow><TableCell>Before</TableCell><TableCell>After</TableCell></TableRow></TableHead><TableBody><TableRow><TableCell sx={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{valueLabel(op.before_value)}</TableCell><TableCell sx={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{valueLabel(op.after_value)}</TableCell></TableRow></TableBody></Table></TableContainer><References value={op}/></Box>)}
   {!record.operations.items.length&&<Typography>No value-changing operations on this page.</Typography>}
   <Typography variant="body2">Change page {opTrail.length+1}. Original citation and provenance IDs are retained in Record references; they are not relabeled as current source quotes.</Typography>
   <Stack direction="row" sx={{gap:1,flexWrap:'wrap'}}>{opTrail.length>0&&<Button aria-disabled={busy} onClick={e=>{if(!lock.current)operations(e.currentTarget,opTrail.at(-1)!,true)}}>Previous change page</Button>}{record.operations.next_url&&<Button aria-disabled={busy} onClick={e=>{if(!lock.current)operations(e.currentTarget,record.operations.next_url!)}}>More changes</Button>}</Stack>
   <References value={{command_id:record.summary.id,authority_reference:record.authority_reference,base_revision_id:record.summary.base_revision_id,revision_id:record.summary.revision_id}}/>
  </Stack></Box>}
  </Stack></Box>
 </Stack></Paper>
}
