import {object,uuid} from './api'
import type {ReadContext} from './sourceReads'
import type {Receipt} from './historyReads'

export const headerFields={po_number:'PO number',invoice_total:'Invoice total'} as const
export const lineFields={po_line_number:'PO line number',quantity:'Quantity',unit_price:'Unit price',line_amount:'Line amount'} as const
export interface FieldEdit {line_id?:string;field:string;replacement_raw:string|null;citation_ids:string[]}
export interface FieldCommand {expected_case_version:string;idempotency_key:string;rationale:string;fields:FieldEdit[];links:never[]}
const revision=(v:unknown):v is string=>typeof v==='string'&&/^[1-9][0-9]{0,18}$/.test(v)&&BigInt(v)<=9223372036854775807n
const id=(v:unknown):v is string=>typeof v==='string'&&uuid.test(v)
const text=(v:unknown):v is string=>typeof v==='string'&&[...v].length<=4096&&!v.includes('\0')
export class CorrectionWriteError extends Error {
 status:number;uncertain:boolean
 constructor(status=0,uncertain=false){super(uncertain?'The correction could not be confirmed. It may already be saved. Retry the same correction or refresh the case and inspect history.':status===409?'This case changed or the correction is no longer editable. Refresh the case before editing.':status===403?'Owner access or security proof changed. Refresh the case before editing.':status===404?'This case is unavailable. Refresh the case.':status===422?'The correction was rejected. Check the value and source evidence before trying again.':'The correction service is unavailable. Refresh the case or try again.');this.status=status;this.uncertain=uncertain}
}
export function fieldCommand(context:ReadContext,field:string,lineId:string|undefined,raw:string|null,citationId:string,rationale:string):FieldCommand {
 if(!revision(context.case_version)||!revision(context.input_revision)||!(lineId===undefined?Object.hasOwn(headerFields,field):id(lineId)&&Object.hasOwn(lineFields,field))||!id(citationId)||!(raw===null||text(raw)&&!!raw.trim())||!text(rationale)||!rationale.trim())throw new CorrectionWriteError(422)
 return {expected_case_version:context.case_version,idempotency_key:crypto.randomUUID(),rationale,fields:[{...(lineId?{line_id:lineId}:{}),field,replacement_raw:raw,citation_ids:[citationId]}],links:[]}
}
// A writer closes over the serialized command. Explicit retries cannot drift from its original bytes.
export function correctionWriter(org:string,caseId:string,context:ReadContext,command:FieldCommand,signal:AbortSignal,unauthorized:()=>void) {
 if(!id(org)||!id(caseId))throw new CorrectionWriteError()
 const base=`/api/v1/organizations/${org}/cases/${caseId}`,body=JSON.stringify(command)
 async function request(path:string,method='GET',data?:string,csrf?:string){
  signal.throwIfAborted()
  const response=await fetch(path,{method,credentials:'same-origin',cache:'no-store',redirect:'error',signal:AbortSignal.any([signal,AbortSignal.timeout(15000)]),headers:{'X-Correlation-ID':crypto.randomUUID(),...(data?{'Content-Type':'application/json'}:{}),...(csrf?{'X-CSRF-Token':csrf}:{})},...(data?{body:data}:{})})
  signal.throwIfAborted()
  if(response.status===401)unauthorized()
  if(!response.ok)throw new CorrectionWriteError(response.status,path===base+'/corrections'&&(response.status>=500||response.status===408))
  const v:unknown=await response.json();signal.throwIfAborted();return v
 }
 return {async send(retry=false):Promise<Receipt>{
  let dispatched=false
  try{
   if(!retry){const v=await request(base+'/history?limit=1');if(!object(v)||!object(v.context)||v.context.input_revision!==context.input_revision||v.context.case_version!==context.case_version||v.context.accepted_result_id!==context.accepted_result_id||v.context.analysis_current!==context.analysis_current)throw new CorrectionWriteError(409)}
   const proof=await request('/api/v1/auth/csrf','POST')
   if(!object(proof)||typeof proof.csrf_token!=='string'||!/^[A-Za-z0-9_-]{43}$/.test(proof.csrf_token))throw new CorrectionWriteError()
   signal.throwIfAborted();dispatched=true
   const r=await request(base+'/corrections','POST',body,proof.csrf_token)
   if(!object(r)||!id(r.command_id)||typeof r.changed!=='boolean'||![r.input_revision,r.case_version,r.batch_context_generation].every(revision)||r.correction_url!==base+'/corrections/'+r.command_id||r.case_url!==base)throw new CorrectionWriteError(0,true)
   const delta=r.changed?1n:0n
   if(BigInt(r.input_revision as string)!==BigInt(context.input_revision)+delta||BigInt(r.case_version as string)!==BigInt(context.case_version)+delta)throw new CorrectionWriteError(0,true)
   return {command_id:r.command_id,changed:r.changed,input_revision:r.input_revision as string,case_version:r.case_version as string,batch_context_generation:r.batch_context_generation as string,correction_url:r.correction_url as string,case_url:base}
  }catch(e){signal.throwIfAborted();if(e instanceof CorrectionWriteError)throw e;throw new CorrectionWriteError(0,dispatched)}
 }}
}
