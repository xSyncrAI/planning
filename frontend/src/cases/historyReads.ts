import {clearReviewRecovery} from './reviewRecovery'
import {object,uuid} from './api'
import type {ReadContext} from './sourceReads'

export interface Activity {id:string;created_at:string;event_type:string;actor_id:string|null;request_id:string|null;decision_id:string|null;decision_kind:string|null}
export interface Receipt {command_id:string;changed:boolean;input_revision:string;case_version:string;batch_context_generation:string;correction_url:string;case_url:string}
export interface Correction {id:string;created_at:string;actor_id:string;changed:boolean;base_revision_id:string;revision_id:string;receipt:Receipt}
export interface LinkState {id:string|null;line_id:string|null;state:'candidate'|'confirmed'|'rejected';method:string|null;supplier_version_id:string|null;po_version_id:string|null;po_line_version_id:string|null;receipt_version_id:string|null;email_version_id:string|null}
export type RecordedValue=string|number|LinkState|null
export interface HistoryOperation {id:string;ordinal:number;target:string;before_value:RecordedValue;after_value:RecordedValue;replacement_raw:string|null;citation_ids:string[];provenance_ids:string[]}
export interface HistoryPage<T> {items:T[];next_url:string|null}
export interface CorrectionRecord {summary:Correction;authority_reference:string;rationale:string;operations:HistoryPage<HistoryOperation>}
const text=(v:unknown,max=4096):v is string=>typeof v==='string'&&[...v].length<=max
const id=(v:unknown):v is string=>typeof v==='string'&&uuid.test(v)
const maybeId=(v:unknown):v is string|null=>v===null||id(v)
const maybeText=(v:unknown):v is string|null=>v===null||text(v)
const revision=(v:unknown):v is string=>typeof v==='string'&&/^[1-9][0-9]{0,18}$/.test(v)
const date=(v:unknown):v is string=>text(v,100)&&Number.isFinite(Date.parse(v))&&/T.*(?:Z|[+-]\d\d:\d\d)$/.test(v)
const ids=(v:unknown,min=0):v is string[]=>Array.isArray(v)&&v.length>=min&&v.length<=32&&v.every(id)
const linkKeys=['supplier_version_id','po_version_id','po_line_version_id','receipt_version_id','email_version_id'] as const

export class HistoryReadError extends Error {
 status:number
 constructor(status=0){super(status===409||status===422?'This case changed. Refresh the case before reading history.':status===403?'Access to this case history is no longer available.':status===404?'This history record is unavailable. Refresh the case.':'Case history could not be loaded. Refresh the case or try again.');this.status=status}
}
export function historyReader(org:string,caseId:string,context:ReadContext,signal:AbortSignal,unauthorized:()=>void) {
 if(!id(org)||!id(caseId))throw new HistoryReadError()
 const base=`/api/v1/organizations/${org}/cases/${caseId}`
 const sameContext=(v:unknown)=>object(v)&&v.input_revision===context.input_revision&&v.case_version===context.case_version&&v.accepted_result_id===context.accepted_result_id&&v.analysis_current===context.analysis_current
 async function get(path:string) {
  signal.throwIfAborted()
  const r=await fetch(path,{credentials:'same-origin',cache:'no-store',signal:AbortSignal.any([signal,AbortSignal.timeout(15000)])})
  signal.throwIfAborted()
  if([401,403].includes(r.status))clearReviewRecovery();if(r.status===401)unauthorized()
  if(!r.ok)throw new HistoryReadError(r.status)
  const value:unknown=await r.json();signal.throwIfAborted();return value
 }
 async function current(){const v=await get(base+'/history?limit=1');if(!object(v)||!sameContext(v.context))throw new HistoryReadError(409)}
 function continuation(value:unknown,path:string):value is string {
  if(!text(value)||!value.startsWith(path+'?'))return false
  const u=new URL(value,'http://history.local')
  return u.pathname===path&&!u.hash&&!!u.searchParams.get('cursor')&&[...u.searchParams.keys()].every(k=>['limit','cursor'].includes(k)&&u.searchParams.getAll(k).length===1)
 }
 function page<T>(value:unknown,path:string,project:(v:unknown)=>T):HistoryPage<T> {
  if(!object(value)||!Array.isArray(value.items)||value.items.length>100||!(value.next_cursor===null||text(value.next_cursor)&&!!value.next_cursor)||!(value.next_url===null||continuation(value.next_url,path))||(value.next_cursor===null)!==(value.next_url===null)||typeof value.next_url==='string'&&new URL(value.next_url,'http://history.local').searchParams.get('cursor')!==value.next_cursor)throw new HistoryReadError()
  const items=value.items.map(project);if(new Set(items.map(x=>(x as {id:string}).id)).size!==items.length)throw new HistoryReadError()
  return {items,next_url:value.next_url as string|null}
 }
 function receipt(v:unknown,command:string,changed:boolean):Receipt {
  if(!object(v)||v.command_id!==command||v.changed!==changed||![v.input_revision,v.case_version,v.batch_context_generation].every(revision)||v.correction_url!==base+'/corrections/'+command||v.case_url!==base)throw new HistoryReadError()
  return {command_id:command,changed,input_revision:v.input_revision as string,case_version:v.case_version as string,batch_context_generation:v.batch_context_generation as string,correction_url:v.correction_url as string,case_url:base}
 }
 function correction(v:unknown):Correction {
  if(!object(v)||!id(v.id)||!date(v.created_at)||!id(v.actor_id)||typeof v.changed!=='boolean'||!id(v.base_revision_id)||!id(v.revision_id))throw new HistoryReadError()
  return {id:v.id,created_at:v.created_at,actor_id:v.actor_id,changed:v.changed,base_revision_id:v.base_revision_id,revision_id:v.revision_id,receipt:receipt(v.receipt,v.id,v.changed)}
 }
 function activity(v:unknown):Activity {
  if(!object(v)||!id(v.id)||!date(v.created_at)||!text(v.event_type,160)||!v.event_type||![v.actor_id,v.request_id,v.decision_id].every(maybeId)||!maybeText(v.decision_kind)||v.rationale_url!==(v.decision_id?base+'/values/decisions/'+v.decision_id:null))throw new HistoryReadError()
  return {id:v.id,created_at:v.created_at,event_type:v.event_type,actor_id:v.actor_id as string|null,request_id:v.request_id as string|null,decision_id:v.decision_id as string|null,decision_kind:v.decision_kind}
 }
 function recorded(v:unknown):RecordedValue {
  if(v===null||text(v))return v
  if(typeof v==='number'&&Number.isSafeInteger(v))return v
  if(!object(v)||!maybeId(v.id)||!maybeId(v.line_id)||!['candidate','confirmed','rejected'].includes(v.state as string)||!maybeText(v.method)||!linkKeys.every(k=>maybeId(v[k])))throw new HistoryReadError()
  return {id:v.id,line_id:v.line_id,state:v.state as LinkState['state'],method:v.method,...Object.fromEntries(linkKeys.map(k=>[k,v[k]]))} as LinkState
 }
 function operation(v:unknown):HistoryOperation {
  if(!object(v)||!id(v.id)||typeof v.ordinal!=='number'||!Number.isSafeInteger(v.ordinal)||v.ordinal<1||v.ordinal>10000||!text(v.target,256)||!maybeText(v.replacement_raw)||!ids(v.citation_ids,1)||!ids(v.provenance_ids))throw new HistoryReadError()
  return {id:v.id,ordinal:v.ordinal,target:v.target,before_value:recorded(v.before_value),after_value:recorded(v.after_value),replacement_raw:v.replacement_raw,citation_ids:v.citation_ids,provenance_ids:v.provenance_ids}
 }
 function pathFor(command:string){if(!id(command))throw new HistoryReadError();return base+'/corrections/'+command}
 return {
  async activity(next?:string) {
   const path=base+'/history';if(next&&!continuation(next,path))throw new HistoryReadError()
   const v=await get(next??path);if(!object(v)||!sameContext(v.context))throw new HistoryReadError(409)
   return page(v,path,activity)
  },
  async corrections(next?:string) {
   const path=base+'/corrections';if(next&&!continuation(next,path))throw new HistoryReadError()
   await current();const v=page(await get(next??path),path,correction);await current();return v
  },
  async detail(expected:Correction):Promise<CorrectionRecord> {
   const path=pathFor(expected.id);await current();const v=await get(path);const summary=correction(v)
   if(!object(v)||JSON.stringify(summary)!==JSON.stringify(expected)||!text(v.authority_reference,256)||v.rationale_url!==path+'/rationale'||!object(v.operations)||!Array.isArray(v.operations.items)||v.operations.items.length!==0||v.operations.next_cursor!==null||v.operations.next_url!==path+'/operations')throw new HistoryReadError()
   const [ops,rationale]=await Promise.all([get(path+'/operations'),get(path+'/rationale')])
   const operations=page(ops,path+'/operations',operation)
   if(!object(rationale)||!text(rationale.text)||rationale.encoding!=='text'||rationale.offset!==0||rationale.next_offset!==null||rationale.next_url!==null)throw new HistoryReadError()
   await current();return {summary,authority_reference:v.authority_reference,rationale:rationale.text,operations}
  },
  async operations(command:string,next?:string) {
   const path=pathFor(command)+'/operations';if(next&&!continuation(next,path))throw new HistoryReadError()
   await current();const v=page(await get(next??path),path,operation);await current();return v
  },
 }
}
