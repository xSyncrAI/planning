import { surfaces } from '../theme/theme'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Alert, Box, Button, Checkbox, Chip, Dialog, DialogActions, DialogContent, DialogTitle, Divider, FormControlLabel, LinearProgress, Paper, Stack, TextField, Typography } from '@mui/material'
import ShieldOutlined from '@mui/icons-material/ShieldOutlined'
import FactCheckOutlined from '@mui/icons-material/FactCheckOutlined'
import TableChartOutlined from '@mui/icons-material/TableChartOutlined'
import DownloadOutlined from '@mui/icons-material/DownloadOutlined'
import FolderOutlined from '@mui/icons-material/FolderOutlined'
import DescriptionOutlined from '@mui/icons-material/DescriptionOutlined'
import UploadOutlined from '@mui/icons-material/UploadOutlined'
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router'
import { useAppSelector } from '../session/store'
import { useSessionRuntime } from '../session/context'
import { uploadSelection } from './selection'
import { consumeBatchIntent } from './creationIntent'
import { AnalysisStart } from './AnalysisStart'
import { AiUsage } from './AiUsage'
import { createIntakeClient, IntakeError, selectable, uuid, type Batch, type Document, type Inspection, type IntakeClient, type Page } from './api'

const rowStyle = { p: 2.5, gap: 2, alignItems: { xs: 'flex-start', sm: 'center' }, flexDirection: { xs: 'column', sm: 'row' } } as const
const safe = (d: Document) => ['validated','finalized'].includes(d.state) && d.validation?.state === 'succeeded'
const reason: Record<string,string> = {
  scanner_unavailable:'Scanner unavailable. Validation will retry when scanning recovers.', dependency_unavailable:'A validation dependency is unavailable.',
  extraction_deferred:'PDF fields are extracted during analysis; inspect the case for results.', unsupported_layout:'This layout is not supported by normalization.', invalid_mapping:'The structured fields could not be mapped.',
  malware_detected:'Security scan rejected this file.', type_mismatch:'Detected content does not match its declared format.', unsupported_content:'This content is not supported.',
  pdf_preparation_unavailable:'PDF preparation is temporarily unavailable. It will retry.',pdf_preparation_resource_limit:'PDF preparation reached its resource limit.',pdf_preparation_failed:'PDF preparation could not finish.',storage_integrity:'Stored evidence could not pass integrity checks.', normalization_resource_limit:'Normalization reached its resource limit.',
}
function finding(value?: string | null) { return value ? reason[value] ?? value.replaceAll('_',' ') : '' }
function pending(data: Inspection) { return data.intakes.some(o => o.attempts.some(a => a.kind === 'initial' && a.state === 'receiving') || o.documents.some(d => [d.validation?.state,d.normalization?.state,d.preparation?.state].some(v => v && ['pending','running','retry_wait'].includes(v)) || d.validation?.detected_profile==='pdf'&&d.preparation===null)) }
function disposition(data: Inspection, excluded: string[]) {
  const docs = data.intakes.flatMap(o => o.documents)
  const good = docs.filter(safe).map(d => d.id).sort()
  const bad = docs.filter(d => d.state === 'failed' && d.validation?.state === 'failed').map(d => d.id).sort()
  const active = data.intakes.some(o => o.attempts.some(a => a.kind === 'initial' && a.state === 'receiving'))
  return { good, bad, allowed: data.state === 'staging' && good.length > 0 && good.length + bad.length === docs.length && !active && bad.every(id => excluded.includes(id)) }
}
function Status({doc}:{doc:Document}) {
  return <Stack spacing={.5} sx={{ mt: 1 }}><Typography variant="body2" sx={{display:"flex",alignItems:"center",gap:.75,color:doc.validation?.state==='succeeded'?'#32785d':doc.validation?.state==='failed'?'error.main':'text.secondary'}}><ShieldOutlined sx={{fontSize:16}}/>Security: {doc.validation?.state ?? doc.state}{doc.validation?.reason ? ` · ${finding(doc.validation.reason)}` : ''}</Typography>
    {doc.validation?.detected_profile==='pdf'?<><Typography variant="body2" color="text.secondary">PDF preparation: {doc.preparation?.state==='succeeded'?'ready for analysis':doc.preparation?.state??'not started'}{doc.preparation?.reason?` · ${finding(doc.preparation.reason)}`:''}</Typography><Typography variant="body2" color="text.secondary">PDF fields are extracted during analysis; inspect the case for results.</Typography></>:<Typography variant="body2" color="text.secondary" sx={{display:"flex",alignItems:"center",gap:.75}}><FactCheckOutlined sx={{fontSize:16,color:doc.normalization?.state==='succeeded'?'#4766a0':'inherit'}}/>Normalization: {doc.normalization?.state ?? 'not started'}{doc.normalization?.reason ? ` · ${finding(doc.normalization.reason)}` : ''}</Typography>}
    {doc.failure_code && <Typography variant="body2" color="error">{finding(doc.failure_code)}</Typography>}
    {doc.disposition && <Typography variant="caption">Intake membership: {doc.disposition}</Typography>}</Stack>
}
function FinalizationWarning({documents}:{documents:Document[]}) {
  const safeFiles=documents.filter(safe)
  const blocked=safeFiles.filter(d=>['failed','deferred'].includes(d.normalization?.state??''))
  const waiting=safeFiles.filter(d=>!d.normalization||['pending','running','retry_wait'].includes(d.normalization.state))
  return <>
    {!!blocked.length&&<Alert role="status" aria-live="polite" aria-label="File preparation warning" severity="warning" sx={{mb:2,overflowWrap:'anywhere'}}>
      <Typography sx={{fontWeight:600}}>This batch cannot currently be analyzed.</Typography>
      <Typography variant="body2">These files passed security checks, but their preparation failed or is deferred:</Typography>
      <Box component="ul" sx={{my:1,pl:3}}>{blocked.map(d=><Box component="li" key={d.id}><Box component="span">{d.filename}</Box> ({d.normalization?.state==='deferred'?'preparation deferred':'preparation failed'})</Box>)}</Box>
      <Typography variant="body2">These files cannot be removed or excluded from this batch. Create a new batch with corrected files or formats supported by the current analysis flow. Only an owner can start analysis once the new batch is ready.</Typography>
    </Alert>}
    {!!waiting.length&&<Alert role="status" aria-live="polite" aria-label="File preparation in progress" severity="info" sx={{mb:2,overflowWrap:'anywhere'}}>
      <Typography sx={{fontWeight:600}}>File preparation is not finished.</Typography>
      <Box component="ul" sx={{my:1,pl:3}}>{waiting.map(d=><Box component="li" key={d.id}>{d.filename}</Box>)}</Box>
      <Typography variant="body2">The result is not known yet. Preparation may succeed, fail or be deferred. You can wait for it to finish before finalizing. Analysis cannot start until every included file is prepared successfully.</Typography>
    </Alert>}
  </>
}
function Heading({title,subtitle,action}:{title:string;subtitle:string;action?:React.ReactNode}) {
  useEffect(() => { document.title = `xSyncrAI · ${title}`; document.querySelector<HTMLElement>('h1')?.focus() },[title])
  return <Stack spacing={1.5} sx={{mb:3}}><Typography variant="overline" color="text.secondary">{title === 'Evidence library' ? 'Evidence / Library' : 'Intake / Batches'}</Typography><Stack direction={{xs:'column',sm:'row'}} sx={{gap:2,justifyContent:"space-between"}}><Typography component="h1" variant="h1" tabIndex={-1}>{title}</Typography>{action}</Stack><Typography color="text.secondary">{subtitle}</Typography></Stack>
}
function Preview({value,onClose}:{value:{url:string;text?:string;type:string;filename:string}|null;onClose:()=>void}) {
  return <Dialog open={!!value} onClose={onClose} fullWidth maxWidth="lg"><DialogTitle sx={{overflowWrap:'anywhere'}}>{value?.filename}</DialogTitle><DialogContent>
    {value?.type === 'application/pdf' ? <Box component="iframe" title="Original PDF evidence" src={value.url} sx={{border:0,width:'100%',height:'65vh'}} /> : <Box component="pre" sx={{whiteSpace:'pre-wrap',overflowWrap:'anywhere',fontFamily:'monospace'}}>{value?.text}</Box>}
    <Typography variant="caption">Original evidence. Reconciliation clearance does not authorize payment.</Typography></DialogContent><DialogActions><Button component="a" href={value?.url} download={value?.filename}>Download original</Button><Button onClick={onClose}>Close evidence</Button></DialogActions></Dialog>
}
function useEvidence(client:IntakeClient, signal:AbortSignal, fail:(e:unknown)=>void) {
  const [value,setValue] = useState<{url:string;text?:string;type:string;filename:string}|null>(null)
  const [busy,setBusy] = useState(false); const url = useRef<string|null>(null)
  const close = useCallback(() => { if(url.current) URL.revokeObjectURL(url.current); url.current=null; setValue(null) },[])
  useEffect(() => () => { if(url.current) URL.revokeObjectURL(url.current) },[])
  async function open(doc:Document) {
    if (busy) return
    setBusy(true); close()
    try {
      const result = await client.content(doc.id); if(signal.aborted) return
      const text = result.type === 'text/plain' ? await result.blob.text() : undefined
      if(signal.aborted) return
      url.current = URL.createObjectURL(result.blob)
      if(result.type === 'text/csv') { const a=document.createElement('a');a.href=url.current;a.download=result.filename;a.click();URL.revokeObjectURL(url.current);url.current=null }
      else setValue({url:url.current,text,type:result.type,filename:result.filename})
    } catch(e) { if(!signal.aborted) fail(e) } finally { if(!signal.aborted) setBusy(false) }
  }
  return { open,busy,preview:<Preview value={value} onClose={close} /> }
}
function ErrorNotice({error,retry,recheck}:{error:unknown;retry:()=>void;recheck:()=>void}) {
  if(!error) return null
  return <Alert severity="error" action={<Button color="inherit" onClick={error instanceof IntakeError && error.status === 403 ? recheck : retry}>{error instanceof IntakeError && error.status === 403 ? 'Recheck access' : 'Refresh'}</Button>} sx={{mb:2,overflowWrap:'anywhere'}}>
    {error instanceof Error ? error.message : 'The intake service could not confirm this request.'}{error instanceof IntakeError && error.correlation && <Typography variant="caption" component="div">Reference: {error.correlation}</Typography>}</Alert>
}
export function IntakeWorkspace({kind}:{kind:'batches'|'evidence'|'detail'}) {
  const org = useAppSelector(s => s.workspace.selectedOrganization)!
  const generation = useAppSelector(s => s.session.generation)
  const location = useLocation()
  return <ScopedWorkspace key={`${org}:${generation}:${kind}:${location.pathname}:${location.search}`} org={org} kind={kind}/>
}
function ScopedWorkspace({org,kind}:{org:string;kind:'batches'|'evidence'|'detail'}) {
  const runtime = useSessionRuntime(); const location = useLocation(); const params=useParams(); const [search] = useSearchParams()
  const profile = useAppSelector(s=>s.session.profile)!
  const writable = profile.memberships.find(m=>m.organization_id===org)?.role !== 'viewer'
  const [scope,setScope]=useState<{client:IntakeClient;controller:AbortController}|null>(null)
  // The effect owns this disposable request scope, including StrictMode reattachment.
  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(()=>{const controller=new AbortController();setScope({controller,client:createIntakeClient(org,controller.signal,()=>runtime.endSession())});return()=>controller.abort()},[org,runtime])
  const [error,setError]=useState<unknown>(null)
  if(!scope)return <Typography role="status">Loading intake workspace…</Typography>
  const {client,controller}=scope
  const recheck=()=>void runtime.check(location.pathname)
  const props={client,signal:controller.signal,writable,error,fail:setError,recheck}
  if(kind==='detail') return <BatchDetail {...props} batchId={params.batchId ?? ''}/>
  return <Collection {...props} evidence={kind==='evidence'} batchFilter={search.get('batch_id') ?? undefined}/>
}
interface Common { client:IntakeClient; signal:AbortSignal; writable:boolean; error:unknown; fail:(e:unknown)=>void; recheck:()=>void }
function Collection({client,signal,writable,error,fail,recheck,evidence,batchFilter}:Common & {evidence:boolean;batchFilter?:string}) {
  const [page,setPage]=useState<Page<Batch>|Page<Document>|null>(null);const [loading,setLoading]=useState(false)
  const [filterDraft,setFilterDraft]=useState(batchFilter ?? '')
  const location=useLocation(); const profile=useAppSelector(s=>s.session.profile)!; const org=useAppSelector(s=>s.workspace.selectedOrganization)!
  const [createOpen,setCreateOpen]=useState(()=>!evidence&&consumeBatchIntent(location.state,org,profile.user.id,profile.memberships.find(m=>m.organization_id===org)?.role==='owner'));
  const [name,setName]=useState(''); const [creating,setCreating]=useState(false);const [uncertain,setUncertain]=useState(false)
  const navigate=useNavigate(); const serial=useRef(0); const lock=useRef(false)
  useEffect(()=>{if(location.state?.intakeAction==='new-batch')navigate(location.pathname+location.search,{replace:true,state:null})},[location.state,location.pathname,location.search,navigate])
  const load=useCallback(async(cursor?:string)=>{ const id=++serial.current;setLoading(true);fail(null)
    try { const result=evidence?await client.documents(batchFilter,cursor):await client.batches(cursor);if(!signal.aborted && id===serial.current) {setPage(result);setUncertain(false)} } catch(e) {if(!signal.aborted && id===serial.current)fail(e)} finally {if(!signal.aborted && id===serial.current)setLoading(false)}
  },[client,evidence,batchFilter,signal,fail])
  // Start a read when its external route/scope changes.
  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(()=>{ void load() },[load])
  const evidenceActions=useEvidence(client,signal,fail)
  async function create() {if(lock.current || !name.trim() || uncertain) return;lock.current=true;setCreating(true);fail(null)
    try { const batch=await client.create(name.trim());if(!signal.aborted)navigate(`/batches/${batch.id}`) } catch(e) {if(!signal.aborted){fail(e);setUncertain(true)}}finally{lock.current=false;if(!signal.aborted)setCreating(false)}
  }
  return <><Heading title={evidence?'Evidence library':'Batches'} subtitle={evidence?'The original evidence behind your intake.':'Every batch, accounted for. Collect and finalize evidence for your workspace.'} action={!evidence&&writable?<Button variant="contained" onClick={()=>setCreateOpen(true)}>New batch</Button>:undefined}/>
    <ErrorNotice error={error} retry={()=>void load()} recheck={recheck}/>
    {evidence&&<Stack component="form" direction={{xs:'column',sm:'row'}} spacing={1} onSubmit={e=>{e.preventDefault();navigate(filterDraft?`/evidence?batch_id=${encodeURIComponent(filterDraft)}`:'/evidence')}} sx={{mb:2}}><TextField label="Filter by batch ID" value={filterDraft} onChange={e=>setFilterDraft(e.target.value)} helperText="Use a batch link or enter its complete ID." fullWidth/><Button type="submit" disabled={loading||!!filterDraft&&!uuid.test(filterDraft)}>Apply filter</Button>{batchFilter&&<Button component={Link} to="/evidence">Clear filter</Button>}</Stack>}
    {loading&&<LinearProgress aria-label="Loading intake"/>}
    <Paper variant="outlined"><Stack direction="row" sx={{justifyContent:"space-between",alignItems:"center",p:2.5}}><Typography variant="h2">{evidence?'Evidence files':'Intake batches'}</Typography><Button onClick={()=>void load()} disabled={loading}>Refresh</Button></Stack><Divider/>
      {!page&&!loading&&!error&&<Typography sx={{p:3}}>No data loaded.</Typography>}
      {page?.items.length===0&&<Box sx={{p:4,textAlign:'center'}}><Typography variant="h2">{evidence?'No evidence files yet':'No batches yet'}</Typography><Typography color="text.secondary" sx={{mt:1}}>{evidence?'Upload files to a batch to collect evidence.':'Create a batch to begin collecting synthetic evidence.'}</Typography></Box>}
      {page?.items.map(item => <Box key={item.id}><Stack sx={rowStyle}>{evidence?<DescriptionOutlined color="action"/>:<FolderOutlined color="action"/>}<Box sx={{flex:1,minWidth:0,overflowWrap:'anywhere'}}><Typography sx={{fontWeight:600}}>{evidence?(item as Document).filename:(item as Batch).name}</Typography><Typography variant="caption" color="text.secondary">{item.id}</Typography>{evidence?<><Typography variant="body2">{(item as Document).byte_count.toLocaleString()} bytes · {(item as Document).batch_name}</Typography><Status doc={item as Document}/><Button component={Link} to={`/batches/${(item as Document).batch_id}`}>View batch files</Button></>:<Typography variant="body2" color="text.secondary">{(item as Batch).state === 'ready'?'Intake finalized':(item as Batch).state}</Typography>}</Box>
        {evidence?<Button variant="outlined" disabled={!safe(item as Document)||evidenceActions.busy} onClick={()=>void evidenceActions.open(item as Document)}>{(item as Document).validation?.detected_profile==='csv'?'Download CSV':'Inspect evidence'}</Button>:<Button component={Link} to={`/batches/${item.id}`} variant="outlined">View files</Button>}</Stack><Divider/></Box>)}
      {page?.next_cursor&&<Button onClick={()=>void load(page.next_cursor!)} disabled={loading} sx={{m:2}}>Next page</Button>}
    </Paper>
    <Typography variant="body2" color="text.secondary" sx={{mt:2}}>Ready means intake finalized. Security validation and normalization do not establish reconciliation outcomes.</Typography>
    <Dialog open={createOpen} onClose={()=>{if(!creating)setCreateOpen(false)}} fullWidth><DialogTitle>Create an intake batch</DialogTitle><DialogContent><Typography sx={{mb:2}}>Give related synthetic evidence a name. Upload files after creating the batch.</Typography><TextField autoFocus label="Batch name" value={name} onChange={e=>setName(e.target.value)} fullWidth slotProps={{htmlInput:{maxLength:4096}}}/>{uncertain&&<Alert severity="warning" sx={{mt:2}}>Creation was not confirmed. Close this dialog and refresh the batch list to check whether it was created before starting another batch.</Alert>}</DialogContent><DialogActions><Button disabled={creating} onClick={()=>setCreateOpen(false)}>Cancel</Button><Button variant="contained" disabled={creating||!name.trim()||uncertain} onClick={()=>void create()}>{creating?'Creating…':'Create batch'}</Button></DialogActions></Dialog>
    {evidenceActions.preview}</>
}
function BatchDetail({client,signal,writable,error,fail,recheck,batchId}:Common & {batchId:string}) {
  const [data,setData]=useState<Inspection|null>(null);const [loading,setLoading]=useState(false)
  const selection=uploadSelection(useSessionRuntime())
  const [files,setFiles]=useState<File[]>(()=>selection.read(batchId));const [fileError,setFileError]=useState(()=>files.length?selectable(files):'');const [upload,setUpload]=useState<{key:string;files:File[]}|null>(null)
  const [busy,setBusy]=useState(false);const lock=useRef(false);const fileInput=useRef<HTMLInputElement|null>(null);const [progress,setProgress]=useState<number|null>(null);const [stage,setStage]=useState('')
  const [excluded,setExcluded]=useState<string[]>([]);const [confirm,setConfirm]=useState(false)
  const finalAttempt=useRef<{key:string;good:string[];bad:string[]}|null>(null)
  const actions=useRef<HTMLElement>(null)
  const focusAfterFinalize=useRef(false)
  const cancel=useRef<AbortController|null>(null);const failures=useRef(0); const serial=useRef(0)
  useEffect(()=>selection.subscribe(()=>{
    if(lock.current)return
    const chosen=selection.read(batchId);setFiles(chosen);setFileError(selectable(chosen))
  }),[selection,batchId])
  const load=useCallback(async()=>{const id=++serial.current;setLoading(true)
    try {const result=await client.inspect(batchId);if(!signal.aborted&&id===serial.current){setData(result);failures.current=0;return result}}catch(e){if(!signal.aborted&&id===serial.current){fail(e);failures.current=Math.min(failures.current+1,4)}}finally{if(!signal.aborted&&id===serial.current)setLoading(false)}
  },[client,batchId,signal,fail])
  // Start a read when its external route/scope changes.
  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(()=>{ void load() },[load])
  useEffect(()=>{
    if(!data||(!pending(data)&&failures.current===0))return
    let timer:ReturnType<typeof setTimeout>|undefined;let stopped=false
    const schedule=()=>{if(stopped||signal.aborted||document.visibilityState==='hidden')return;timer=setTimeout(()=>void load().then(result=>{if(!result||pending(result))schedule()}),Math.min(30_000,2000*2**failures.current))}
    const visibility=()=>{clearTimeout(timer);if(document.visibilityState!=='hidden')schedule()}
    schedule();document.addEventListener('visibilitychange',visibility)
    return()=>{stopped=true;clearTimeout(timer);document.removeEventListener('visibilitychange',visibility)}
  },[data,load,signal])
  const evidence=useEvidence(client,signal,fail)
  const documents=data?.intakes.flatMap(o=>o.documents)??[]
  const ready=data?disposition(data,excluded):null
  const unconfirmedExclusions=ready?.bad.filter(id=>!excluded.includes(id)).length??0
  const finalizationHint=busy?'An intake operation is in progress.'
    : !documents.length?'Upload evidence to continue.'
    : unconfirmedExclusions?'Confirm which security-rejected files to exclude.'
    : !ready?.allowed?'Wait for uploads and security checks. At least one safe file is required.'
    : 'Finalization closes this batch to new uploads.'
  const finalized=!!data?.finalization
  useEffect(()=>{
    if(finalized&&focusAfterFinalize.current){
      focusAfterFinalize.current=false
      actions.current?.focus({preventScroll:true})
    }
  },[finalized])
  function select(chosen:File[]) {if(busy||upload)return;selection.write(batchId,chosen);setFiles(chosen);setFileError(selectable(chosen))}
  async function send() {
    if(lock.current)return
    const attempt=upload??{key:crypto.randomUUID(),files:[...files]}
    const issue=selectable(attempt.files);if(issue){setFileError(issue);return}
    lock.current=true;selection.clear()
    setBusy(true);setUpload(attempt);setProgress(null);setStage('Transferring files. Admission and validation are separate.');fail(null);cancel.current=new AbortController()
    try {await client.upload(batchId,attempt.key,attempt.files,setProgress,cancel.current.signal);if(!signal.aborted){setUpload(null);setFiles([]);setStage('Upload admitted. Follow the current security-validation status below.')}}
    catch(e){if(!signal.aborted){fail(e);setStage('Upload not confirmed. Inspect transfer history before retrying.');if(e instanceof IntakeError&&['intake_failed','batch_closed','idempotency_conflict'].includes(e.code))setStage('This attempt cannot be retried unchanged. Review history and start a new upload if appropriate.')}}
    finally{lock.current=false;if(!signal.aborted){setBusy(false);await load()}}
  }
  async function finalize() {
    if(lock.current||!ready?.allowed)return
    lock.current=true;setBusy(true);fail(null)
    const attempt=finalAttempt.current??{key:crypto.randomUUID(),good:ready.good,bad:ready.bad};finalAttempt.current=attempt
    try {await client.finalize(batchId,attempt.key,attempt.good,attempt.bad);if(!signal.aborted){finalAttempt.current=null;focusAfterFinalize.current=true;setConfirm(false);setStage('Intake finalized. New admission is closed; original files and excluded history are retained.')}}
    catch(e){if(!signal.aborted){fail(e);setConfirm(false);if(e instanceof IntakeError&&e.status===409)finalAttempt.current=null}}
    finally{lock.current=false;if(!signal.aborted){setBusy(false);await load()}}
  }
  return <Box><Heading title="Batch files" subtitle={data?.name??'Inspect persisted intake and security validation.'} action={<Button component={Link} to="/batches">All batches</Button>}/>
    <ErrorNotice error={error} retry={()=>{fail(null);void load()}} recheck={recheck}/>
    {loading&&<LinearProgress aria-label="Loading batch"/>}
    {data&&<><Stack direction="row" sx={{gap:2,alignItems:"center",flexWrap:"wrap",mb:2}}><Chip label={data.finalization?'Intake finalized':data.state}/><Typography variant="caption" sx={{overflowWrap:'anywhere'}}>{data.id}</Typography><Button disabled={loading} onClick={()=>{fail(null);void load()}}>Refresh status</Button><Button component={Link} to={`/evidence?batch_id=${data.id}`}>Browse batch evidence</Button></Stack>
      {data.finalization&&<Alert severity="success" sx={{mb:3,overflowWrap:'anywhere'}}>Intake finalized at {new Date(data.finalization.created_at).toLocaleString()}. Receipt: {data.finalization.id}. Included: {data.finalization.included_document_ids.length}; excluded: {data.finalization.excluded_document_ids.length}. This does not indicate analysis, clearance or payment approval.</Alert>}
      {writable&&data.state==='staging'&&<Paper variant="outlined" sx={{p:3,mb:3}}><Typography variant="h2" sx={{mb:2}}>Add evidence</Typography><Box onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();select(Array.from(e.dataTransfer.files))}} sx={{border:'1px dashed #7c8c9b',borderRadius:2,p:3,textAlign:'center',bgcolor:surfaces.header}}><UploadOutlined color="action"/><Typography sx={{mb:1}}>Drop documents here or choose files</Typography><Button variant="outlined" disabled={busy||!!upload} onClick={()=>fileInput.current?.click()}>Choose files</Button><input ref={fileInput} aria-label="Choose evidence files" tabIndex={-1} type="file" multiple accept=".pdf,.csv,.txt,.eml" disabled={busy||!!upload} onClick={e=>selection.capturePicker(batchId,e.currentTarget)} style={{position:'absolute',width:1,height:1,clipPath:'inset(50%)'}}/><Typography variant="caption" sx={{display:"block",mt:1}}>PDF, CSV, TXT or EML · 10 files · 10 MB each · 50 MB per request. Synthetic evidence only.</Typography></Box>
        {files.map((f,i)=><Typography key={i} variant="body2" sx={{mt:1,overflowWrap:'anywhere'}}>{f.name} · {f.size.toLocaleString()} bytes</Typography>)}
        {fileError&&<Alert severity="error" sx={{mt:2}}>{fileError}</Alert>}
        {busy&&<Box sx={{mt:2}}><LinearProgress aria-label="File transfer progress" variant={progress===null?'indeterminate':'determinate'} value={progress??0}/><Typography variant="caption">{progress===null?'Operation in progress':`${progress}% bytes transferred; admission and validation may still be pending.`}</Typography></Box>}
        <Stack direction="row" sx={{flexWrap:"wrap",gap:1,mt:2}}><Button variant="contained" disabled={busy||!!fileError||!files.length} onClick={()=>void send()}>{upload?'Retry identical upload':'Upload files'}</Button>{busy&&<Button onClick={()=>cancel.current?.abort()}>Stop transfer</Button>}{upload&&!busy&&<Button onClick={()=>{selection.clear();setUpload(null);setFiles([]);setFileError('');setStage('New upload selection enabled. The previous attempt and any admitted evidence remain in history.')}}>Start new upload attempt</Button>}</Stack>
        <Typography role="status" sx={{mt:1}}>{stage}</Typography></Paper>}
      <AiUsage key={batchId} client={client} batchId={batchId} signal={signal}/>
      <Paper variant="outlined" sx={{overflow:'hidden',borderTop:'3px solid #5b8dab'}}><Stack direction="row" spacing={1.5} sx={{p:2.5,alignItems:'center',background:'linear-gradient(110deg,#edf5fa,#fff)'}}><Box sx={{display:'grid',placeItems:'center',width:42,height:42,flexShrink:0,borderRadius:2,bgcolor:'#deedf6',color:'#386985'}}><FolderOutlined/></Box><Box sx={{flex:1}}><Typography variant="h2">Batch files</Typography><Typography variant="body2" color="text.secondary">Security validation is independent of normalization and intake finalization.</Typography></Box><Chip size="small" label={`${documents.length} files`} sx={{bgcolor:'#e6eff6',color:'#386985'}}/></Stack><Divider/>
        {!documents.length&&<Typography sx={{p:3}}>No files admitted yet. Review any transfer attempts below.</Typography>}
        {documents.map(d=><Box key={d.id}><Stack sx={{...rowStyle,'&:hover':{bgcolor:'#f8fafc'}}}><Box sx={{display:'grid',placeItems:'center',width:44,height:48,flexShrink:0,borderRadius:2,bgcolor:d.validation?.detected_profile==='csv'?'#eaf5f0':'#edf2fc',color:d.validation?.detected_profile==='csv'?'#32785d':'#4766a0'}}>{d.validation?.detected_profile==='csv'?<TableChartOutlined/>:<DescriptionOutlined/>}</Box><Box sx={{flex:1,minWidth:0,overflowWrap:'anywhere'}}><Typography sx={{fontWeight:600}}>{d.filename}</Typography><Typography variant="caption">{d.byte_count.toLocaleString()} bytes · {d.id}</Typography><Status doc={{...d,disposition:data.finalization?(data.finalization.excluded_document_ids.includes(d.id)?'excluded':'included'):'unfinalized'}}/>
          {writable&&data.state==='staging'&&d.state==='failed'&&d.validation?.state==='failed'&&<FormControlLabel control={<Checkbox checked={excluded.includes(d.id)} disabled={busy} onChange={(_,v)=>{setExcluded(prev=>v?[...prev,d.id]:prev.filter(id=>id!==d.id));finalAttempt.current=null}}/>} label={`Exclude ${d.filename} from ready intake; retain its history`}/>}</Box><Button variant="outlined" startIcon={d.validation?.detected_profile==='csv'?<DownloadOutlined/>:<DescriptionOutlined/>} disabled={!safe(d)||evidence.busy} onClick={()=>void evidence.open(d)}>{d.validation?.detected_profile==='csv'?'Download CSV':'Inspect evidence'}</Button></Stack><Divider/></Box>)}
      </Paper>
      {!!data.intakes.length&&<Paper variant="outlined" sx={{p:2.5,mt:3,overflowWrap:'anywhere'}}><Typography variant="h2" sx={{mb:2}}>Transfer history</Typography>{data.intakes.map(o=><Box key={o.id} sx={{mb:2}}><Typography variant="body2">Operation {o.id} · {o.state}</Typography>{o.attempts.map(a=><Typography key={a.id} variant="caption" sx={{display:"block"}}>{a.kind} · {a.state} · cleanup {a.cleanup_state}{a.failure_code?` · ${finding(a.failure_code)}`:''}</Typography>)}</Box>)}<Typography variant="body2" color="text.secondary">Stopped or interrupted transfers may already have committed. Refresh before starting another upload. Failed attempts and exclusions retain their history.</Typography></Paper>}
      {writable&&data.state==='staging'&&<Box component="section" aria-label="Finalize intake" sx={{mt:3}}><FinalizationWarning documents={documents}/>
        <Typography variant="body2" color="text.secondary">Finalization closes this batch to new uploads. At least one security-validated file is required. Explicitly exclude each security-failed file.</Typography>
      </Box>}
      {(data.finalization||writable&&data.state==='staging')&&<Paper component="section" aria-label="Batch actions" ref={actions} tabIndex={-1} variant="outlined" elevation={0}
        sx={{position:'sticky',bottom:0,zIndex:2,mt:2,p:{xs:1.5,sm:2},pb:'max(12px, env(safe-area-inset-bottom))',boxShadow:3,borderTop:2,borderTopColor:'primary.main'}}>
        {data.finalization?<AnalysisStart batchId={batchId} signal={signal}/>:<Stack direction="row" sx={{gap:1.5,flexWrap:'wrap',justifyContent:'space-between',alignItems:'center'}}>
          <Typography variant="body2" color="text.secondary" id="batch-action-hint">{finalizationHint}</Typography>
          <Button variant="contained" aria-describedby="batch-action-hint" disabled={busy||!ready?.allowed} onClick={()=>setConfirm(true)}>Finalize intake</Button>
        </Stack>}
      </Paper>}
    </>}
    {!uuid.test(batchId)&&<Alert severity="error">Invalid batch identifier.</Alert>}
    <Dialog open={confirm} onClose={()=>{if(!busy)setConfirm(false)}} fullWidth><DialogTitle>Finalize intake?</DialogTitle><DialogContent><FinalizationWarning documents={documents}/><Typography>Include {ready?.good.length??0} security-validated files and explicitly exclude {ready?.bad.length??0} security-failed files. Finalization closes this batch to new uploads and preserves all excluded files and their history.</Typography><Typography sx={{mt:2}}>Ready means intake finalized. It does not start analysis or authorize payment.</Typography></DialogContent><DialogActions><Button disabled={busy} onClick={()=>setConfirm(false)}>Cancel</Button><Button variant="contained" disabled={busy||!ready?.allowed} onClick={()=>void finalize()}>Confirm finalization</Button></DialogActions></Dialog>
    {evidence.preview}</Box>
}
