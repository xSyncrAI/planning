import {useEffect,useRef,useState} from 'react'
import {Alert,Box,Button,Checkbox,Dialog,DialogActions,DialogContent,DialogTitle,FormControlLabel,MenuItem,Paper,Stack,TextField,Typography} from '@mui/material'
import {decisionClient,DecisionError,decisionBinding,contextMatches,makeDecision,type DecisionContext,type DecisionIssue,type DecisionKind,type DecisionCommand,type DecisionRecord,type DecisionReceipt,type DecisionPage} from './decisionApi'
import {CaseError,labels,type CaseDetail} from './api'
import {humanLabel} from './checkPresentation'
import {usePaginationFocus} from './paginationFocus'
import {findNextDecisionCase} from './decisionNext'
import {registerReviewCapture,savedReviewDraft,saveReviewDraft,type ReviewDraft} from './reviewRecovery'

type Props={org:string;detail:CaseDetail;actorId:string;owner:boolean;queueQuery:string;unauthorized:()=>void;onCommitted:()=>void;onCurrent:(d:CaseDetail)=>void;onDenied:()=>void;onNext:(id:string,query:string)=>void;onQueue:()=>void}
const kinds:Record<DecisionKind,string>={resolve:'Resolve selected issues',reject:'Reject invoice',request_more:'Request information'}
export function RecordedDecision({record,legacy}:{record:DecisionRecord;legacy?:React.ReactNode}){
 return <Box sx={{borderTop:1,borderColor:'divider',pt:2,overflowWrap:'anywhere'}}>
  <Typography component="h4" variant="subtitle1">{kinds[record.kind]} · {record.created_at}</Typography>
  <Typography variant="body2">Decision: {record.decision_id} · Actor ID: {record.actor_id}</Typography>
  {'receipt_available'in record?<><Typography>Recorded commit receipt unavailable for this legacy decision.</Typography>{legacy}</>:<>
   <Typography sx={{whiteSpace:'pre-wrap'}}>Rationale: {record.rationale}</Typography><Typography sx={{whiteSpace:'pre-wrap'}}>Authority basis: {record.authority_basis}</Typography>
   <Typography>Recorded commit outcome: {record.committed_state.current_outcome?labels[record.committed_state.current_outcome]??humanLabel(record.committed_state.current_outcome):'No current outcome at commit'}. Case version {record.expected_case_version} → {record.resulting_case_version}.</Typography>
   <Typography variant="body2">{record.scopes.length?'Selected issue / observation IDs:':'Case-wide scope'} {record.scopes.map(s=>s.issue_id+' / '+s.observation_id).join('; ')}</Typography>
   <Typography variant="body2">Evidence provenance IDs: {record.provenance_ids.join(', ')||'None supplied'}</Typography>
  </>}
  <Typography variant="caption">Historical record; not proof of current applicability, clearance or payment authority.</Typography>
 </Box>
}
export function LegacyRationale({org,caseId,record,unauthorized,denied}:{org:string;caseId:string;record:DecisionRecord;unauthorized:()=>void;denied:()=>void}){
 const [value,setValue]=useState<{text:string;next:number|null}|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState('')
 const active=useRef<AbortController|null>(null),lock=useRef(false),{target,start,complete}=usePaginationFocus()
 useEffect(()=>{const c=new AbortController();active.current=c;return()=>c.abort()},[])
 async function read(button:HTMLElement,offset=0){
  if(lock.current||!active.current||active.current.signal.aborted)return
  const c=active.current;lock.current=true;setBusy(true);setError('');start(button)
  try{const v=await decisionClient(org,caseId,c.signal,unauthorized,denied).legacyRationale(record.decision_id,offset);if(!c.signal.aborted)setValue(v)}
  catch(e){if(!c.signal.aborted){setValue(null);setError(e instanceof Error?e.message:'Legacy rationale unavailable.')}}
  finally{if(!c.signal.aborted){lock.current=false;setBusy(false);complete()}}
 }
 return <Box><Button aria-disabled={busy} onClick={e=>void read(e.currentTarget)}>Inspect legacy rationale</Button>{(value||error)&&<Typography component="h5" variant="subtitle2" tabIndex={-1} ref={target}>Legacy rationale fragment</Typography>}{value&&<Typography sx={{whiteSpace:'pre-wrap'}}>{value.text||'(Empty recorded rationale)'}</Typography>}{value?.next!==null&&value?.next!==undefined&&<><Typography variant="caption">This fragment is incomplete.</Typography><Button aria-disabled={busy} onClick={e=>void read(e.currentTarget,value.next!)}>Next rationale fragment</Button></>}{error&&<Alert severity="warning">{error}</Alert>}</Box>
}
export function CaseDecisions(props:Props){return <Scoped key={JSON.stringify([props.org,props.detail.id,props.actorId,props.owner])} {...props}/>}
function Scoped(props:Props){
 const {org,detail,actorId,owner}=props
 const [recovered,setRecovered]=useState(()=>savedReviewDraft('decision',detail.id))
 const latest=useRef<ReviewDraft|null>(null)
 const [phase,setPhase]=useState<'closed'|'edit'|'review'|'uncertain'|'blocked'|'saved'>('closed')
 const [ctx,setCtx]=useState<DecisionContext|null>(null),[selected,setSelected]=useState<DecisionIssue[]>([]),[kind,setKind]=useState<DecisionKind>('resolve')
 const [rationale,setRationale]=useState(''),[basis,setBasis]=useState(''),[command,setCommand]=useState<DecisionCommand|null>(null)
 const [busy,setBusy]=useState(false),[error,setError]=useState(''),[readError,setReadError]=useState(''),[receipt,setReceipt]=useState<DecisionReceipt|null>(null)
 const [current,setCurrent]=useState<CaseDetail|null>(null),[records,setRecords]=useState<DecisionPage|null>(null),[receiptCursor,setReceiptCursor]=useState<string|null>(null),[trail,setTrail]=useState<(string|null)[]>([])
 const [nextWanted,setNextWanted]=useState(false),[nextCursor,setNextCursor]=useState<string|null>(null),[paused,setPaused]=useState(false),[nextError,setNextError]=useState(false)
 const active=useRef<AbortController|null>(null),lock=useRef(false),writer=useRef<ReturnType<ReturnType<typeof decisionClient>['writer']>|null>(null)
 const heading=useRef<HTMLHeadingElement>(null),reviewButton=useRef<HTMLButtonElement>(null),focus=usePaginationFocus(),recordFocus=usePaginationFocus()
 useEffect(()=>registerReviewCapture(()=>saveReviewDraft(latest.current,'decision',detail.id)),[detail.id])
 useEffect(()=>{latest.current=phase==='closed'?recovered:['blocked','saved'].includes(phase)?null:{caseId:detail.id,caseVersion:ctx?.case_version??detail.version,inputRevision:ctx?.input_revision??detail.input_revision,kind:'decision',values:{kind,rationale,basis,issues:selected.map(v=>v.issue_id+':'+v.observation_id),uncertain:phase==='uncertain'||busy&&phase==='review'},command:command?JSON.stringify(command):null,context:ctx?JSON.stringify({...ctx,items:[],next_cursor:null}):null};saveReviewDraft(latest.current,'decision',detail.id)},[phase,busy,detail,ctx,kind,rationale,basis,selected,command])
 const refreshRequired=phase==='blocked'
 const drift=!!ctx&&!contextMatches(ctx,detail)&&(phase==='edit'||phase==='review')
 useEffect(()=>{
  if(!drift)return
  // eslint-disable-next-line react-hooks/set-state-in-effect -- External case refresh invalidates the version-bound draft.
  setCtx(null);setSelected([]);setRationale('');setBasis('');setCommand(null);writer.current=null;setPhase('blocked');setError('The case changed. Refresh decision eligibility and review again.')
 },[drift])
 useEffect(()=>{const c=new AbortController();active.current=c;return()=>c.abort()},[org,detail.id,actorId,owner])
 useEffect(()=>{
  if(phase!=='uncertain'&&!(busy&&phase==='review'))return
  const unload=(e:BeforeUnloadEvent)=>{e.preventDefault();e.returnValue=''}
  const leave=(e:MouseEvent)=>{const a=(e.target as Element).closest?.('a[href]');if(a&&!window.confirm('This decision may already be saved. Leaving discards its local retry command. Inspect recorded decisions before starting another. Leave this page?')){e.preventDefault();e.stopPropagation()}}
  window.addEventListener('beforeunload',unload);document.addEventListener('click',leave,true)
  return()=>{window.removeEventListener('beforeunload',unload);document.removeEventListener('click',leave,true)}
 },[phase,busy])
 function clearDraft(){setRecovered(null);saveReviewDraft(null,'decision',detail.id);setCtx(null);setSelected([]);setRationale('');setBasis('');setCommand(null);writer.current=null}
 function denied(){clearDraft();setRecords(null);setReceipt(null);setCurrent(null);setPhase('blocked');props.onDenied()}
 function client(){return decisionClient(org,detail.id,active.current!.signal,props.unauthorized,denied)}
 function live(){return !!active.current&&!active.current.signal.aborted}
 async function run(button:HTMLElement,work:()=>Promise<void>,read=false){
  if(lock.current||!live())return
  lock.current=true;setBusy(true);if(read)setReadError('');else setError('');(read?recordFocus:focus).start(button)
  try{await work()}
  catch(e){if(live()){
   const status=e instanceof DecisionError||e instanceof CaseError?e.status:0
   if(status===401||status===403)denied()
   else if(read){setRecords(null);setReadError(e instanceof Error?e.message:'Recorded decisions are unavailable.')}
   else {clearDraft();setPhase('blocked');setError(e instanceof Error?e.message:'Decision information is unavailable. Refresh eligibility.')}
  }}finally{if(live()){lock.current=false;setBusy(false);(read?recordFocus:focus).complete()}}
 }
 async function prepare(button:HTMLElement,requested?:DecisionKind,continueAfter=false){await run(button,async()=>{
  const [d,c]=await Promise.all([client().detail(),client().context()]);if(!live())return
  if(!contextMatches(c,d))throw new DecisionError(409)
  clearDraft();setCtx(c);setCurrent(d);setKind(requested??(c.can_resolve?'resolve':c.can_request_more?'request_more':'reject'));setNextWanted(continueAfter);setPhase('edit');props.onCurrent(d)
 })}
 async function restore(button:HTMLElement){if(!recovered)return;await run(button,async()=>{
  const [d,c]=await Promise.all([client().detail(),client().context()]);if(!live())return;if(!contextMatches(c,d))throw new DecisionError(409)
  const uncertain=recovered.values.uncertain===true&&!!recovered.command&&!!recovered.context
  if(uncertain){const original=JSON.parse(recovered.command!) as DecisionCommand,originalContext=JSON.parse(recovered.context!) as DecisionContext;writer.current=client().writer(original,originalContext,actorId);setCommand(original);setCtx(originalContext);setRationale(original.rationale);setBasis(original.authority_basis);setKind(original.kind);setSelected([]);setPhase('uncertain');setError('Recovered an unconfirmed decision. Only an explicit exact retry is available. Inspect recorded decisions before starting another.')}
  else{setCtx(c);setCommand(null);setKind(recovered.values.kind as DecisionKind);setRationale(String(recovered.values.rationale??''));setBasis(String(recovered.values.basis??''));setSelected(c.items.filter(v=>Array.isArray(recovered.values.issues)&&recovered.values.issues.includes(v.issue_id+':'+v.observation_id)&&v.eligible&&!v.resolved));setPhase('edit');setError(recovered.caseVersion===c.case_version?'Draft restored. Review fresh eligibility before saving.':'Case changed. Draft text was retained; review current eligibility and select scope again.')}
  setCurrent(d);props.onCurrent(d)
 })}
 async function more(button:HTMLElement){await run(button,async()=>{
  const c=await client().context(ctx!.next_cursor);if(!live())return
  if(decisionBinding(c)!==decisionBinding(ctx!))throw new DecisionError(409)
  setCtx(c)
 })}
 function review(button:HTMLElement){
  if(lock.current||!ctx||!live())return
  try{const cmd=makeDecision(ctx,kind,selected,rationale,basis);writer.current=client().writer(cmd,ctx,actorId);setCommand(cmd);setError('');focus.start(button);setPhase('review')}
  catch{setError('Select eligible issues for resolution, and enter a rationale of 12–4,096 characters and an authority basis of 1–4,096 characters. At most 100 issues can be selected.')}
 }
 function closeReview(){if(lock.current)return;writer.current=null;setCommand(null);setPhase('edit')}
 async function refreshSaved(button:HTMLElement,wanted=nextWanted){await run(button,async()=>{
  try{const d=await client().detail();if(!live())return;setCurrent(d);props.onCurrent(d);if(wanted)await discover(null)}
  catch(e){if(live()){if(e instanceof CaseError&&[401,403].includes(e.status))denied();else setError('Decision saved; current case state is unavailable. Refresh current state before continuing.')}}
 })}
 async function discover(cursor:string|null){
  setPaused(false);setNextError(false)
  try{
   const result=await findNextDecisionCase(org,detail.id,props.queueQuery,active.current!.signal,props.unauthorized,cursor)
   if(!live())return
   if(result.kind==='found'){props.onNext(result.detail.id,result.query)}
   else if(result.kind==='exhausted')props.onQueue()
   else{setNextCursor(result.cursor);setPaused(true)}
  }catch(e){if(!live())return;if(e instanceof CaseError&&[401,403].includes(e.status)){denied();return}setNextCursor(cursor);setNextError(true);setError('Decision saved. Next-case search is unavailable or changed. Restart or retry the search; the decision will not be resubmitted.')}
 }
 async function save(button:HTMLElement,wanted:boolean,retry=false){
  if(lock.current||!writer.current||!live())return
  lock.current=true;setBusy(true);setError('');focus.start(button);setNextWanted(wanted)
  try{
   const r=await writer.current.send(retry);if(!live())return
   setReceipt(r);setRecords(null);setCurrent(null);clearDraft();setPhase('saved');props.onCommitted()
   try{const d=await client().detail();if(!live())return;setCurrent(d);props.onCurrent(d);if(wanted)await discover(null)}
   catch(e){if(live()){if(e instanceof CaseError&&[401,403].includes(e.status))denied();else setError('Decision saved; current case state is unavailable. Refresh current state before continuing.')}}
  }catch(e){if(live()){
   const err=e instanceof DecisionError?e:new DecisionError(0,true)
   if(err.status===401||err.status===403)denied()
   else if(err.uncertain||retry&&![409,422,404].includes(err.status))setPhase('uncertain')
   else {clearDraft();setPhase('blocked')}
   setError(err.message)
  }}finally{if(live()){lock.current=false;setBusy(false);focus.complete()}}
 }
 async function readReceipts(button:HTMLElement,cursor:string|null=null,previous=false){await run(button,async()=>{
  const page=await client().receipts(cursor);if(!live())return
  setRecords(page);setTrail(cursor===null?[]:previous?trail.slice(0,-1):[...trail,receiptCursor]);setReceiptCursor(cursor)
 },true)}
 const available=(k:DecisionKind)=>ctx&&(k==='resolve'?ctx.can_resolve:k==='reject'?ctx.can_reject:ctx.can_request_more)
 return <Paper component="section" aria-label="Case decisions" variant="outlined" sx={{p:{xs:2,sm:3},my:2,minWidth:0,overflowWrap:'anywhere'}}><Stack spacing={2}>
  <Typography component="h2" variant="h2" ref={heading} tabIndex={-1}>Case decisions</Typography>
  {owner&&phase==='closed'&&recovered&&<Button aria-disabled={busy} onClick={e=>void restore(e.currentTarget)}>Restore decision draft</Button>}
  <Typography variant="body2">Record scoped human decisions. Original evidence is retained. Decisions do not authorize payment or run checks. Information requests are recorded locally; no message is sent.</Typography>
  {!owner&&<Typography>Decision preparation requires owner authority. You can inspect recorded decisions.</Typography>}
  {owner&&phase==='closed'&&recovered?.values.uncertain!==true&&<Stack className="reviewer-actions" direction="row" sx={{gap:1,flexWrap:'wrap'}}>
   <Button variant="contained" disabled={busy} onClick={e=>void prepare(e.currentTarget,'resolve')}>Resolve exception</Button>
   <Button variant="outlined" disabled={busy} onClick={e=>void prepare(e.currentTarget,'request_more')}>Request information</Button>
   <Button variant="outlined" color="error" disabled={busy} onClick={e=>void prepare(e.currentTarget,'reject')}>Reject</Button>
   <Button variant="outlined" disabled={busy} onClick={e=>void prepare(e.currentTarget,undefined,true)}>Save &amp; next</Button>
  </Stack>}
  {owner&&['closed','blocked'].includes(phase)&&recovered?.values.uncertain!==true&&<Button aria-disabled={busy} onClick={e=>void prepare(e.currentTarget)}>{refreshRequired?'Refresh decision eligibility':'Prepare a decision'}</Button>}
  {busy&&<Typography role="status">Working… No automatic decision retry is sent.</Typography>}
  {error&&<Alert severity="warning">{error}</Alert>}
  {phase!=='closed'&&<Typography component="h3" variant="subtitle1" tabIndex={-1} ref={focus.target}>{phase==='saved'?'Decision recorded':phase==='uncertain'?'Decision outcome unconfirmed':phase==='blocked'?'Refresh decision eligibility required':'Decision scope and authority'}</Typography>}
  {phase==='edit'&&ctx&&<>
   {nextWanted&&<Typography variant="body2">Review scope and rationale, then confirm Save &amp; next. Nothing is saved until confirmation.</Typography>}
   <Typography>Case {detail.invoice_number??detail.id} · Version {ctx.case_version} · Input revision {ctx.input_revision} · Analysis {ctx.analysis_freshness??'not available'}</Typography>
   <Typography>Whole-analysis blockers: {ctx.blocker_count}. Showing {ctx.items.length} observations on this page; selected {selected.length}. Resolving a subset leaves other issues open.</Typography>
   {!ctx.can_resolve&&<Alert severity="info">Resolution is unavailable. Current eligible business findings are required; stale analysis, uncertain scope and missing required evidence cannot be overridden. Duplicate retention requires attributable rejection of competing erroneous records and fresh analysis.</Alert>}
   <TextField select label="Decision kind" value={kind} disabled={busy} onChange={e=>{setKind(e.target.value as DecisionKind);setSelected([])}}>{(Object.keys(kinds) as DecisionKind[]).map(k=><MenuItem key={k} value={k} disabled={!available(k)}>{kinds[k]}</MenuItem>)}</TextField>
   {kind!=='reject'&&<><Typography variant="body2">{kind==='request_more'?'No selected observations means an explicit case-wide request. Select observations below for a targeted request.':'Select the exact current business observations to resolve.'}</Typography>{ctx.items.map(s=><Box key={s.issue_id}>
    <FormControlLabel sx={{m:0,alignItems:'flex-start'}} control={<Checkbox disabled={busy||kind==='resolve'&&(!s.eligible||s.resolved||s.category!=='business')} checked={selected.some(i=>i.issue_id===s.issue_id)} onChange={(_,checked)=>setSelected(v=>checked?v.length<100?[...v,s]:v:v.filter(i=>i.issue_id!==s.issue_id))}/>} label={`${humanLabel(s.check_type)} · ${s.category}${s.resolved?' · Previously resolved':s.eligible?' · Eligible':' · Blocked'}`}/>
    <Box component="details"><Typography component="summary" variant="caption">Scope reference details{s.blocked_reason?' · '+humanLabel(s.blocked_reason):''}</Typography><Typography variant="caption" sx={{display:'block'}}>Issue {s.issue_id} · Observation {s.observation_id}</Typography></Box>
   </Box>)}{ctx.next_cursor&&<Button aria-disabled={busy} onClick={e=>void more(e.currentTarget)}>More decision observations</Button>}</>}
   {selected.length>0&&kind!=='reject'&&<Box><Typography>Selected observations (retained across pages)</Typography>{selected.map(s=><Button key={s.issue_id} disabled={busy} onClick={()=>setSelected(v=>v.filter(i=>i.issue_id!==s.issue_id))}>Remove {humanLabel(s.check_type)} · {s.issue_id.slice(0,8)}</Button>)}</Box>}
   <TextField label="Decision rationale" multiline minRows={2} value={rationale} disabled={busy} onChange={e=>setRationale(e.target.value)} helperText="12–4,096 characters after trimming."/>
   <TextField label="Authority basis" multiline minRows={2} value={basis} disabled={busy} onChange={e=>setBasis(e.target.value)} helperText="Explain the basis for this decision; owner membership alone is not the business justification. 1–4,096 characters."/>
   <Stack direction="row" sx={{gap:1,flexWrap:'wrap'}}><Button ref={reviewButton} variant="contained" aria-disabled={busy||!available(kind)} onClick={e=>{if(!lock.current&&available(kind))review(e.currentTarget)}}>Review decision</Button><Button aria-disabled={busy} onClick={()=>{if(!lock.current){clearDraft();setPhase('closed');heading.current?.focus()}}}>Cancel decision</Button></Stack>
  </>}
  <Dialog disableRestoreFocus slotProps={{transition:{onExited:()=>{if(phase==='edit')reviewButton.current?.focus();else if(document.activeElement===document.body)focus.target.current?.focus()}}}} open={phase==='review'} onClose={closeReview} fullWidth maxWidth="sm" aria-labelledby="review-decision-title">
   <DialogTitle id="review-decision-title">Review decision</DialogTitle><DialogContent sx={{overflowWrap:'anywhere'}}><Stack spacing={2}>
    <Typography>{command&&kinds[command.kind]} · {detail.invoice_number??detail.id}</Typography>
    <Typography>Expected case version: {command?.expected_case_version}</Typography>
    <Typography>Scope: {command?.scopes.length?`${command.scopes.length} selected issue observations`:'Entire case'}</Typography>{!!command?.scopes.length&&<><Typography variant="body2">{selected.filter(i=>command.scopes.some(s=>s.issue_id===i.issue_id&&s.observation_id===i.observation_id)).map(i=>humanLabel(i.check_type)).join(' · ')}</Typography><Box component="details"><Typography component="summary" variant="caption">Exact scope identities</Typography>{command.scopes.map(s=><Typography key={s.issue_id} variant="caption" component="p">Issue {s.issue_id} / Observation {s.observation_id}</Typography>)}</Box></>}
    <Typography sx={{whiteSpace:'pre-wrap'}}>Rationale: {command?.rationale}</Typography><Typography sx={{whiteSpace:'pre-wrap'}}>Authority basis: {command?.authority_basis}</Typography>
    <Alert severity={kind==='reject'?'warning':'info'}>{kind==='reject'?'Rejection preserves evidence and makes other non-rejected batch analyses stale. Those cases require explicit fresh analysis.':kind==='request_more'?'This records a local information request. The case remains open and no email is sent.':'Only selected issues are resolved. Other blockers remain open. Human resolution is distinct from automatic clearance.'}</Alert>
    <Typography>No payment is authorized and no analysis is dispatched.</Typography>
   </Stack></DialogContent><DialogActions sx={{flexWrap:'wrap',gap:1}}><Button aria-disabled={busy} onClick={closeReview}>Back to edit decision</Button><Button aria-disabled={busy} onClick={e=>void save(e.currentTarget,false)}>Save decision</Button><Button variant="contained" aria-disabled={busy} onClick={e=>void save(e.currentTarget,true)}>Save & next</Button></DialogActions>
  </Dialog>
  {phase==='uncertain'&&<><Typography>The original command and retry key are locked in this page. Leaving or reloading discards this local retry. Inspect recorded decisions before starting another; no automatic retry occurs.</Typography><Button aria-disabled={busy} onClick={e=>void save(e.currentTarget,nextWanted,true)}>Retry same decision</Button><Button aria-disabled={busy} onClick={()=>{if(!lock.current&&window.confirm('This decision may already be saved. Abandoning the retry does not undo it. Inspect recorded decisions before preparing another. Abandon this retry?')){clearDraft();setPhase('blocked');setError('Retry abandoned; a decision may already be saved. Inspect recorded decisions before another command.')}}}>Abandon local retry</Button></>}
  {receipt&&<RecordedDecision record={receipt}/>}
  {phase==='saved'&&<><Typography role="status">{current?`Current case: ${labels[current.status]}. Processing: ${humanLabel(current.state.processing)}.`:'Current state unavailable; receipt success is retained.'}</Typography><Button aria-disabled={busy} onClick={e=>void refreshSaved(e.currentTarget)}>Refresh current state</Button>{current&&!nextWanted&&owner&&<Button aria-disabled={busy} onClick={e=>{if(!lock.current){setReceipt(null);void prepare(e.currentTarget)}}}>Prepare another decision</Button>}</>}
  {(paused||nextError)&&<><Typography>{paused?'Next-case search paused after ten server pages. More cases may remain.':'Next-case search did not finish.'}</Typography><Button aria-disabled={busy} onClick={e=>void run(e.currentTarget,()=>discover(nextCursor))}>{paused?'Continue search':'Retry next-case search'}</Button><Button aria-disabled={busy} onClick={e=>void run(e.currentTarget,()=>discover(null))}>Restart next-case search</Button><Button aria-disabled={busy} onClick={()=>{if(!lock.current){setPaused(false);setNextError(false);setNextWanted(false);focus.target.current?.focus()}}}>Cancel next-case search</Button><Button aria-disabled={busy} onClick={()=>{if(!lock.current)props.onQueue()}}>Return to filtered queue</Button></>}
  <Button aria-disabled={busy} onClick={e=>void readReceipts(e.currentTarget)}>Inspect recorded decisions</Button>
  {(records||readError)&&<Typography component="h3" variant="subtitle1" tabIndex={-1} ref={recordFocus.target}>Recorded decisions</Typography>}
  {readError&&<Alert severity="warning">{readError}</Alert>}
  {records&&<>{records.items.length===0&&<Typography>No recorded decisions on this page.</Typography>}{records.items.map(r=><RecordedDecision key={r.decision_id} record={r} legacy={<LegacyRationale org={org} caseId={detail.id} record={r} unauthorized={props.unauthorized} denied={denied}/>}/>)}<Stack direction="row" sx={{gap:1,flexWrap:'wrap'}}>{trail.length>0&&<Button aria-disabled={busy} onClick={e=>void readReceipts(e.currentTarget,trail.at(-1)!,true)}>Previous decisions</Button>}{records.next_cursor&&<Button aria-disabled={busy} onClick={e=>void readReceipts(e.currentTarget,records.next_cursor)}>More decisions</Button>}</Stack></>}
 </Stack></Paper>
}
