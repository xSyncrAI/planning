import {clearReviewRecovery} from './reviewRecovery'
import {object,uuid} from './api'
import {createIntakeClient} from '../intake/api'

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
export async function readDocumentNames(org:string,batchId:string,signal:AbortSignal,unauthorized:()=>void) {
 if(!uuid.test(batchId))throw new SourceReadError()
 const client=createIntakeClient(org,signal,unauthorized)
 const names:Record<string,string>={}
 let cursor:string|undefined
 for(let i=0;i<5;i++){
  const page=await client.documents(batchId,cursor)
  for(const document of page.items)names[document.id]=document.filename
  if(!page.next_cursor)break
  cursor=page.next_cursor
 }
 return names
}
export function sourceReader(org:string,caseId:string,context:ReadContext,signal:AbortSignal,unauthorized:()=>void) {
 const base=`/api/v1/organizations/${org}/cases/${caseId}`
 if(!uuid.test(org)||!uuid.test(caseId))throw new SourceReadError()
 async function get(url:string) {
  const r=await fetch(url,{credentials:'same-origin',cache:'no-store',signal:AbortSignal.any([signal,AbortSignal.timeout(15000)])})
  signal.throwIfAborted()
  if([401,403].includes(r.status))clearReviewRecovery();if(r.status===401)unauthorized()
  if(!r.ok)throw new SourceReadError(r.status)
  const v:unknown=await r.json();signal.throwIfAborted();return v
 }
 function sameContext(value:unknown) {
  return object(value)&&value.input_revision===context.input_revision&&value.case_version===context.case_version&&value.accepted_result_id===context.accepted_result_id&&value.analysis_current===context.analysis_current
 }
 async function page<T>(kind:'lines'|'citations',valid:(v:unknown)=>boolean,next?:string,limit?:number):Promise<SourcePage<T>> {
  if(next&&!collectionUrl(next,base,kind))throw new SourceReadError()
  const v=await get(next??`${base}/${kind}${limit?'?limit='+limit:''}`)
  if(!object(v)||!sameContext(v.context))throw new SourceReadError(409)
  if(!Array.isArray(v.items)||v.items.length>100||!v.items.every(valid)||new Set(v.items.map(x=>(x as {id:string}).id)).size!==v.items.length||!(v.next_url===null||collectionUrl(v.next_url,base,kind))||!(v.next_cursor===null||typeof v.next_cursor==='string')||(v.next_url===null)!==(v.next_cursor===null)||typeof v.next_url==='string'&&new URL(v.next_url,'http://case.local').searchParams.get('cursor')!==v.next_cursor)throw new SourceReadError()
  return {items:v.items as T[],next_url:v.next_url as string|null}
 }
 const reader={
  sourceKinds:async()=>{
   const v=await get(base+'/evidence?limit=100')
   if(!object(v)||!sameContext(v.context)||!Array.isArray(v.items)||v.items.length>100||!v.items.every(e=>object(e)&&typeof e.document_id==='string'&&uuid.test(e.document_id)&&['invoice','supplier','po','receipt','email',null].includes(e.record_kind as string|null)))throw new SourceReadError()
   const kinds:Record<string,string>={};for(const e of v.items as {document_id:string;record_kind:string|null}[])if(e.record_kind)kinds[e.document_id]=e.record_kind
   return {kinds,more:v.next_url!==null}
  },
  lines:(next?:string,limit?:number)=>page<InvoiceLine>('lines',v=>object(v)&&typeof v.id==='string'&&uuid.test(v.id)&&typeof v.line_id==='string'&&uuid.test(v.line_id)&&nullableInteger(v.line_number)&&nullableInteger(v.po_line_number)&&[v.item_code,v.quantity,v.unit,v.unit_price,v.line_amount].every(nullableText),next,limit),
  citations:(next?:string,limit?:number)=>page<SourceCitation>('citations',v=>object(v)&&typeof v.id==='string'&&uuid.test(v.id)&&(v.document_id===null||typeof v.document_id==='string'&&uuid.test(v.document_id))&&typeof v.field_path==='string'&&v.field_path.length<=4096&&['csv','pdf','eml_header','eml_body','derived'].includes(v.location_kind as string)&&[v.record_number,v.page,v.char_start,v.char_end].every(nullableInteger)&&[v.column_name,v.header_name].every(nullableText)&&typeof v.method==='string'&&v.method.length<=4096&&v.text_url===`${base}/values/citations/${v.id}`&&(v.document_provenance_url===null||v.document_id!==null&&v.document_provenance_url===`/api/v1/organizations/${org}/documents/${v.document_id}/provenance`),next,limit),
  async citationBlock(next?:string):Promise<SourcePage<SourceCitation>> {
   let url=next;const items:SourceCitation[]=[];const visited=new Set<string>();const ids=new Set<string>()
   for(let i=0;i<5;i++){
    if(url&&visited.has(url))throw new SourceReadError()
    if(url)visited.add(url)
    // Existing collection reads remain bounded. Fetch at most 500 references per explicit block.
    const p=await reader.citations(url,100)
    for(const item of p.items){if(ids.has(item.id))throw new SourceReadError();ids.add(item.id)}
    items.push(...p.items);url=p.next_url??undefined
    if(!url)return {items,next_url:null}
   }
   return {items,next_url:url??null}
  },
  documentNames:(batchId:string)=>readDocumentNames(org,batchId,signal,unauthorized),
  async classifications(kind:'revisions'|'lines',revisionId:string):Promise<Record<string,string>|null>{
   if(!uuid.test(revisionId))throw new SourceReadError()
   const before=await get(base+'/citations?limit=1');if(!object(before)||!sameContext(before.context))throw new SourceReadError(409)
   const value=await get(base+'/values/'+kind+'/'+revisionId)
   if(!object(value)||value.encoding!=='json'||value.offset!==0||typeof value.text!=='string'||[...value.text].length>4096)throw new SourceReadError()
   const after=await get(base+'/citations?limit=1');if(!object(after)||!sameContext(after.context))throw new SourceReadError(409)
   if(value.next_url!==null)return null
   let classifications:unknown;try{classifications=JSON.parse(value.text)}catch{throw new SourceReadError()}
   if(!object(classifications)||Object.keys(classifications).length>100||!Object.entries(classifications).every(([k,v])=>k.length<=100&&typeof v==='string'&&v.length<=100))throw new SourceReadError()
   return classifications as Record<string,string>
  },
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
 return reader
}
