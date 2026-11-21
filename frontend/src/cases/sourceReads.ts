import {object,uuid} from './api'

export interface ReadContext {input_revision:string;case_version:string;accepted_result_id:string|null;analysis_current:boolean}
export interface InvoiceLine {id:string;line_id:string;line_number:number|null;po_line_number:number|null;item_code:string|null;quantity:string|null;unit:string|null;unit_price:string|null;line_amount:string|null}
export interface SourceCitation {id:string;document_id:string|null;field_path:string;location_kind:string;record_number:number|null;column_name:string|null;page:number|null;header_name:string|null;char_start:number|null;char_end:number|null;method:string;text_url:string;document_provenance_url:string|null}
export interface SourcePage<T> {items:T[];next_url:string|null}
const nullableText=(v:unknown)=>v===null||typeof v==='string'&&[...v].length<=4096
const nullableInteger=(v:unknown)=>v===null||typeof v==='number'&&Number.isSafeInteger(v)
export function collectionUrl(value:unknown,base:string,kind:'lines'|'citations'):value is string {
 if(typeof value!=='string'||value.length>4096||!value.startsWith(`${base}/${kind}?`))return false
 const url=new URL(value,'http://case.local')
 return url.pathname===`${base}/${kind}`&&!url.hash&&!!url.searchParams.get('cursor')&&[...url.searchParams.keys()].every(k=>['cursor','limit'].includes(k)&&url.searchParams.getAll(k).length===1)
}
export class SourceReadError extends Error {
 status:number
 constructor(status=0){super(status===409?'This case changed. Refresh the case before reading more evidence.':status===403?'Access to this case is no longer available.':'Case evidence could not be loaded.');this.status=status}
}
export function sourceReader(org:string,caseId:string,context:ReadContext,signal:AbortSignal,unauthorized:()=>void) {
 const base=`/api/v1/organizations/${org}/cases/${caseId}`
 if(!uuid.test(org)||!uuid.test(caseId))throw new SourceReadError()
 async function get(url:string) {
  const r=await fetch(url,{credentials:'same-origin',cache:'no-store',signal:AbortSignal.any([signal,AbortSignal.timeout(15000)])})
  if(r.status===401)unauthorized()
  if(!r.ok)throw new SourceReadError(r.status)
  const v:unknown=await r.json();signal.throwIfAborted();return v
 }
 function sameContext(value:unknown) {
  return object(value)&&value.input_revision===context.input_revision&&value.case_version===context.case_version&&value.accepted_result_id===context.accepted_result_id&&value.analysis_current===context.analysis_current
 }
 async function page<T>(kind:'lines'|'citations',valid:(v:unknown)=>boolean,next?:string):Promise<SourcePage<T>> {
  if(next&&!collectionUrl(next,base,kind))throw new SourceReadError()
  const v=await get(next??`${base}/${kind}`)
  if(!object(v)||!sameContext(v.context))throw new SourceReadError(409)
  if(!Array.isArray(v.items)||v.items.length>100||!v.items.every(valid)||new Set(v.items.map(x=>(x as {id:string}).id)).size!==v.items.length||!(v.next_url===null||collectionUrl(v.next_url,base,kind))||!(v.next_cursor===null||typeof v.next_cursor==='string')||(v.next_url===null)!==(v.next_cursor===null)||typeof v.next_url==='string'&&new URL(v.next_url,'http://case.local').searchParams.get('cursor')!==v.next_cursor)throw new SourceReadError()
  return {items:v.items as T[],next_url:v.next_url as string|null}
 }
 return {
  lines:(next?:string)=>page<InvoiceLine>('lines',v=>object(v)&&typeof v.id==='string'&&uuid.test(v.id)&&typeof v.line_id==='string'&&uuid.test(v.line_id)&&nullableInteger(v.line_number)&&nullableInteger(v.po_line_number)&&[v.item_code,v.quantity,v.unit,v.unit_price,v.line_amount].every(nullableText),next),
  citations:(next?:string)=>page<SourceCitation>('citations',v=>object(v)&&typeof v.id==='string'&&uuid.test(v.id)&&(v.document_id===null||typeof v.document_id==='string'&&uuid.test(v.document_id))&&typeof v.field_path==='string'&&v.field_path.length<=4096&&['csv','pdf','eml_header','eml_body','derived'].includes(v.location_kind as string)&&[v.record_number,v.page,v.char_start,v.char_end].every(nullableInteger)&&[v.column_name,v.header_name].every(nullableText)&&typeof v.method==='string'&&v.method.length<=4096&&v.text_url===`${base}/values/citations/${v.id}`&&(v.document_provenance_url===null||v.document_id!==null&&v.document_provenance_url===`/api/v1/organizations/${org}/documents/${v.document_id}/provenance`),next),
  async quotedText(citation:SourceCitation) {
   const url=`${base}/values/citations/${citation.id}`
   if(!uuid.test(citation.id)||citation.text_url!==url)throw new SourceReadError()
   // Recheck the revision binding before opening a fragment URL, which has no cursor binding.
   const current=await get(`${base}/citations?limit=1`)
   if(!object(current)||!sameContext(current.context))throw new SourceReadError(409)
   const fragment=await get(url)
   if(!object(fragment)||typeof fragment.text!=='string'||[...fragment.text].length>4096||fragment.offset!==0||fragment.encoding!=='text'||!(fragment.next_url===null||typeof fragment.next_url==='string'&&fragment.next_url===url+'?offset='+fragment.next_offset)||fragment.next_url!==null&&fragment.next_offset!==[...fragment.text].length)throw new SourceReadError()
   const latest=await get(`${base}/citations?limit=1`)
   if(!object(latest)||!sameContext(latest.context))throw new SourceReadError(409)
   return {text:fragment.text,truncated:fragment.next_url!==null}
  },
 }
}
