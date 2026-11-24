import { useCallback, useEffect, useRef, useState } from 'react'
import { Alert, Box, Button, Stack, Typography } from '@mui/material'
import { Link } from 'react-router'
import { useAppSelector } from '../session/store'
import { useSessionRuntime } from '../session/context'
import { forget, recoveryKey, restore, retain, type Attempt } from './analysisRecovery'
import { uuid } from './api'

interface Execution { total:number;pending:number;running:number;failed:number;completed:number;superseded:number;outcome_pending:number;accepted?:number;historical?:number;invalid?:number;sync_available:boolean;reason_codes:string[] }
interface Receipt { id:string;batch_id:string;request_count:number }
interface Readiness { allowed:boolean;owner_eligible:boolean;reason_codes:string[];expected_context_generation:string;configuration:Record<string,string>|null;submission:Receipt|null }
const object=(x:unknown):x is Record<string,unknown>=>!!x&&typeof x==='object'&&!Array.isArray(x)
function receipt(v:unknown,batch:string):v is Receipt {return object(v)&&typeof v.id==='string'&&uuid.test(v.id)&&v.batch_id===batch&&typeof v.request_count==='number'&&Number.isInteger(v.request_count)&&v.request_count>0&&v.request_count<=1000}
function readiness(v:unknown,batch:string):v is Readiness {
  if(!object(v)||typeof v.allowed!=='boolean'||typeof v.owner_eligible!=='boolean'||typeof v.expected_context_generation!=='string'||!(/^[1-9][0-9]{0,18}$/).test(v.expected_context_generation)||!Array.isArray(v.reason_codes)||v.reason_codes.length>16||v.reason_codes.some(x=>typeof x!=='string'||x.length>128)||(v.submission!==null&&!receipt(v.submission,batch)))return false
  const cfg=v.configuration
  return cfg===null||object(cfg)&&Object.keys(cfg).length===6&&['business_pack_id','pack_version','rule_set_id','schema_version','evaluator_version','definition_fingerprint'].every(k=>typeof cfg[k]==='string'&&cfg[k].length>=1&&cfg[k].length<=256)&&typeof cfg.rule_set_id==='string'&&uuid.test(cfg.rule_set_id)&&typeof cfg.definition_fingerprint==='string'&&(/^[0-9a-f]{64}$/).test(cfg.definition_fingerprint)
}
class Failure extends Error { status:number;constructor(status:number){super('Analysis request failed');this.status=status} }
const reasons:Record<string,string>={analysis_configuration_unavailable:'Analysis configuration is unavailable. Ask the local operator to install the supported policy.',intake_not_finalized:'Finalize intake before starting analysis.',unsupported_origin:'This batch does not have supported owner-upload provenance.',evidence_not_ready:'Included evidence needs current security and preparation checks.',interpretation_not_ready:'Some included files need supported normalization or PDF preparation. TXT analysis is not available.',unmapped_source_rows:'Included files contain source rows that cannot be grouped into supported records.',no_supported_invoices:'No supported invoice records are available.',pdf_extraction_unavailable:'PDF analysis is unavailable. Your files are retained. Try again when the service is available.',analysis_capacity_exceeded:'This batch exceeds the current analysis capacity. Your files are retained.'}

export function AnalysisStart({batchId,signal}:{batchId:string;signal:AbortSignal}) {
  const profile=useAppSelector(s=>s.session.profile)!,org=useAppSelector(s=>s.workspace.selectedOrganization)!
  const owner=profile.memberships.find(m=>m.organization_id===org)?.role==='owner'
  const runtime=useSessionRuntime(),base=`/api/v1/organizations/${org}/batches/${batchId}`,key=recoveryKey(profile.user.id,org,batchId)
  const [ready,setReady]=useState<Readiness|null>(null),[accepted,setAccepted]=useState<Receipt|null>(null),[attempt,setAttempt]=useState<Attempt|null>(()=>restore(key)),[busy,setBusy]=useState(false),[message,setMessage]=useState('')
  const [execution,setExecution]=useState<Execution|null>(null),[executionError,setExecutionError]=useState(false)
  const lock=useRef(false)
  const request=useCallback(async(path:string,method='GET',body?:unknown,headers:Record<string,string>={}):Promise<unknown>=>{
    const r=await fetch(path,{method,credentials:'same-origin',cache:'no-store',signal:AbortSignal.any([signal,AbortSignal.timeout(15_000)]),headers:{'X-Correlation-ID':crypto.randomUUID(),...(body?{'Content-Type':'application/json'}:{}),...headers},...(body?{body:JSON.stringify(body)}:{})})
    const v:unknown=await r.json();if(signal.aborted)throw new DOMException('Superseded','AbortError')
    if(r.status===401)runtime.endSession()
    if(!r.ok)throw new Failure(r.status)
    return v
  },[runtime,signal])
  const load=useCallback(async()=>{
    try{const v=await request(base+'/analysis-readiness');if(!readiness(v,batchId))throw new Error('Invalid metadata');if(!signal.aborted){setReady(v);if(v.submission){setAccepted(v.submission);setAttempt(null);forget(key)}}}
    catch{if(!signal.aborted)setMessage('Analysis readiness could not be confirmed. Refresh to inspect persisted state.')}
  },[request,base,batchId,signal,key])
  // Scope changes trigger a read; the parent cancels responses from prior scopes.
  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(()=>{void load()},[load])
  useEffect(()=>{
    if(!accepted)return
    let active=true
    const controller=new AbortController()
    const refresh=async()=>{
      try {
        const r=await fetch(`${base}/analysis-submissions/${accepted.id}/execution`,{credentials:'same-origin',cache:'no-store',signal:AbortSignal.any([signal,controller.signal,AbortSignal.timeout(15_000)])})
        if(r.status===401)runtime.endSession()
        const v:unknown=await r.json()
        if(!r.ok||!object(v)||!['total','pending','running','failed','completed','superseded','outcome_pending'].every(k=>Number.isInteger(v[k])&&(v[k] as number)>=0)||typeof v.sync_available!=='boolean'||v.total!==accepted.request_count||(v.pending as number)+(v.running as number)+(v.failed as number)+(v.completed as number)!==v.total)throw new Error('Invalid execution metadata')
        if(active&&!signal.aborted){setExecution(v as unknown as Execution);setExecutionError(false)}
      }catch{if(active&&!signal.aborted)setExecutionError(true)}
    }
    void refresh();const timer=setInterval(()=>void refresh(),5000)
    return()=>{active=false;controller.abort();clearInterval(timer)}
  },[accepted,base,signal,runtime])
  async function start(){
    if(lock.current||!owner||(!attempt&&!ready?.allowed))return
    const pending=attempt??{key:crypto.randomUUID(),command:{...ready!.configuration!,expected_context_generation:ready!.expected_context_generation}}
    lock.current=true;setBusy(true);setAttempt(pending);setMessage('')
    if(!retain(key,pending))setMessage('Browser recovery storage is unavailable. Inspect the server receipt after refresh before another attempt.')
    try{
      const proof=await request('/api/v1/auth/csrf','POST')
      if(!object(proof)||typeof proof.csrf_token!=='string'||!(/^[A-Za-z0-9_-]{43}$/).test(proof.csrf_token))throw new Error('Invalid proof')
      const value=await request(base+'/analysis','POST',pending.command,{'X-CSRF-Token':proof.csrf_token,'Idempotency-Key':pending.key})
      if(!receipt(value,batchId))throw new Error('Invalid receipt')
      setAccepted(value);setAttempt(null);forget(key)
    }catch(e){if(!signal.aborted){const terminal=e instanceof Failure&&[403,404,409,413,415,422].includes(e.status);if(terminal){setAttempt(null);forget(key)}setMessage(terminal?'Analysis was not accepted for this command. Refresh readiness and review access or changed inputs before starting again.':'The response was not confirmed. Inspect persisted state or retry the identical command; it may already have committed.');await load()}}
    finally{lock.current=false;if(!signal.aborted)setBusy(false)}
  }
  const executionStatus=execution?.running?'Analysis running':execution?.failed?'Analysis has failures':execution?.completed===accepted?.request_count&&accepted?'Execution completed':'Queued for analysis'
  const readinessText=!owner?'Only an organization owner can start analysis.'
    : attempt?'Retry the same request to recover its result.'
    : ready?.allowed?'Intake finalized. Ready to start analysis.'
    : message&&!ready?'Analysis readiness is unconfirmed. Refresh to retry.'
    : ready?.reason_codes.length?reasons[ready.reason_codes[0]]??'Analysis is not ready for this evidence.'
    : ready?'Analysis is not ready.':'Checking analysis readiness…'
  return <Stack spacing={1}>
    <Stack direction="row" sx={{gap:1.5,flexWrap:'wrap',justifyContent:'space-between',alignItems:'center'}}>
      <Box role="status" id="batch-action-hint" sx={{minWidth:0,flex:'1 1 220px'}}>
        <Typography variant="body2" color="text.secondary">{accepted?`${executionStatus} · ${accepted.request_count} case${accepted.request_count===1?'':'s'}`:readinessText}</Typography>
        {accepted&&execution&&<Typography variant="caption" color="text.secondary">{execution.accepted??0} accepted reconciliation result{execution.accepted===1?'':'s'} · {execution.outcome_pending} awaiting outcome</Typography>}
      </Box>
      <Stack direction="row" sx={{gap:.5,flexWrap:'wrap',alignItems:'center'}}>
        {!accepted&&<Button size="small" disabled={busy} onClick={()=>void load()}>Refresh analysis readiness</Button>}
        {accepted?<Button variant="contained" component={Link} to={`/review?batch_id=${batchId}`}>View cases</Button>
          : owner&&<Button variant="contained" aria-describedby="batch-action-hint" disabled={busy||(!attempt&&!ready?.allowed)} onClick={()=>void start()}>
            {busy?'Submitting analysis…':attempt?'Retry identical analysis request':'Start analysis'}
          </Button>}
      </Stack>
    </Stack>
    {!!execution?.reason_codes?.length&&<Alert severity="warning">{execution.reason_codes.includes('business_pipeline_unavailable')?'Analysis is unavailable for this batch. Your request and evidence are retained.':'Analysis could not finish for every case. Your evidence is retained. View cases for current outcomes.'}</Alert>}
    {executionError&&<Alert severity="warning">Execution status could not be refreshed. Last observed state is retained; this does not indicate completion.</Alert>}
    {message&&<Alert severity="warning">{message}</Alert>}
    {accepted&&<Box component="details" sx={{overflowWrap:'anywhere',maxHeight:'30dvh',overflowY:'auto'}}>
      <Typography component="summary" variant="body2" sx={{cursor:'pointer',width:'fit-content',color:'text.secondary'}}>Execution details</Typography>
      <Typography variant="body2">Submission {accepted.id}.</Typography>
      <Typography variant="body2">{execution?`${execution.pending} pending · ${execution.running} running · ${execution.failed} failed · ${execution.completed} completed. ${execution.outcome_pending} completed result(s) await an accepted business outcome. ${execution.invalid??0} result(s) could not be accepted.${execution.sync_available?'':' Sync process is unavailable.'}`:'Execution and results are pending.'}</Typography>
    </Box>}
    {!accepted&&ready?.reason_codes.slice(1).map(code=><Typography variant="body2" color="text.secondary" key={code}>{reasons[code]??'Analysis is not ready for this evidence.'}</Typography>)}
    {owner&&!accepted&&ready?.allowed&&!attempt&&<Typography variant="caption" color="text.secondary">Starting analysis queues requests. It does not authorize payment.</Typography>}
  </Stack>
}
