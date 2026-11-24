import {object,uuid} from './api'
import type {ReadContext} from './sourceReads'

export interface PdfCitation {region:string;page:1;bbox:number[];start:number;end:number;text_preview:string;text_complete:boolean;text_url:string;content_url:string}
export interface PdfField {field_path:string;line_id:string|null;original_value:string|number|null;value:string|number|null;classification:string;original_classification:string;method:'pending'|'unavailable'|'openai'|'correction';correction_id:string|null;original_raw_preview:string|null;original_raw_complete:boolean;original_raw_url:string;citations:PdfCitation[];citations_complete:boolean;citation_count:number}
export interface PdfMetadata {state:'pending'|'unavailable'|'completed'|'transient_failed'|'permanent_failed'|'indeterminate';current:boolean;document_id:string;preparation_id:string;extraction_id:string|null;requested_model:string;returned_model:string|null;prompt_version:string;parser_version:string;schema_version:string;recorded_call_count:number;input_tokens:number|null;output_tokens:number|null;failure_code:string|null;content_url:string}
export interface PdfPage {metadata:PdfMetadata;items:PdfField[];next_url:string|null}
export class PdfReadError extends Error {readonly status:number;constructor(status=0){super(status===409?'The case changed. Refresh it before reading more fields.':status===403?'You no longer have access to this extraction.':'PDF extraction details are unavailable. Please retry.');this.status=status}}
const text=(v:unknown,n=4096):v is string=>typeof v==='string'&&[...v].length<=n
const id=(v:unknown):v is string=>typeof v==='string'&&uuid.test(v)
const nullableId=(v:unknown):v is string|null=>v===null||id(v)
const nullableText=(v:unknown):v is string|null=>v===null||text(v)
const value=(v:unknown):v is string|number|null=>v===null||text(v)||typeof v==='number'&&Number.isSafeInteger(v)
const integer=(v:unknown,max:number):v is number=>typeof v==='number'&&Number.isInteger(v)&&v>=0&&v<=max
const nullableInteger=(v:unknown,max:number)=>v===null||integer(v,max)

export function createPdfReader(org:string,caseId:string,documentId:string,context:ReadContext,signal:AbortSignal,unauthorized:()=>void,fetcher:typeof fetch=(...args)=>fetch(...args)) {
 if(![org,caseId,documentId].every(id))throw new PdfReadError()
 const base=`/api/v1/organizations/${org}/cases/${caseId}/extraction`
 const content=`/api/v1/organizations/${org}/documents/${documentId}/content`
 let record:string|null|undefined
 async function get(path:string) {
  signal.throwIfAborted()
  try{
   const response=await fetcher(path,{credentials:'same-origin',cache:'no-store',redirect:'error',signal:AbortSignal.any([signal,AbortSignal.timeout(15000)])})
   const body:unknown=await response.json().catch(()=>null);signal.throwIfAborted()
   if(!response.ok){if(response.status===401)unauthorized();throw new PdfReadError(response.status)}
   return body
  }catch(error){signal.throwIfAborted();if(error instanceof PdfReadError)throw error;throw new PdfReadError()}
 }
 function nextURL(next:unknown,token:unknown):next is string|null {
  if(next===null)return token===null
  if(!text(next)||!text(token)||!token)return false
  const url=new URL(next,'http://case.local')
  return url.origin==='http://case.local'&&url.pathname===base&&!url.hash&&url.searchParams.size===2&&url.searchParams.getAll('cursor').length===1&&url.searchParams.get('cursor')===token&&url.searchParams.getAll('limit').length===1&&url.searchParams.get('limit')==='25'
 }
 function metadata(v:unknown):v is PdfMetadata {
  return object(v)&&['pending','unavailable','completed','transient_failed','permanent_failed','indeterminate'].includes(String(v.state))&&typeof v.current==='boolean'&&v.current===context.analysis_current&&v.document_id===documentId&&id(v.preparation_id)&&nullableId(v.extraction_id)&&text(v.requested_model,128)&&nullableText(v.returned_model)&&text(v.prompt_version,128)&&text(v.parser_version,128)&&text(v.schema_version,128)&&integer(v.recorded_call_count,2)&&nullableInteger(v.input_tokens,24000)&&nullableInteger(v.output_tokens,16384)&&(v.input_tokens===null)===(v.output_tokens===null)&&nullableText(v.failure_code)&&v.content_url===content&&(['pending','unavailable'].includes(String(v.state))===(v.extraction_id===null))&&((v.extraction_id===null&&v.recorded_call_count===0)||(v.extraction_id!==null&&v.recorded_call_count>0))
 }
 function field(v:unknown,extraction:string|null):v is PdfField {
  if(!object(v)||!text(v.field_path,80)||!/^(header\.[a-z_]+|lines\.[1-5]\.[a-z_]+)$/.test(v.field_path)||!nullableId(v.line_id)||v.field_path.startsWith('lines.')!==(v.line_id!==null)||!value(v.original_value)||!value(v.value)||!text(v.classification,80)||!text(v.original_classification,80)||!['pending','unavailable','openai','correction'].includes(String(v.method))||!nullableId(v.correction_id)||(v.method==='correction')!==(v.correction_id!==null)||(v.original_raw_preview!==null&&!text(v.original_raw_preview,1000))||typeof v.original_raw_complete!=='boolean'||v.original_raw_url!==base+'/fields/'+v.field_path+'?version='+context.case_version+'&record='+(extraction??'pending')||!Array.isArray(v.citations)||v.citations.length>16||typeof v.citations_complete!=='boolean'||!integer(v.citation_count,2048)||v.citation_count<v.citations.length)return false
  return v.citations.every(c=>object(c)&&text(c.region,20)&&/^r[1-9][0-9]{0,5}$/.test(c.region)&&c.page===1&&Array.isArray(c.bbox)&&c.bbox.length===4&&c.bbox.every(x=>typeof x==='number'&&Number.isFinite(x)&&x>=0)&&integer(c.start,100000)&&integer(c.end,100000)&&c.start<c.end&&text(c.text_preview,1000)&&typeof c.text_complete==='boolean'&&c.text_url===v.original_raw_url+'&region='+c.region&&c.content_url===content)
 }
 return {
  async page(next?:string):Promise<PdfPage>{
   if(next&&!nextURL(next,new URL(next,'http://case.local').searchParams.get('cursor')))throw new PdfReadError()
   const body=await get(next??base+'?limit=25')
   if(!object(body)||body.organization_id!==org||body.case_id!==caseId||!object(body.context)||body.context.input_revision!==context.input_revision||body.context.case_version!==context.case_version||body.context.accepted_result_id!==context.accepted_result_id||body.context.analysis_current!==context.analysis_current)throw new PdfReadError(409)
   if(!metadata(body.metadata))throw new PdfReadError()
   const info=body.metadata
   if(record!==undefined&&record!==info.extraction_id)throw new PdfReadError(409)
   if(!Array.isArray(body.items)||body.items.length>25||!body.items.every((v):v is PdfField=>field(v,info.extraction_id))||new Set(body.items.map(f=>f.field_path)).size!==body.items.length||!nextURL(body.next_url,body.next_cursor)||body.next_url!==null&&!body.items.length)throw new PdfReadError()
   record=info.extraction_id
   if(body.metadata.state!=='completed'&&body.items.some(f=>f.original_value!==null||f.original_classification!=='unknown'||f.original_raw_preview!==null||f.citations.length!==0||f.method==='openai'||f.method!=='correction'&&(f.value!==null||f.classification!=='unknown')))throw new PdfReadError()
   return {metadata:body.metadata,items:body.items,next_url:body.next_url}
  },
  async quote(field:PdfField,citation?:PdfCitation):Promise<{text:string;incomplete:boolean}>{
   if(record===undefined)throw new PdfReadError()
   const raw=base+'/fields/'+field.field_path+'?version='+context.case_version+'&record='+(record??'pending')
   if(field.original_raw_url!==raw||citation&&!field.citations.includes(citation))throw new PdfReadError()
   const latest=await get(base+'?limit=1')
   if(!object(latest)||!object(latest.context)||latest.context.case_version!==context.case_version||latest.context.input_revision!==context.input_revision||latest.context.accepted_result_id!==context.accepted_result_id||latest.context.analysis_current!==context.analysis_current)throw new PdfReadError(409)
   const body=await get(citation?.text_url??raw)
   if(!object(body)||!text(body.text)||body.offset!==0||body.encoding!=='text'||!(body.next_offset===null||integer(body.next_offset,2147483647))||!(body.next_url===null||text(body.next_url)))throw new PdfReadError()
   return {text:body.text,incomplete:body.next_offset!==null}
  },
 }
}
