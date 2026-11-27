import {useEffect,useRef,useState} from 'react'
import {Alert,Box,Button,Checkbox,FormControlLabel,MenuItem,Paper,Radio,RadioGroup,Stack,TextField,Typography} from '@mui/material'
import type {CaseDetail} from './api'
import {sourceReader,SourceReadError,type InvoiceLine,type SourcePage} from './sourceReads'
import {correctionWriter,CorrectionWriteError,fieldCommand,headerFields,lineFields,readCorrectionSources,type CorrectionSource,type CorrectionSources} from './correctionWrites'
import type {Receipt} from './historyReads'
import {usePaginationFocus} from './paginationFocus'
import {runHistoryReader,type RevisionEntry,type RevisionReference} from './runHistoryReads'
import {humanLabel} from './checkPresentation'
import {registerReviewCapture,savedReviewDraft,saveReviewDraft,type ReviewDraft} from './reviewRecovery'
import type {FieldCommand} from './correctionWrites'

type Props={org:string;detail:CaseDetail;actorId:string;unauthorized:()=>void;onRefresh:()=>void;onSaved:(receipt:Receipt,trigger:HTMLElement)=>void}
type Phase='closed'|'edit'|'review'|'uncertain'|'blocked'|'saved'
const fieldHelp:Record<string,string>={
 invoice_number:'Use the invoice identifier as printed, without extra spaces.',
 supplier_id:'Use the supplier identifier as printed. This changes the invoice, not supplier master data.',
 supplier_name:'Use the supplier name as printed, without extra spaces.',
 remit_to_address:'Use the printed remit-to address, within 4,096 characters.',
 invoice_date:'Use a valid calendar date in YYYY-MM-DD format.',
 currency:'Use a three-letter uppercase currency code.',
 tax:'Use zero or a positive number, with up to 2 meaningful decimal places.',
 shipping:'Use zero or a positive number, with up to 2 meaningful decimal places.',
 discount:'Use zero or a positive number, with up to 2 meaningful decimal places.',
 line_number:'Use a positive whole number with no spaces or leading zeros. The stable line identity is unchanged.',
 item_code:'Use the item identifier as printed, without extra spaces.',
 unit:'Use the unit as printed, without extra spaces.',
 po_number:'Use the PO identifier as shown, without extra spaces.',
 po_line_number:'Use a positive whole number with no spaces or leading zeros.',
 quantity:'Use a positive number, with up to 3 meaningful decimal places.',
 unit_price:'Use a positive number, with up to 4 meaningful decimal places.',
 invoice_total:'Use zero or a positive number, with up to 2 meaningful decimal places.',
 line_amount:'Use zero or a positive number, with up to 2 meaningful decimal places.',
}
const label=(v:string|number|null)=>v===null?'No value (missing)':String(v)
const contextOf=(d:CaseDetail)=>({input_revision:d.input_revision,case_version:d.version,accepted_result_id:d.accepted_analysis?.id??null,analysis_current:d.accepted_analysis?.current??false})
const focusStyle={'&:focus-visible':{outline:'2px solid',outlineColor:'primary.main',outlineOffset:4}}
export function CaseCorrection(props:Props){return <Scoped key={JSON.stringify([props.org,props.detail.id,props.actorId,contextOf(props.detail)])} {...props}/>}
function Scoped(props:Props){
 const [scope]=useState(()=>props),[context]=useState(()=>contextOf(props.detail))
 const [headerValues,setHeaderValues]=useState<Record<string,string|null>>(()=>Object.fromEntries(Object.keys(headerFields).filter(k=>Object.hasOwn(props.detail,k)).map(k=>[k,props.detail[k as 'po_number']])))
 const [recovered,setRecovered]=useState(()=>savedReviewDraft('field',scope.detail.id))
 const frozen=useRef<{command:FieldCommand;context:typeof context}|null>(null)
 const latest=useRef<ReviewDraft|null>(null)
 const [interpretation,setInterpretation]=useState<string|null>(null)
 const [phase,setPhase]=useState<Phase>('closed'),[busy,setBusy]=useState(false),[error,setError]=useState('')
 const [lines,setLines]=useState<SourcePage<InvoiceLine>|null>(null),[sources,setSources]=useState<CorrectionSources|null>(null),[names,setNames]=useState<Record<string,string>>({})
 const [lineUrl,setLineUrl]=useState(''),[lineTrail,setLineTrail]=useState<string[]>([])
 const [line,setLine]=useState<InvoiceLine|null>(null),[field,setField]=useState('po_number'),[raw,setRaw]=useState(scope.detail.po_number??''),[missing,setMissing]=useState(false)
 const [citation,setCitation]=useState<CorrectionSource|null>(null),[rationale,setRationale]=useState('')
 const active=useRef<AbortController|null>(null),lock=useRef(false),pending=useRef<ReturnType<typeof correctionWriter>|null>(null)
 const focus=usePaginationFocus()
 useEffect(()=>{const controller=new AbortController();active.current=controller;return()=>controller.abort()},[scope])
 useEffect(()=>registerReviewCapture(()=>saveReviewDraft(latest.current,'field',scope.detail.id)),[scope.detail.id])
 useEffect(()=>{latest.current=phase==='closed'?recovered:phase==='saved'||phase==='blocked'?null:{caseId:scope.detail.id,caseVersion:context.case_version,inputRevision:context.input_revision,kind:'field',values:{field,line:line?.line_id??'',raw,missing,rationale,citation:citation?.id??'',uncertain:phase==='uncertain'||busy&&phase==='review'},command:frozen.current?JSON.stringify(frozen.current.command):null,context:frozen.current?JSON.stringify(frozen.current.context):null};saveReviewDraft(latest.current,'field',scope.detail.id)},[phase,busy,field,line,raw,missing,rationale,citation,context,scope.detail.id])
 const original=line?line[field as keyof InvoiceLine] as string|number|null:headerValues[field]??null
 const fields=line?lineFields:headerFields,fieldLabel=(fields as Record<string,string>)[field]
 const pdfSources=sources?.items.some(source=>source.location_kind==='pdf')??false
 const sourceTextLabel=(source:CorrectionSource)=>source.location_kind==='pdf'?(source.purpose==='document_anchor'?'Document reference; no extracted field value':'Prepared text; not a validated extracted value'):'Source value'
 const sourceLabel=(source:CorrectionSource)=>`${names[source.document_id]??'Source document · '+source.document_id.slice(0,8)} · ${source.location_kind==='pdf'?'PDF page '+source.page:'CSV row '+source.record_number}`
 function clear(){setRecovered(null);pending.current=null;frozen.current=null;saveReviewDraft(null,'field',scope.detail.id);setLines(null);setSources(null);setNames({});setLine(null);setRaw('');setRationale('');setCitation(null)}
 async function read(trigger:HTMLElement,action:(r:ReturnType<typeof sourceReader>)=>Promise<()=>void>){
  const c=active.current;if(lock.current||!c||c.signal.aborted)return
  lock.current=true;setBusy(true);setError('');focus.start(trigger)
  try{const apply=await action(sourceReader(scope.org,scope.detail.id,context,c.signal,scope.unauthorized));if(!c.signal.aborted){apply();focus.complete()}}
  catch(e){if(!c.signal.aborted){clear();setPhase('blocked');setError(e instanceof SourceReadError||e instanceof CorrectionWriteError?e.message:'Current correction evidence could not be loaded. Refresh the case.');focus.complete()}}
  finally{if(!c.signal.aborted){lock.current=false;setBusy(false)}}
 }
 function loadSources(field:string,lineId:string|null){
  return readCorrectionSources(scope.org,scope.detail.id,context,field,lineId,active.current!.signal,scope.unauthorized)
 }
 function open(trigger:HTMLElement){void read(trigger,async r=>{
  const [l,s]=await Promise.all([r.lines(undefined,100),loadSources('po_number',null)]);let n:Record<string,string>={}
  try{n=await r.documentNames(scope.detail.batch_id)}catch(e){if(e instanceof Error&&'status'in e&&[401,403,409].includes(Number(e.status)))throw e}
  return()=>{setLines(l);setSources(s);setNames(n);setPhase('edit')}
 })}
 function restore(trigger:HTMLElement){if(!recovered)return;
  if(recovered.values.uncertain===true&&recovered.command&&recovered.context&&active.current){const stored={command:JSON.parse(recovered.command) as FieldCommand,context:JSON.parse(recovered.context) as typeof context};frozen.current=stored;pending.current=correctionWriter(scope.org,scope.detail.id,stored.context,stored.command,active.current.signal,scope.unauthorized);setPhase('uncertain');setError('Recovered an unconfirmed command. Only an explicit exact retry is available; inspect history before starting another correction.');return}
  void read(trigger,async r=>{
  let p=await r.lines(undefined,100);let found=p.items.find(v=>v.line_id===recovered.values.line)
  const seen=new Set<string>()
  while(recovered.values.line&&!found&&p.next_url){if(seen.has(p.next_url)||seen.size>=100)throw new CorrectionWriteError();seen.add(p.next_url);p=await r.lines(p.next_url,100);found=p.items.find(v=>v.line_id===recovered.values.line)}
  if(recovered.values.line&&!found)throw new CorrectionWriteError(409)
  const f=String(recovered.values.field);if(!Object.hasOwn(found?lineFields:headerFields,f))throw new CorrectionWriteError()
  const sources=await loadSources(f,found?.line_id??null)
  let values=headerValues
  if(!found&&!Object.hasOwn(values,f)){
   const h=runHistoryReader(scope.org,scope.detail.id,active.current!.signal,scope.unauthorized,scope.onRefresh),revisions=await h.discovery('revisions')
   if(revisions.context.case_version!==context.case_version)throw new CorrectionWriteError(409)
   let page=revisions,current=page.items.find(v=>'current_input'in v&&v.current_input) as RevisionEntry|undefined;const seen=new Set<string>();while(!current&&page.next_url){if(seen.has(page.next_url)||seen.size>=100)throw new CorrectionWriteError();seen.add(page.next_url);page=await h.discovery('revisions',page.next_url,revisions.context);current=page.items.find(v=>'current_input'in v&&v.current_input) as RevisionEntry|undefined}
   if(!current)throw new CorrectionWriteError(409);values=(await h.revision(current)).values
  }
  const uncertain=recovered.values.uncertain===true&&!!recovered.command&&!!recovered.context
  let frozenValue:typeof frozen.current=null
  if(uncertain)frozenValue={command:JSON.parse(recovered.command!) as FieldCommand,context:JSON.parse(recovered.context!) as typeof context}
  return()=>{setLines(p);setLine(found??null);setHeaderValues(values);setField(f);setSources(sources);setRaw(String(recovered.values.raw??''));setMissing(recovered.values.missing===true);setRationale(String(recovered.values.rationale??''));setCitation(sources.items.find(v=>v.id===recovered.values.citation)??null)
   if(frozenValue){frozen.current=frozenValue;pending.current=correctionWriter(scope.org,scope.detail.id,frozenValue.context,frozenValue.command,active.current!.signal,scope.unauthorized);setPhase('uncertain');setError('Recovered an unconfirmed command. Only an explicit exact retry is available; inspect history before starting another correction.')}
   else{setPhase('edit');setError(recovered.caseVersion===context.case_version?'Draft restored from tab memory. Review the freshly loaded evidence before saving.':'The case version changed. Draft text was retained; review current values and evidence again.')}
  }
 })}
 function page(trigger:HTMLElement,url:string,previous=false){void read(trigger,async r=>{
  const p=await r.lines(url||undefined,100)
  return()=>{setLines(p);setLineUrl(url);setLineTrail(previous?lineTrail.slice(0,-1):[...lineTrail,lineUrl])}
 })}
 function chooseTarget(next:InvoiceLine|null,nextField:string,trigger:HTMLElement){
  if(lock.current)return
  setInterpretation(null);setCitation(null);setSources(null);setLine(next);setField(nextField);setMissing(false)
  const value=next?next[nextField as keyof InvoiceLine]:headerValues[nextField]
  setRaw(value==null?'':String(value))
  void read(trigger,async()=>{
   let values=headerValues
   if(!next&&!Object.hasOwn(values,nextField)){
    const r=runHistoryReader(scope.org,scope.detail.id,active.current!.signal,scope.unauthorized,scope.onRefresh)
    let p=scope.detail.revision_id?null:await r.discovery('revisions');const binding=p?.context??{case_version:context.case_version}
    if(binding.case_version!==context.case_version)throw new CorrectionWriteError(409)
    let current:RevisionReference|undefined=scope.detail.revision_id?{id:scope.detail.revision_id,revision:context.input_revision,detail_url:`/api/v1/organizations/${scope.org}/cases/${scope.detail.id}/revisions/${scope.detail.revision_id}`,lines_url:`/api/v1/organizations/${scope.org}/cases/${scope.detail.id}/revisions/${scope.detail.revision_id}/lines`,evidence_url:`/api/v1/organizations/${scope.org}/cases/${scope.detail.id}/revisions/${scope.detail.revision_id}/evidence`}:p!.items.find(v=>'current_input'in v&&v.current_input) as RevisionEntry|undefined
    const visited=new Set<string>()
    while(!current&&p?.next_url){if(visited.has(p.next_url)||visited.size>=100)throw new CorrectionWriteError();visited.add(p.next_url);p=await r.discovery('revisions',p.next_url,p.context);current=p.items.find(v=>'current_input'in v&&v.current_input) as RevisionEntry|undefined}
    if(!current||current.revision!==context.input_revision)throw new CorrectionWriteError(409)
    values=(await r.revision(current)).values
   }
   const result=await loadSources(nextField,next?.line_id??null)
   return()=>{setHeaderValues(values);if(!next)setRaw(values[nextField]??'');setSources(result)}
  })
 }
 function chooseLine(value:string,trigger:HTMLElement){
  const next=value?lines?.items.find(l=>l.line_id===value)??line:null
  chooseTarget(next,next?'quantity':'po_number',trigger)
 }
 function review(trigger:HTMLElement){
  if(lock.current)return
  try{if(!citation)throw new CorrectionWriteError(422);const c=active.current;if(!c||c.signal.aborted)return;const command=fieldCommand(context,field,line?.line_id,missing?null:raw,citation.id,rationale);frozen.current={command,context};pending.current=correctionWriter(scope.org,scope.detail.id,context,command,c.signal,scope.unauthorized);setError('');focus.start(trigger);setPhase('review');focus.complete()}
  catch{setError('Choose a source citation, a nonempty replacement (or Clear value), and a rationale of at most 4,096 characters. Values must also be at most 4,096 characters.')}
 }
 async function save(trigger:HTMLElement,retry=false){
  const c=active.current,writer=pending.current;if(lock.current||!c||c.signal.aborted||!writer)return
  lock.current=true;setBusy(true);setError('');focus.start(trigger)
  try{const receipt=await writer.send(retry);if(!c.signal.aborted){setPhase('saved');saveReviewDraft(null,'field',scope.detail.id);focus.cancel();scope.onSaved(receipt,trigger)}}
  catch(e){if(!c.signal.aborted){const err=e instanceof CorrectionWriteError?e:new CorrectionWriteError(0,true);setError(err.status===422&&!retry?err.message+' '+fieldHelp[field]:err.message);if([401,403,404,409].includes(err.status)){clear();setPhase('blocked')}else if(err.uncertain||retry){setPhase('uncertain')}else{pending.current=null;setPhase('edit')}focus.complete()}}
  finally{if(!c.signal.aborted){lock.current=false;setBusy(false)}}
 }
 const selectedLines=[...(lines?.items??[])].sort((a,b)=>(a.line_number??Infinity)-(b.line_number??Infinity)||a.line_id.localeCompare(b.line_id)),lineChoices=line&&!selectedLines.some(l=>l.line_id===line.line_id)?[line,...selectedLines]:selectedLines
 const editable=phase==='edit'&&!busy
 return <Paper component="section" aria-label="Correct invoice fields" variant="outlined" sx={{p:{xs:2,sm:3},my:2,minWidth:0,overflowWrap:'anywhere'}}><Stack spacing={2}>
  <Typography id="correct-invoice-fields" component="h2" variant="h2" tabIndex={-1} sx={{...focusStyle,scrollMarginTop:100}}>Correct invoice fields</Typography>
  <Typography variant="body2">Owner-only changes to recorded inputs. Original evidence and correction history are preserved. This does not resolve an exception or authorize payment.</Typography>
  {phase==='closed'&&recovered&&<Button aria-disabled={busy} onClick={e=>restore(e.currentTarget)}>Restore correction draft</Button>}
  {phase==='closed'&&recovered?.values.uncertain!==true&&<Button aria-disabled={busy} onClick={e=>{if(!lock.current)open(e.currentTarget)}}>Prepare a correction</Button>}
  {busy&&<Typography role="status">{phase==='closed'?'Loading current evidence…':'Working… Do not submit another correction.'}</Typography>}
  {error&&<Alert severity="warning">{error}</Alert>}
  {phase!=='closed'&&<Typography component="h3" variant="subtitle1" tabIndex={-1} ref={focus.target} sx={focusStyle}>{phase==='edit'?'Choose a field and evidence':phase==='review'?'Review correction':phase==='uncertain'?'Correction outcome unconfirmed':phase==='blocked'?'Refresh required':'Correction recorded'}</Typography>}
  {(phase==='edit'||phase==='review')&&<>
   {phase==='edit'&&<Box component="fieldset" disabled={!editable} sx={{border:0,p:0,m:0,minWidth:0}}><Stack spacing={2}>
    <TextField select label="Invoice or line" value={line?.line_id??'header'} onChange={e=>chooseLine(e.target.value==='header'?'':e.target.value,e.currentTarget)}><MenuItem value="header">Invoice header</MenuItem>{lineChoices.map(l=><MenuItem key={l.line_id} value={l.line_id}>Line {l.line_number??'not numbered'} · {l.item_code??'Unknown item'} · {l.line_id.slice(0,8)}</MenuItem>)}</TextField>
    {lines&&(lineTrail.length>0||lines.next_url)&&<Stack direction="row" sx={{gap:1,flexWrap:'wrap'}}>{lineTrail.length>0&&<Button onClick={e=>page(e.currentTarget,lineTrail.at(-1)!,true)}>Previous invoice lines</Button>}{lines.next_url&&<Button onClick={e=>page(e.currentTarget,lines.next_url!)}>More invoice lines</Button>}</Stack>}
    <TextField select label="Field to correct" value={field} onChange={e=>chooseTarget(line,e.target.value,e.currentTarget)}>{Object.entries(fields).map(([key,name])=><MenuItem key={key} value={key}>{name}</MenuItem>)}</TextField>
    <Typography>Current recorded value: {label(original)}</Typography>
    {(line||scope.detail.revision_id)&&<Button onClick={e=>void read(e.currentTarget,async r=>{const classifications=await r.classifications(line?'lines':'revisions',line?.id??scope.detail.revision_id!);return()=>setInterpretation(classifications?humanLabel(classifications[field]??'not recorded'):'Incomplete classification record; no interpretation inferred')})}>Inspect current field interpretation</Button>}{interpretation&&<Typography>Recorded interpretation: {interpretation}</Typography>}
    <TextField id="field-correction-replacement" label="Replacement value (raw text)" value={raw} disabled={missing} onChange={e=>setRaw(e.target.value)} helperText={fieldHelp[field]}/>
    <FormControlLabel control={<Checkbox checked={missing} onChange={e=>setMissing(e.target.checked)}/>} label="Clear value (record it as missing)"/>
    <TextField id="field-correction-reason" label="Reason for correction" multiline minRows={2} value={rationale} onChange={e=>setRationale(e.target.value)} helperText="Explain why you are changing the recorded value. At most 4,096 characters."/>
    <Typography component="h4" variant="subtitle2">{pdfSources?'PDF source reference':'Original source cell'}</Typography>
    <Typography variant="body2">{pdfSources?'Choose a prepared PDF reference for this target. It supports your correction history; it does not claim the replacement was printed in the PDF.':'Choose a cell from this invoice for the selected field. For a line field, only cells from that line are shown.'}</Typography>
    <RadioGroup aria-label={pdfSources?'PDF source reference':'Original source cell'} value={citation?.id??''} onChange={(_,id)=>setCitation(sources?.items.find(item=>item.id===id)??null)}>
     {sources?.items.map(source=><FormControlLabel key={source.id} value={source.id} control={<Radio/>} sx={{m:0,alignItems:'flex-start'}} label={<Box>
      <Typography variant="body2">{sourceLabel(source)} · {fieldLabel}</Typography>
      <Typography variant="body2" sx={{whiteSpace:'pre-wrap'}}>{sourceTextLabel(source)}: {source.value||'(Empty source value)'}{source.truncated?' (preview truncated)':''}</Typography>
     </Box>}/>)}
    </RadioGroup>
    {sources?.items.length===0&&<Typography>No source cell was found for this field. Choose another field or inspect the original invoice.</Typography>}
    {sources?.has_more&&<Typography>Showing the first 100 matching cells in invoice order.</Typography>}
   </Stack></Box>}
   {phase==='review'&&<><Typography>{line?`Invoice line ${line.line_number??'not numbered'} · ${line.item_code??'Unknown item'}`:'Invoice header'} · {fieldLabel}</Typography><Typography>Before: {label(original)}</Typography><Typography sx={{whiteSpace:'pre-wrap'}}>Proposed raw replacement: {missing?'No value (missing)':raw}</Typography><Typography sx={{whiteSpace:'pre-wrap'}}>Reason: {rationale}</Typography><Typography>Source: {citation&&sourceLabel(citation)}</Typography>{citation&&<Typography sx={{whiteSpace:'pre-wrap'}}>{citation.location_kind==='pdf'?sourceTextLabel(citation):'Original cell value'}: {citation.value||'(Empty source value)'}{citation.truncated?' (preview truncated)':''}</Typography>}</>}
   <Alert severity="info" role="status">A material correction makes previous analyses stale for this batch, including other invoices. It does not recalculate line amounts or invoice totals, confirm evidence links, or rerun checks. Refresh the case after saving; new analysis is a separate action.</Alert>
   <Stack direction="row" sx={{gap:1,flexWrap:'wrap'}}>{phase==='edit'?<Button variant="contained" aria-disabled={busy} onClick={e=>review(e.currentTarget)}>Review correction</Button>:<><Button variant="contained" aria-disabled={busy} onClick={e=>{if(!lock.current)void save(e.currentTarget)}}>Save correction</Button><Button aria-disabled={busy} onClick={()=>{if(!lock.current){pending.current=null;setPhase('edit')}}}>Back to edit</Button></>}<Button aria-disabled={busy} onClick={()=>{if(!lock.current){clear();setPhase('closed');setLineUrl('');setLineTrail([]);setField('po_number');setRaw(scope.detail.po_number??'');setMissing(false);setError('')}}}>Cancel correction</Button></Stack>
  </>}
  {phase==='uncertain'&&<Button aria-disabled={busy} onClick={()=>{if(!lock.current&&window.confirm('This correction may already be saved. Discard the local retry and inspect history before preparing another correction?')){clear();setPhase('closed')}}}>Discard unconfirmed correction retry</Button>}
  {phase==='uncertain'&&<><Typography>The original value, reason and retry key are locked. No automatic retry has been sent. A page reload or leaving discards this local retry command; inspect history before starting another correction.</Typography><Button aria-disabled={busy} onClick={e=>{if(!lock.current)void save(e.currentTarget,true)}}>Retry same correction</Button></>}
  {['blocked','uncertain','saved'].includes(phase)&&<Button aria-disabled={busy} onClick={()=>{if(!lock.current)scope.onRefresh()}}>Refresh case</Button>}
 </Stack></Paper>
}
