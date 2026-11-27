import {clearReviewRecovery} from './reviewRecovery'
import {object,uuid} from './api'
import type {ReadContext} from './sourceReads'
import type {Receipt} from './historyReads'
import type {LinkOperation} from './linkReads'

export const headerFields={invoice_number:'Invoice number',supplier_id:'Supplier identifier',supplier_name:'Supplier name',remit_to_address:'Remit-to address',po_number:'PO number',invoice_date:'Invoice date',currency:'Currency',tax:'Tax',shipping:'Shipping',discount:'Discount',invoice_total:'Invoice total'} as const
export const lineFields={line_number:'Invoice line number',po_line_number:'PO line number',item_code:'Item code',quantity:'Quantity',unit:'Unit',unit_price:'Unit price',line_amount:'Line amount'} as const
export interface FieldEdit {line_id?:string;field:string;replacement_raw:string|null;citation_ids:string[]}
export interface FieldCommand {expected_case_version:string;idempotency_key:string;rationale:string;fields:FieldEdit[];links:LinkOperation[]}
export interface CorrectionSource {id:string;document_id:string;record_number:number|null;value:string;truncated:boolean;location_kind?:'pdf';page?:1;purpose?:'prepared_region'|'document_anchor'}
export interface CorrectionSources {items:CorrectionSource[];has_more:boolean}
const revision=(v:unknown):v is string=>typeof v==='string'&&/^[1-9][0-9]{0,18}$/.test(v)&&BigInt(v)<=9223372036854775807n
const id=(v:unknown):v is string=>typeof v==='string'&&uuid.test(v)
const text=(v:unknown):v is string=>typeof v==='string'&&[...v].length<=4096&&!v.includes('\0')
function sameContext(v:unknown, context:ReadContext) {
 return object(v)&&v.input_revision===context.input_revision&&v.case_version===context.case_version&&v.accepted_result_id===context.accepted_result_id&&v.analysis_current===context.analysis_current
}
export class CorrectionWriteError extends Error {
 status:number;uncertain:boolean
 constructor(status=0,uncertain=false){super(uncertain?'The correction could not be confirmed. It may already be saved. Retry the same correction or refresh the case and inspect history.':status===409?'This case changed or the correction is no longer editable. Refresh the case before editing.':status===403?'Owner access or security proof changed. Refresh the case before editing.':status===404?'This case is unavailable. Refresh the case.':status===422?'The correction was rejected. Check the value and source evidence before trying again.':'The correction service is unavailable. Refresh the case or try again.');this.status=status;this.uncertain=uncertain}
}
export async function readCorrectionSources(org:string,caseId:string,context:ReadContext,field:string,lineId:string|null,signal:AbortSignal,unauthorized:()=>void):Promise<CorrectionSources> {
 if(!id(org)||!id(caseId)||!(lineId===null?Object.hasOwn(headerFields,field):id(lineId)&&Object.hasOwn(lineFields,field)))throw new CorrectionWriteError()
 const params=new URLSearchParams({field})
 if(lineId)params.set('line_id',lineId)
 signal.throwIfAborted()
 const response=await fetch(`/api/v1/organizations/${org}/cases/${caseId}/correction-sources?${params}`,{
  credentials:'same-origin',cache:'no-store',redirect:'error',signal:AbortSignal.any([signal,AbortSignal.timeout(15000)]),
 })
 signal.throwIfAborted()
 if([401,403].includes(response.status))clearReviewRecovery();if(response.status===401)unauthorized()
 if(!response.ok)throw new CorrectionWriteError(response.status)
 const value:unknown=await response.json()
 signal.throwIfAborted()
 if(!object(value)||!sameContext(value.context,context))throw new CorrectionWriteError(409)
 if(value.field!==field||value.line_id!==lineId||typeof value.has_more!=='boolean'||!Array.isArray(value.items)||value.items.length>100)throw new CorrectionWriteError()
 const items:CorrectionSource[]=value.items.map(item=>{
  if(!object(item)||!id(item.id)||!id(item.document_id)||typeof item.value!=='string'||[...item.value].length>1024||typeof item.truncated!=='boolean')throw new CorrectionWriteError()
  if(item.location_kind==='pdf'){
   if(item.record_number!==null||item.page!==1||(item.purpose!=='prepared_region'&&item.purpose!=='document_anchor'))throw new CorrectionWriteError()
   return {id:item.id,document_id:item.document_id,record_number:null,value:item.value,truncated:item.truncated,location_kind:'pdf',page:1,purpose:item.purpose}
  }
  if((item.location_kind!==undefined&&item.location_kind!=='csv')||(item.page!==undefined&&item.page!==null)||(item.purpose!==undefined&&item.purpose!=='field_value')||typeof item.record_number!=='number'||!Number.isSafeInteger(item.record_number)||item.record_number<2)throw new CorrectionWriteError()
  return {id:item.id,document_id:item.document_id,record_number:item.record_number,value:item.value,truncated:item.truncated}
 })
 if(new Set(items.map(item=>item.id)).size!==items.length)throw new CorrectionWriteError()
 return {items,has_more:value.has_more}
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
  if([401,403].includes(response.status))clearReviewRecovery();if(response.status===401)unauthorized()
  if(!response.ok)throw new CorrectionWriteError(response.status,path===base+'/corrections'&&(response.status>=500||response.status===408))
  const v:unknown=await response.json();signal.throwIfAborted();return v
 }
 return {async send(retry=false):Promise<Receipt>{
  let dispatched=false
  try{
   if(!retry){const v=await request(base+'/history?limit=1');if(!object(v)||!sameContext(v.context,context))throw new CorrectionWriteError(409)}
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
