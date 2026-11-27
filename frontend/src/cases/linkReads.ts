import {clearReviewRecovery} from './reviewRecovery'
import {object,uuid} from './api'
import {CorrectionWriteError,type FieldCommand} from './correctionWrites'
import type {ReadContext} from './sourceReads'
export const relations=['supplier','po','po_line','receipt','email'] as const
export type Relation=typeof relations[number]
export type LinkAction='candidate'|'confirm'|'reject'|'remove'
export interface LinkOperation{action:LinkAction;relation:Relation;target_id:string;line_id?:string;link_id?:string;citation_ids:string[]}
export interface LinkContext{case_id:string;case_version:string;input_revision:string;batch_context_generation:string;relation:Relation;line_id:string|null}
export interface LinkTarget{id:string;document_id:string;source_record_id:string;label:string;can_confirm:boolean;blocked_reason:string|null;link_id:string|null;state:'candidate'|'confirmed'|'rejected'|null}
export interface LinkCitation{id:string;document_id:string;field_path:string;location_kind:string;record_number:number|null;column_name:string|null;page:number|null;header_name:string|null;char_start:number|null;char_end:number|null;excerpt:string;incomplete:boolean}
export interface LinkPage<T>{context:LinkContext;items:T[];next_url:string|null}
const id=(v:unknown):v is string=>typeof v==='string'&&uuid.test(v)
const text=(v:unknown,n=4096):v is string=>typeof v==='string'&&[...v].length<=n&&!v.includes('\0')
const nullableId=(v:unknown)=>v===null||id(v)
const version=(v:unknown)=>typeof v==='string'&&/^[1-9][0-9]{0,18}$/.test(v)&&BigInt(v)<=9223372036854775807n
export function linkReader(org:string,caseId:string,expected:ReadContext,relation:Relation,line:string|null,query:string,signal:AbortSignal,unauthorized:()=>void){
 if(!id(org)||!id(caseId)||!relations.includes(relation)||!text(query,200)||(relation==='po_line'||relation==='receipt')!==(line!==null)||line!==null&&!id(line))throw new CorrectionWriteError(422)
 const base=`/api/v1/organizations/${org}/cases/${caseId}/link-targets`
 const params=new URLSearchParams({relation,limit:'25'});if(line)params.set('line_id',line);if(query)params.set('q',query)
 const citationParams=new URLSearchParams({limit:'25'});if(line)citationParams.set('line_id',line)
 function continuation(v:unknown,path:string,citations=false):v is string{
  if(!text(v)||!v.startsWith(path+'?'))return false
  const u=new URL(v,'http://links.local'),allowed=citations?['line_id','limit','cursor']:['relation','line_id','q','limit','cursor']
  return u.pathname===path&&!u.hash&&!!u.searchParams.get('cursor')&&u.searchParams.get('cursor')!.length<=4096&&u.searchParams.get('line_id')===line&&(citations||u.searchParams.get('relation')===relation&&(u.searchParams.get('q')??'')===query)&&u.searchParams.get('limit')==='25'&&[...u.searchParams.keys()].every(k=>allowed.includes(k)&&u.searchParams.getAll(k).length===1)
 }
 async function page<T>(path:string,initial:string,next:string|undefined,parse:(v:unknown)=>T,binding?:LinkContext,citations=false):Promise<LinkPage<T>>{
  if(next&&!continuation(next,path,citations))throw new CorrectionWriteError()
  signal.throwIfAborted();const r=await fetch(next??initial,{credentials:'same-origin',cache:'no-store',redirect:'error',signal:AbortSignal.any([signal,AbortSignal.timeout(15000)])});signal.throwIfAborted();if([401,403].includes(r.status))clearReviewRecovery();if(r.status===401)unauthorized();if(!r.ok)throw new CorrectionWriteError(r.status)
  const raw=await r.text();signal.throwIfAborted();if(new TextEncoder().encode(raw).length>1048576)throw new CorrectionWriteError()
  let v:unknown;try{v=JSON.parse(raw)}catch{throw new CorrectionWriteError()}
  if(!object(v)||!object(v.context))throw new CorrectionWriteError();const c=v.context
  if(c.case_id!==caseId||c.case_version!==expected.case_version||c.input_revision!==expected.input_revision||!version(c.batch_context_generation)||c.relation!==relation||c.line_id!==line||binding&&['case_id','case_version','input_revision','batch_context_generation','relation','line_id'].some(k=>c[k]!==binding[k as keyof LinkContext]))throw new CorrectionWriteError(409)
  if(!Array.isArray(v.items)||v.items.length>100||!(v.next_cursor===null||text(v.next_cursor)&&!!v.next_cursor)||!(v.next_url===null||continuation(v.next_url,path,citations))||(v.next_url===null)!==(v.next_cursor===null)||typeof v.next_url==='string'&&new URL(v.next_url,'http://links.local').searchParams.get('cursor')!==v.next_cursor)throw new CorrectionWriteError()
  const items=v.items.map(parse);if(new Set(items.map(x=>(x as {id:string}).id)).size!==items.length)throw new CorrectionWriteError()
  return {context:{case_id:caseId,case_version:c.case_version as string,input_revision:c.input_revision as string,batch_context_generation:c.batch_context_generation as string,relation,line_id:line},items,next_url:v.next_url as string|null}
 }
 return {
  targets(next?:string,binding?:LinkContext){return page(base,base+'?'+params,next,v=>{
   if(!object(v)||!id(v.id)||!id(v.document_id)||!id(v.source_record_id)||!text(v.label,512)||typeof v.can_confirm!=='boolean'||!(v.blocked_reason===null||text(v.blocked_reason,80))||!nullableId(v.link_id)||![null,'candidate','confirmed','rejected'].includes(v.state as string|null)||(v.state===null)!==(v.link_id===null))throw new CorrectionWriteError()
   return {id:v.id,document_id:v.document_id,source_record_id:v.source_record_id,label:v.label,can_confirm:v.can_confirm,blocked_reason:v.blocked_reason,link_id:v.link_id,state:v.state} as LinkTarget
  },binding)},
  citations(target:LinkTarget,next?:string,binding?:LinkContext){if(!id(target.id))throw new CorrectionWriteError();const path=base+'/'+relation+'/'+target.id+'/citations';return page(path,path+'?'+citationParams,next,v=>{
   if(!object(v)||!id(v.id)||v.document_id!==target.document_id||!text(v.field_path)||!['csv','pdf','eml_header','eml_body'].includes(v.location_kind as string)||![v.record_number,v.page,v.char_start,v.char_end].every(n=>n===null||typeof n==='number'&&Number.isSafeInteger(n)&&n>=0)||![v.column_name,v.header_name].every(n=>n===null||text(n))||!text(v.excerpt,1024)||typeof v.incomplete!=='boolean')throw new CorrectionWriteError()
   return Object.fromEntries(['id','document_id','field_path','location_kind','record_number','column_name','page','header_name','char_start','char_end','excerpt','incomplete'].map(k=>[k,v[k]])) as unknown as LinkCitation
  },binding,true)},
 }
}
export function linkCommand(context:ReadContext,relation:Relation,line:string|null,target:LinkTarget,action:LinkAction,citation:LinkCitation,rationale:string):Omit<FieldCommand,'fields'|'links'>&{fields:[];links:LinkOperation[]}{
 if(!version(context.case_version)||!version(context.input_revision)||!relations.includes(relation)||!['candidate','confirm','reject','remove'].includes(action)||(relation==='po_line'||relation==='receipt')!==(line!==null)||line!==null&&!id(line)||!id(target.id)||!id(citation.id)||target.document_id!==citation.document_id||!text(rationale)||!rationale.trim()||action==='confirm'&&!target.can_confirm||action==='reject'&&target.state!=='candidate'||['reject','remove'].includes(action)&&!id(target.link_id))throw new CorrectionWriteError(422)
 return {expected_case_version:context.case_version,idempotency_key:crypto.randomUUID(),rationale,fields:[],links:[{action,relation,target_id:target.id,...(line?{line_id:line}:{}),...(['reject','remove'].includes(action)?{link_id:target.link_id!}:{}),citation_ids:[citation.id]}]}
}
