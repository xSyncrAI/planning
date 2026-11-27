import {useEffect,useRef,useState} from 'react'
import {Alert,Box,Button,Paper,Stack,Typography} from '@mui/material'
import {historySections,runHistoryReader,RunReadError,type RunContext,type RunEntry,type RevisionEntry,type SelectedRun,type HistoricalItem,type RevisionValue,type RevisionPage,type RevisionReference} from './runHistoryReads'
import {humanLabel} from './checkPresentation'
import {decisionClient,type DecisionRecord} from './decisionApi'
import {RecordedDecision,LegacyRationale} from './CaseDecisions'
import {usePaginationFocus} from './paginationFocus'
import {registerReviewCapture,savedReviewIntent,saveReviewIntent,restoreReviewPosition} from './reviewRecovery'

type Props={org:string;caseId:string;unauthorized:()=>void;onDenied:()=>void;onRefresh:()=>void}
const shown=(v:unknown)=>v===null?'No value (missing)':typeof v==='string'?(v===''?'(Empty value)':v):JSON.stringify(v,null,2)
const applicability=(v:boolean|null)=>v===null?'Unknown':v?'Applicable':'Not applicable'
export function CaseRunHistory(props:Props){return <Reader key={props.org+props.caseId} {...props}/>}
function Reader(props:Props){
 const [recovered]=useState(()=>savedReviewIntent(props.caseId))
 const intent=useRef<Parameters<typeof saveReviewIntent>[0]|null>(null)
 const [kind,setKind]=useState<'runs'|'revisions'|null>(null),[entries,setEntries]=useState<(RunEntry|RevisionEntry)[]>([]),[binding,setBinding]=useState<RunContext|null>(null),[next,setNext]=useState<string|null>(null)
 const [selected,setSelected]=useState<SelectedRun|null>(null),[revision,setRevision]=useState<RevisionValue|null>(null),[revisionEntry,setRevisionEntry]=useState<RevisionReference|null>(null),[revisionPage,setRevisionPage]=useState<RevisionPage|null>(null),[revisionKind,setRevisionKind]=useState<'lines'|'evidence'>('lines')
 const [section,setSection]=useState<string|null>(null),[items,setItems]=useState<HistoricalItem[]>([]),[sectionNext,setSectionNext]=useState<string|null>(null),[exact,setExact]=useState<{label:string;value:unknown}|null>(null)
 const [revisionUrl,setRevisionUrl]=useState(''),[revisionTrail,setRevisionTrail]=useState<string[]>([])
 const [listUrl,setListUrl]=useState(''),[listTrail,setListTrail]=useState<string[]>([]),[sectionUrl,setSectionUrl]=useState(''),[sectionTrail,setSectionTrail]=useState<string[]>([])
 const [partial,setPartial]=useState<{label:string;url:string;offset:number;raw:string;bytes:number}|null>(null)
 const [receipt,setReceipt]=useState<DecisionRecord|null>(null)
 const [busy,setBusy]=useState(false),[error,setError]=useState<string|null>(null)
 const controller=useRef<AbortController|null>(null),locked=useRef(false),focus=usePaginationFocus(),warning=usePaginationFocus()
 useEffect(()=>{controller.current=new AbortController();return()=>controller.current?.abort()},[])
 useEffect(()=>registerReviewCapture(()=>{if(intent.current)saveReviewIntent(intent.current)}),[])
 useEffect(()=>{intent.current=!kind&&recovered?recovered:{caseId:props.caseId,view:kind,selected:selected?.run.id??revision?.id??null,section,page:listUrl||null,trail:listTrail,sectionPage:sectionUrl||null,sectionTrail,revisionNumber:revision?.revision.toString(),revisionPage:revisionUrl||null,revisionTrail,revisionKind};saveReviewIntent(intent.current)},[props.caseId,kind,selected,revision,section,listUrl,listTrail,sectionUrl,sectionTrail,revisionUrl,revisionTrail,revisionKind])
 useEffect(()=>{
  if(!recovered?.view||!controller.current)return
  const c=controller.current,r=runHistoryReader(props.org,props.caseId,c.signal,props.unauthorized,props.onDenied)
  locked.current=true;setBusy(true)
  void (async()=>{
   const p=await r.discovery(recovered.view!,recovered.page??undefined);let selectedRun:SelectedRun|null=null,values:HistoricalItem[]=[],more:string|null=null,revisionValues:RevisionPage|null=null
   if(recovered.view==='runs'&&recovered.selected){selectedRun=await r.selected(recovered.selected);if(recovered.section&&historySections.includes(recovered.section as typeof historySections[number])){const section=await r.section(selectedRun,recovered.section as typeof historySections[number],recovered.sectionPage??undefined);values=section.items;more=section.next_url}}
   let h:RevisionValue|null=null,entry:RevisionReference|null=null
   if(recovered.view==='revisions'&&recovered.selected&&recovered.revisionNumber){const detail=`/api/v1/organizations/${props.org}/cases/${props.caseId}/revisions/${recovered.selected}`;entry={id:recovered.selected,revision:recovered.revisionNumber,detail_url:detail,lines_url:detail+'/lines',evidence_url:detail+'/evidence'};h=await r.revision(entry);if(recovered.revisionKind)revisionValues=await r.revisionPage(entry,recovered.revisionKind,recovered.revisionPage??undefined)}
   if(c.signal.aborted)return;setKind(recovered.view);setListUrl(recovered.page??'');setListTrail(recovered.trail??[]);setSectionUrl(recovered.sectionPage??'');setSectionTrail(recovered.sectionTrail??[]);setEntries(p.items);setBinding(p.context);setNext(p.next_url);setSelected(selectedRun);setItems(values);setSectionNext(more);setRevisionPage(revisionValues);setRevisionKind(recovered.revisionKind??'lines');setRevisionUrl(recovered.revisionPage??'');setRevisionTrail(recovered.revisionTrail??[]);setSection(recovered.section);setRevision(h);setRevisionEntry(entry);restoreReviewPosition()
  })().catch(e=>{if(!c.signal.aborted)setError(e instanceof Error?e.message:'History could not be restored. Refresh the case.')}).finally(()=>{if(!c.signal.aborted){locked.current=false;setBusy(false)}})
 },[recovered,props.org,props.caseId])
 async function read(trigger:HTMLElement,action:(r:ReturnType<typeof runHistoryReader>)=>Promise<()=>void>){
  const c=controller.current;if(!c||locked.current||c.signal.aborted)return
  locked.current=true;setBusy(true);setError(null);warning.start(trigger);focus.start(trigger)
  try{const commit=await action(runHistoryReader(props.org,props.caseId,c.signal,props.unauthorized,props.onDenied));if(!c.signal.aborted){commit();warning.cancel();focus.complete()}}
  catch(e){if(!c.signal.aborted){setReceipt(null);setSelected(null);setRevision(null);setRevisionPage(null);setItems([]);setExact(null);setError(e instanceof RunReadError?e.message:'Historical inspection is unavailable. Retry the read.');focus.cancel();warning.complete()}}
  finally{if(!c.signal.aborted){locked.current=false;setBusy(false)}}
 }
 function clear(){setRevisionUrl('');setRevisionTrail([]);setReceipt(null);setSelected(null);setRevision(null);setRevisionPage(null);setItems([]);setExact(null);setPartial(null);setSection(null);setSectionUrl('');setSectionTrail([]);setSectionNext(null)}
 function list(k:'runs'|'revisions',button:HTMLElement,url='',previous=false){void read(button,async r=>{const p=await r.discovery(k,url||undefined,url?binding??undefined:undefined);return()=>{clear();setKind(k);setEntries(p.items);setBinding(p.context);setNext(p.next_url);setListUrl(url);setListTrail(previous?listTrail.slice(0,-1):url?[...listTrail,listUrl]:[])}})}
 function loadSection(k:typeof historySections[number],button:HTMLElement,url='',previous=false){if(!selected)return;void read(button,async r=>{const p=await r.section(selected,k,url||undefined);return()=>{setSection(k);setItems(p.items);setSectionNext(p.next_url);setExact(null);setPartial(null);setReceipt(null);setSectionUrl(url);setSectionTrail(previous?sectionTrail.slice(0,-1):url?[...sectionTrail,sectionUrl]:[])}})}
 function loadRevision(k:'lines'|'evidence',button:HTMLElement,url='',previous=false){if(!revisionEntry)return;void read(button,async r=>{const p=await r.revisionPage(revisionEntry,k,url||undefined);return()=>{setRevisionKind(k);setRevisionPage(p);setRevisionUrl(url);setRevisionTrail(previous?revisionTrail.slice(0,-1):url?[...revisionTrail,revisionUrl]:[])}})}
 async function exactValue(button:HTMLElement,label:string,url:string,prior:typeof partial=null){if(!selected)return;const pinned=selected;void read(button,async r=>{
  const f=await r.fragment(pinned,url,prior?.offset??0),raw=(prior?.raw??'')+f.text,bytes=(prior?.bytes??0)+new TextEncoder().encode(f.text).length
  if(bytes>1048576)return()=>{setError('Exact value exceeds the 1 MiB browser inspection limit. Only an incomplete fragment was read; no structured value is displayed.');setExact(null);setPartial(null)}
  if(f.next_url)return()=>{setExact(null);setPartial({label,url:f.next_url!,offset:f.next_offset!,raw,bytes})}
  let value:unknown;try{value=JSON.parse(raw)}catch{throw new RunReadError()}
  return()=>{setPartial(null);setExact({label,value})}
 })}
 return <Paper variant="outlined" sx={{p:{xs:2,sm:3},my:2,minWidth:0,overflowWrap:'anywhere'}}><Stack spacing={2}>
  <Typography variant="h2" component="h2" id="review-run-history" ref={focus.target} tabIndex={-1}>Revisions and analysis runs</Typography>
  <Typography>Inspect immutable inputs and retained runs. Historical findings do not establish the current case outcome.</Typography>
  <Stack direction="row" sx={{gap:1,flexWrap:'wrap'}}><Button aria-disabled={busy} onClick={e=>list('revisions',e.currentTarget)}>Revisions</Button><Button aria-disabled={busy} onClick={e=>list('runs',e.currentTarget)}>Analysis runs</Button></Stack>
  {busy&&<Typography role="status">Loading historical records…</Typography>}
  {error&&<Alert severity="warning"><Typography ref={warning.target} component="h3" tabIndex={-1}>History unavailable</Typography>{error}<Button onClick={props.onRefresh}>Refresh case</Button></Alert>}
  {kind&&<Box component="section" aria-label={kind==='runs'?'Analysis run list':'Revision list'}><Typography component="h3" tabIndex={-1}>{kind==='runs'?'Retained analysis runs':'Immutable input revisions'}</Typography>
   {!entries.length&&!busy&&<Typography>No records on this page.</Typography>}
   {entries.map(entry=><Box key={entry.id} sx={{my:2,p:2,border:1,borderColor:'divider',borderRadius:1}}>{'processing' in entry?<><Typography>Input revision {entry.input_revision} · {humanLabel(entry.processing)} · {entry.disposition?humanLabel(entry.disposition):'No disposition'}</Typography><Typography>{entry.active?'Active request · ':''}{entry.accepted?'Accepted result · ':''}{entry.analysis_current?'Current analysis':'Historical or unavailable analysis'} · Availability: {humanLabel(entry.availability)}</Typography><Button aria-disabled={busy} onClick={e=>void read(e.currentTarget,async r=>{const v=await r.selected(entry.id);return()=>{clear();setSelected(v)}})}>Inspect run</Button></>:<><Typography>Revision {entry.revision} · {entry.current_input?'Current input':'Historical input'} · Membership: {humanLabel(entry.membership_quality)}</Typography><Button aria-disabled={busy} onClick={e=>void read(e.currentTarget,async r=>{const v=await r.revision(entry);return()=>{clear();setRevision(v);setRevisionEntry(entry)}})}>Inspect revision</Button></>}<Typography variant="body2"><time dateTime={entry.created_at}>{new Date(entry.created_at).toLocaleString(undefined,{timeZoneName:'short'})}</time></Typography></Box>)}
   {listTrail.length>0&&<Button aria-disabled={busy} onClick={e=>list(kind,e.currentTarget,listTrail.at(-1)!,true)}>Previous {kind}</Button>}{next&&<Button aria-disabled={busy} onClick={e=>list(kind,e.currentTarget,next!)}>More {kind==='runs'?'runs':'revisions'}</Button>}<Button aria-disabled={busy} onClick={e=>list(kind,e.currentTarget)}>Refresh {kind}</Button>
  </Box>}
  {revision&&revisionEntry&&<Box component="section" aria-label="Selected input revision"><Typography component="h3">Input revision {revision.revision}</Typography><Typography>Membership proof: {humanLabel(revision.link_membership_quality??'unknown')}. Original source records remain unchanged.</Typography><Box component="dl">{Object.entries(revision.values).map(([k,v])=><Box key={k}><Typography component="dt">{humanLabel(k)}</Typography><Typography component="dd" sx={{whiteSpace:'pre-wrap'}}>{shown(v)}</Typography></Box>)}</Box>
   {(['lines','evidence'] as const).map(k=><Button key={k} aria-disabled={busy} onClick={e=>loadRevision(k,e.currentTarget)}>Inspect revision {k}</Button>)}
   {revisionPage&&<><Typography component="h4">Revision {revisionKind}</Typography>{revisionPage.items.map((v,index)=><Box component="pre" key={v.id===null?'legacy-'+index:String(v.id)} sx={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{JSON.stringify(v,null,2)}</Box>)}{!revisionPage.items.length&&<Typography>No {revisionKind} on this page.</Typography>}{revisionTrail.length>0&&<Button aria-disabled={busy} onClick={e=>loadRevision(revisionKind,e.currentTarget,revisionTrail.at(-1)!,true)}>Previous revision {revisionKind}</Button>}{revisionPage.next_url&&<Button aria-disabled={busy} onClick={e=>loadRevision(revisionKind,e.currentTarget,revisionPage.next_url!)}>More revision {revisionKind}</Button>}</>}
  </Box>}
  {selected&&<Box component="section" aria-label="Selected historical run"><Typography component="h3">Selected run · input revision {selected.run.input_revision}</Typography><Typography>Run availability: {humanLabel(selected.context.availability)}. Acceptance applicability: {humanLabel(selected.context.acceptance_applicability)}. {selected.context.selected_run_is_accepted?'This is the currently accepted result.':'This is not the currently accepted result.'}</Typography><Box component="pre" sx={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{JSON.stringify(selected.run.configuration,null,2)}</Box>
   {selected.context.availability!=='available'&&<Alert severity="info">Findings were not produced, are unsupported, or cannot be safely read for this run. No current findings are substituted.</Alert>}
   <Stack direction="row" sx={{gap:1,flexWrap:'wrap'}}>{historySections.map(k=><Button key={k} aria-disabled={busy} onClick={e=>loadSection(k,e.currentTarget)}>{humanLabel(k.replaceAll('/',' '))}</Button>)}{selected.versions_url&&<Button aria-disabled={busy} onClick={e=>void exactValue(e.currentTarget,'Versions',selected.versions_url!)}>Exact versions</Button>}</Stack>
   {section&&<Box><Typography component="h4">{humanLabel(section.replaceAll('/',' '))}</Typography>{items.map(item=><Box key={item.id} sx={{my:2}}><Typography component="h5">{item.label}</Typography><Typography sx={{whiteSpace:'pre-wrap'}}>{item.value_preview}</Typography><Typography variant="caption">Preview {item.incomplete?'(incomplete)':'(complete)'} · inspect exact JSON for full recorded values.</Typography>{item.decision_id&&<><Typography>Committed receipt: {item.decision_id}</Typography><Button aria-disabled={busy} onClick={e=>void read(e.currentTarget,async()=>{const value=await decisionClient(props.org,props.caseId,controller.current!.signal,props.unauthorized,props.onDenied).receipt(item.decision_id!);return()=>setReceipt(value)})}>Inspect committed receipt</Button><Typography>At acceptance: {applicability(item.at_acceptance)} · {item.acceptance_reason??'Proof not recorded'}</Typography><Typography>Currently: {applicability(item.currently_applicable)} · {item.current_reason??'Proof not recorded'}</Typography></>}<Box><Button aria-disabled={busy} onClick={e=>void exactValue(e.currentTarget,item.label,item.value_url)}>Inspect exact value</Button></Box></Box>)}{!items.length&&<Typography>No retained entries on this page.</Typography>}{sectionTrail.length>0&&<Button aria-disabled={busy} onClick={e=>loadSection(section as typeof historySections[number],e.currentTarget,sectionTrail.at(-1)!,true)}>Previous historical entries</Button>}{sectionNext&&<Button aria-disabled={busy} onClick={e=>loadSection(section as typeof historySections[number],e.currentTarget,sectionNext)}>More historical entries</Button>}</Box>}
   {receipt&&<RecordedDecision record={receipt} legacy={<LegacyRationale org={props.org} caseId={props.caseId} record={receipt} unauthorized={props.unauthorized} denied={props.onDenied}/>}/>}
   {partial&&<Box><Typography component="h4">{partial.label} — incomplete JSON fragment</Typography><Typography>Loaded {partial.bytes} bytes. This is incomplete raw JSON; it is not a structured value.</Typography><Box component="pre" sx={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{partial.raw}</Box><Button aria-disabled={busy} onClick={e=>void exactValue(e.currentTarget,partial.label,partial.url,partial)}>Continue exact value</Button></Box>}
   {exact&&<Box><Typography component="h4">{exact.label} — complete recorded JSON</Typography><Box component="pre" sx={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{JSON.stringify(exact.value,null,2)}</Box></Box>}
  </Box>}
 </Stack></Paper>
}
