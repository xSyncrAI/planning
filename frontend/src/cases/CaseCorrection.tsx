import {useEffect,useRef,useState} from 'react'
import {Alert,Box,Button,Checkbox,FormControlLabel,MenuItem,Paper,Radio,RadioGroup,Stack,TextField,Typography} from '@mui/material'
import type {CaseDetail} from './api'
import {sourceReader,SourceReadError,type InvoiceLine,type SourceCitation,type SourcePage} from './sourceReads'
import {citationGroups,sourceLocation} from './sourcePresentation'
import {humanLabel} from './checkPresentation'
import {correctionWriter,CorrectionWriteError,fieldCommand,headerFields,lineFields} from './correctionWrites'
import type {Receipt} from './historyReads'
import {usePaginationFocus} from './paginationFocus'

type Props={org:string;detail:CaseDetail;actorId:string;unauthorized:()=>void;onRefresh:()=>void;onSaved:(receipt:Receipt,trigger:HTMLElement)=>void}
type Phase='closed'|'edit'|'review'|'uncertain'|'blocked'|'saved'
const label=(v:string|number|null)=>v===null?'No value (missing)':String(v)
const contextOf=(d:CaseDetail)=>({input_revision:d.input_revision,case_version:d.version,accepted_result_id:d.accepted_analysis?.id??null,analysis_current:d.accepted_analysis?.current??false})
const focusStyle={'&:focus-visible':{outline:'2px solid',outlineColor:'primary.main',outlineOffset:4}}
export function CaseCorrection(props:Props){return <Scoped key={JSON.stringify([props.org,props.detail.id,props.actorId,contextOf(props.detail)])} {...props}/>}
function Scoped(props:Props){
 const [scope]=useState(()=>props),[context]=useState(()=>contextOf(props.detail))
 const [phase,setPhase]=useState<Phase>('closed'),[busy,setBusy]=useState(false),[error,setError]=useState('')
 const [lines,setLines]=useState<SourcePage<InvoiceLine>|null>(null),[sources,setSources]=useState<SourcePage<SourceCitation>|null>(null),[names,setNames]=useState<Record<string,string>>({})
 const [lineUrl,setLineUrl]=useState(''),[lineTrail,setLineTrail]=useState<string[]>([]),[sourceUrl,setSourceUrl]=useState(''),[sourceTrail,setSourceTrail]=useState<string[]>([])
 const [line,setLine]=useState<InvoiceLine|null>(null),[field,setField]=useState('po_number'),[raw,setRaw]=useState(scope.detail.po_number??''),[missing,setMissing]=useState(false)
 const [citation,setCitation]=useState<SourceCitation|null>(null),[rationale,setRationale]=useState(''),[quote,setQuote]=useState<{text:string;truncated:boolean}|null>(null)
 const active=useRef<AbortController|null>(null),lock=useRef(false),pending=useRef<ReturnType<typeof correctionWriter>|null>(null)
 const focus=usePaginationFocus()
 useEffect(()=>{const controller=new AbortController();active.current=controller;return()=>controller.abort()},[scope])
 const original=line?line[field as keyof InvoiceLine] as string|number|null:scope.detail[field as 'po_number'|'invoice_total']
 const fields=line?lineFields:headerFields,fieldLabel=(fields as Record<string,string>)[field]
 const sourceLabel=(s:SourceCitation)=>`${s.document_id&&names[s.document_id]||'Source document · '+s.document_id?.slice(0,8)} · ${sourceLocation(s)}`
 function clear(){pending.current=null;setLines(null);setSources(null);setNames({});setLine(null);setRaw('');setRationale('');setCitation(null);setQuote(null)}
 async function read(trigger:HTMLElement,action:(r:ReturnType<typeof sourceReader>)=>Promise<()=>void>){
  const c=active.current;if(lock.current||!c||c.signal.aborted)return
  lock.current=true;setBusy(true);setError('');focus.start(trigger)
  try{const apply=await action(sourceReader(scope.org,scope.detail.id,context,c.signal,scope.unauthorized));if(!c.signal.aborted){apply();focus.complete()}}
  catch(e){if(!c.signal.aborted){clear();setPhase('blocked');setError(e instanceof SourceReadError?e.message:'Current correction evidence could not be loaded. Refresh the case.');focus.complete()}}
  finally{if(!c.signal.aborted){lock.current=false;setBusy(false)}}
 }
 function open(trigger:HTMLElement){void read(trigger,async r=>{
  const [l,s]=await Promise.all([r.lines(),r.citations()]);let n:Record<string,string>={}
  try{n=await r.documentNames(scope.detail.batch_id)}catch(e){if(e instanceof Error&&'status'in e&&[401,403,409].includes(Number(e.status)))throw e}
  return()=>{setLines(l);setSources(s);setNames(n);setPhase('edit')}
 })}
 function page(kind:'lines'|'sources',trigger:HTMLElement,url:string,previous=false){void read(trigger,async r=>{
  const p=kind==='lines'?await r.lines(url||undefined):await r.citations(url||undefined)
  return()=>{if(kind==='lines'){setLines(p as SourcePage<InvoiceLine>);setLineUrl(url);setLineTrail(previous?lineTrail.slice(0,-1):[...lineTrail,lineUrl])}else{setSources(p as SourcePage<SourceCitation>);setSourceUrl(url);setSourceTrail(previous?sourceTrail.slice(0,-1):[...sourceTrail,sourceUrl])}}
 })}
 function chooseLine(value:string){const next=value?(lines?.items.find(l=>l.line_id===value)??line):null;setLine(next);const f=next?'quantity':'po_number';setField(f);setRaw(next?next.quantity??'':scope.detail.po_number??'');setMissing(false)}
 function chooseField(f:string){setField(f);const v=line?line[f as keyof InvoiceLine]:scope.detail[f as 'po_number'|'invoice_total'];setRaw(v===null?'':String(v));setMissing(false)}
 function review(trigger:HTMLElement){
  if(lock.current)return
  try{if(!citation)throw new CorrectionWriteError(422);const c=active.current;if(!c||c.signal.aborted)return;const command=fieldCommand(context,field,line?.line_id,missing?null:raw,citation.id,rationale);pending.current=correctionWriter(scope.org,scope.detail.id,context,command,c.signal,scope.unauthorized);setError('');focus.start(trigger);setPhase('review');focus.complete()}
  catch{setError('Choose a source citation, a nonempty replacement (or Clear value), and a rationale of at most 4,096 characters. Values must also be at most 4,096 characters.')}
 }
 async function save(trigger:HTMLElement,retry=false){
  const c=active.current,writer=pending.current;if(lock.current||!c||c.signal.aborted||!writer)return
  lock.current=true;setBusy(true);setError('');focus.start(trigger)
  try{const receipt=await writer.send(retry);if(!c.signal.aborted){setPhase('saved');focus.cancel();scope.onSaved(receipt,trigger)}}
  catch(e){if(!c.signal.aborted){const err=e instanceof CorrectionWriteError?e:new CorrectionWriteError(0,true);setError(err.message);if([401,403,404,409].includes(err.status)){clear();setPhase('blocked')}else if(err.uncertain||retry){setPhase('uncertain')}else{pending.current=null;setPhase('edit')}focus.complete()}}
  finally{if(!c.signal.aborted){lock.current=false;setBusy(false)}}
 }
 const selectedLines=lines?.items??[],lineChoices=line&&!selectedLines.some(l=>l.line_id===line.line_id)?[line,...selectedLines]:selectedLines
 const editable=phase==='edit'&&!busy
 return <Paper component="section" aria-label="Correct invoice fields" variant="outlined" sx={{p:{xs:2,sm:3},my:2,minWidth:0,overflowWrap:'anywhere'}}><Stack spacing={2}>
  <Typography component="h2" variant="h2">Correct invoice fields</Typography>
  <Typography variant="body2">Owner-only changes to recorded inputs. Original evidence and correction history are preserved. This does not resolve an exception or authorize payment.</Typography>
  {phase==='closed'&&<Button aria-disabled={busy} onClick={e=>{if(!lock.current)open(e.currentTarget)}}>Prepare a correction</Button>}
  {busy&&<Typography role="status">{phase==='closed'?'Loading current evidence…':'Working… Do not submit another correction.'}</Typography>}
  {error&&<Alert severity="warning">{error}</Alert>}
  {phase!=='closed'&&<Typography component="h3" variant="subtitle1" tabIndex={-1} ref={focus.target} sx={focusStyle}>{phase==='edit'?'Choose a field and evidence':phase==='review'?'Review correction':phase==='uncertain'?'Correction outcome unconfirmed':phase==='blocked'?'Refresh required':'Correction recorded'}</Typography>}
  {(phase==='edit'||phase==='review')&&<>
   {phase==='edit'&&<Box component="fieldset" disabled={!editable} sx={{border:0,p:0,m:0,minWidth:0}}><Stack spacing={2}>
    <TextField select label="Invoice or line" value={line?.line_id??''} onChange={e=>chooseLine(e.target.value)}><MenuItem value="">Invoice header</MenuItem>{lineChoices.map(l=><MenuItem key={l.line_id} value={l.line_id}>Line {l.line_number??'not numbered'} · {l.item_code??'Unknown item'} · {l.line_id.slice(0,8)}</MenuItem>)}</TextField>
    {lines&&(lineTrail.length>0||lines.next_url)&&<Stack direction="row" sx={{gap:1,flexWrap:'wrap'}}>{lineTrail.length>0&&<Button onClick={e=>page('lines',e.currentTarget,lineTrail.at(-1)!,true)}>Previous invoice lines</Button>}{lines.next_url&&<Button onClick={e=>page('lines',e.currentTarget,lines.next_url!)}>More invoice lines</Button>}</Stack>}
    <TextField select label="Field to correct" value={field} onChange={e=>chooseField(e.target.value)}>{Object.entries(fields).map(([key,name])=><MenuItem key={key} value={key}>{name}</MenuItem>)}</TextField>
    <Typography>Current recorded value: {label(original)}</Typography>
    <TextField label="Replacement value (raw text)" value={raw} disabled={missing} onChange={e=>setRaw(e.target.value)} helperText="Exact text is sent for server validation. No amounts are recalculated."/>
    <FormControlLabel control={<Checkbox checked={missing} onChange={e=>setMissing(e.target.checked)}/>} label="Clear value (record it as missing)"/>
    <TextField label="Reason for correction" multiline minRows={2} value={rationale} onChange={e=>setRationale(e.target.value)} helperText="Explain why the cited evidence supports this change. At most 4,096 characters."/>
    <Typography component="h4" variant="subtitle2">Supporting source citation</Typography>
    <Typography variant="body2">Choose a direct document reference. A reference supports your rationale; it does not confirm a PO or other relationship.</Typography>
    {citation&&<Typography>Selected source: {sourceLabel(citation)} · {humanLabel(citation.column_name??citation.header_name??citation.field_path.split('.').at(-1)??'Source value')}</Typography>}
    <RadioGroup aria-label="Supporting source citation" value={citation?.id??''}>{citationGroups(sources?.items??[],false,'','').filter(g=>g.document!==null).map(g=>{const s=g.references[0];return <Box key={g.key} sx={{borderBottom:1,borderColor:'divider',py:1}}><FormControlLabel sx={{alignItems:'flex-start',m:0}} control={<Radio checked={citation?.id===s.id} onChange={()=>{setCitation(s);setQuote(null)}} value={s.id}/>} label={<Box><Typography variant="body2">{sourceLabel(s)}</Typography><Typography variant="caption">{humanLabel(s.column_name??s.header_name??s.field_path.split('.').at(-1)??'Source value')} · Reference {s.id.slice(0,8)}</Typography></Box>}/></Box>})}</RadioGroup>
    {!citationGroups(sources?.items??[],false,'','').some(g=>g.document!==null)&&<Typography>No direct document citations on this page. Browse another page if available.</Typography>}
    <Stack direction="row" sx={{gap:1,flexWrap:'wrap'}}>{sourceTrail.length>0&&<Button onClick={e=>page('sources',e.currentTarget,sourceTrail.at(-1)!,true)}>Previous source citations</Button>}{sources?.next_url&&<Button onClick={e=>page('sources',e.currentTarget,sources.next_url!)}>More source citations</Button>}</Stack>
   </Stack></Box>}
   {phase==='edit'&&citation&&<Button aria-disabled={busy} onClick={e=>{if(!lock.current)void read(e.currentTarget,async r=>{const q=await r.quotedText(citation);return()=>setQuote(q)})}}>Show selected source value</Button>}
   {quote&&<Box sx={{whiteSpace:'pre-wrap'}}><Typography>{quote.text||'(Empty source value)'}</Typography>{quote.truncated&&<Typography variant="caption">First 4,096 characters only.</Typography>}</Box>}
   {phase==='review'&&<><Typography>{line?`Invoice line ${line.line_number??'not numbered'} · ${line.item_code??'Unknown item'}`:'Invoice header'} · {fieldLabel}</Typography><Typography>Before: {label(original)}</Typography><Typography sx={{whiteSpace:'pre-wrap'}}>Proposed raw replacement: {missing?'No value (missing)':raw}</Typography><Typography sx={{whiteSpace:'pre-wrap'}}>Reason: {rationale}</Typography><Typography>Source: {citation&&sourceLabel(citation)}</Typography></>}
   <Alert severity="info" role="status">A material correction makes previous analyses stale for this batch, including other invoices. It does not recalculate line amounts or invoice totals, confirm evidence links, or rerun checks. Refresh the case after saving; new analysis is a separate action.</Alert>
   <Stack direction="row" sx={{gap:1,flexWrap:'wrap'}}>{phase==='edit'?<Button variant="contained" aria-disabled={busy} onClick={e=>review(e.currentTarget)}>Review correction</Button>:<><Button variant="contained" aria-disabled={busy} onClick={e=>{if(!lock.current)void save(e.currentTarget)}}>Save correction</Button><Button aria-disabled={busy} onClick={()=>{if(!lock.current){pending.current=null;setPhase('edit')}}}>Back to edit</Button></>}<Button aria-disabled={busy} onClick={()=>{if(!lock.current){clear();setPhase('closed');setLineUrl('');setLineTrail([]);setSourceUrl('');setSourceTrail([]);setField('po_number');setRaw(scope.detail.po_number??'');setMissing(false);setError('')}}}>Cancel correction</Button></Stack>
  </>}
  {phase==='uncertain'&&<><Typography>The original value, reason and retry key are locked. No automatic retry has been sent. Refreshing or leaving discards this local retry command; inspect history before starting another correction.</Typography><Button aria-disabled={busy} onClick={e=>{if(!lock.current)void save(e.currentTarget,true)}}>Retry same correction</Button></>}
  {['blocked','uncertain','saved'].includes(phase)&&<Button aria-disabled={busy} onClick={()=>{if(!lock.current)scope.onRefresh()}}>Refresh case</Button>}
 </Stack></Paper>
}
