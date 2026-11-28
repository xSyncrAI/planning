import {parseQueueResult,type QueueResult} from './queueResult'
export const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/
export const statuses = ['pending','awaiting_review','awaiting_information','auto_cleared','human_resolved','rejected','stale'] as const
export const types = ['price','quantity','missing','duplicate','extraction','unsupported','processing'] as const
export const labels: Record<string,string> = {pending:'Pending',awaiting_review:'Review required',awaiting_information:'Awaiting information',auto_cleared:'Auto-cleared',human_resolved:'Human resolved',rejected:'Rejected',stale:'Stale analysis'}
export const object = (v:unknown):v is Record<string,unknown> => !!v && typeof v === 'object' && !Array.isArray(v)
const text = (v:unknown):v is string => typeof v === 'string' && [...v].length <= 4096
const nullable = (v:unknown) => v === null || text(v)
const one = (v:unknown,values:readonly string[]) => typeof v==='string' && values.includes(v)
const id = (v:unknown):v is string => typeof v==='string' && uuid.test(v)
export interface CaseRow {
 id:string; organization_id:string; batch_id:string; source_record_id:string; document_id:string;created_at:string;
 business_pack_id:string;pack_version:string;input_revision:string;version:string;status:typeof statuses[number];
 invoice_number:string|null;supplier_id:string|null;supplier_name:string|null;po_number:string|null;invoice_total:string|null;currency:string|null;discrepancy:string|null;
 reconciliation_result?:QueueResult|null;
 state:{processing:string;analysis_freshness:string|null;current_outcome:string|null;last_accepted_outcome:string|null;can_close:boolean}
}
export interface CaseDetail extends CaseRow { revision_id?:string;invoice_date?:string|null;remit_to_address?:string|null;tax?:string|null;shipping?:string|null;discount?:string|null;classifications_url?:string; extraction_url?:string|null; accepted_analysis:{id:string;current:boolean;graph_version?:string|null}|null }
export interface CasePage {total_count:string;items:CaseRow[];next_cursor:string|null;next_url:string|null}
export class CaseError extends Error {
 status:number;correlation:string
 constructor(status=0,correlation=''){super(status===403?'You no longer have access to these cases.':status===404?'This case is unavailable.':status===409||status===422?'This queue position is no longer available. Restart with the current filters.':'The case service is unavailable. Please retry.');this.status=status;this.correlation=correlation}
}
function row(v:unknown,org:string):v is CaseRow {
 if(!object(v)||!id(v.id)||v.organization_id!==org||![v.batch_id,v.source_record_id,v.document_id].every(id)||!text(v.created_at)||!Number.isFinite(Date.parse(v.created_at))||!text(v.business_pack_id)||!text(v.pack_version)||![v.input_revision,v.version].every(x=>typeof x==='string'&&/^[1-9][0-9]{0,18}$/.test(x))||!one(v.status,statuses))return false
 if(![v.invoice_number,v.supplier_id,v.supplier_name,v.po_number,v.invoice_total,v.currency,v.discrepancy].every(nullable))return false
 const s=v.state
 return object(s)&&one(s.processing,['not_started','queued','running','completed','failed'])&&(s.analysis_freshness===null||one(s.analysis_freshness,['current','stale']))&&(s.current_outcome===null||one(s.current_outcome,['pending','awaiting_review','auto_cleared','human_resolved','rejected']))&&(s.last_accepted_outcome===null||one(s.last_accepted_outcome,['pending','awaiting_review','auto_cleared','human_resolved']))&&typeof s.can_close==='boolean'
}
function project(v:CaseRow):CaseRow {
 const {id,organization_id,batch_id,source_record_id,document_id,created_at,business_pack_id,pack_version,input_revision,version,status,invoice_number,supplier_id,supplier_name,po_number,invoice_total,currency,discrepancy,state}=v
 const {processing,analysis_freshness,current_outcome,last_accepted_outcome,can_close}=state
 return {id,organization_id,batch_id,source_record_id,document_id,created_at,business_pack_id,pack_version,input_revision,version,status,invoice_number,supplier_id,supplier_name,po_number,invoice_total,currency,discrepancy,reconciliation_result:parseQueueResult(v.reconciliation_result),state:{processing,analysis_freshness,current_outcome,last_accepted_outcome,can_close}}
}
export function parseCaseRow(v:unknown,org:string):CaseRow {if(!row(v,org))throw new CaseError();return project(v)}
export function createCaseClient(org:string,signal:AbortSignal,unauthorized:()=>void,fetcher:typeof fetch=(...args)=>fetch(...args)) {
 if(!uuid.test(org))throw new CaseError()
 const base=`/api/v1/organizations/${org}/cases`
 async function request(path:string) {
  const correlation=crypto.randomUUID()
  try {
   signal.throwIfAborted()
   const response=await fetcher(path,{credentials:'same-origin',cache:'no-store',signal:AbortSignal.any([signal,AbortSignal.timeout(15000)]),headers:{'X-Correlation-ID':correlation}})
   const body:unknown=await response.json().catch(()=>null);signal.throwIfAborted()
   if(!response.ok){if(response.status===401)unauthorized();throw new CaseError(response.status,correlation)}
   return {body,correlation}
  }catch(e){signal.throwIfAborted();if(e instanceof CaseError)throw e;throw new CaseError(0,correlation)}
 }
 function continuation(value:unknown,query:URLSearchParams):value is string {
  if(typeof value!=='string'||value.length>4096||!value.startsWith(base+'?'))return false
  const u=new URL(value,'http://case.local');if(u.pathname!==base||u.hash)return false
  const expected=new URLSearchParams(query);expected.delete('cursor')
  for(const [k] of u.searchParams){if(u.searchParams.getAll(k).length!==1||!['q','status','cohort','type','supplier_id','batch_id','limit','cursor'].includes(k))return false}
  const cursor=u.searchParams.get('cursor');if(!cursor||cursor.length>4096)return false
  const actual=new URLSearchParams(u.searchParams);actual.delete('cursor');actual.sort();expected.sort()
  return actual.toString()===expected.toString()
 }
 return {
  async list(query:URLSearchParams):Promise<CasePage>{
   const {body,correlation}=await request(`${base}?${query}`)
   if(!object(body)||typeof body.total_count!=='string'||!/^(0|[1-9][0-9]{0,19})$/.test(body.total_count)||!Array.isArray(body.items)||body.items.length>Number(query.get('limit')??25)||!body.items.every(v=>row(v,org))||new Set(body.items.map(v=>v.id)).size!==body.items.length||!(body.next_cursor===null||typeof body.next_cursor==='string'&&body.next_cursor.length>0&&body.next_cursor.length<=4096)||!(body.next_url===null||continuation(body.next_url,query))||(body.next_cursor===null)!==(body.next_url===null)||typeof body.next_url==='string'&&new URL(body.next_url,'http://case.local').searchParams.get('cursor')!==body.next_cursor)throw new CaseError(0,correlation)
   return {total_count:body.total_count,items:body.items.map(project),next_cursor:body.next_cursor as string|null,next_url:body.next_url as string|null}
  },
  async detail(caseId:string):Promise<CaseDetail>{
   if(!uuid.test(caseId))throw new CaseError(404)
   const {body,correlation}=await request(`${base}/${caseId}`)
   if(!row(body,org)||body.id!==caseId||!object(body)||!(body.accepted_analysis===null||object(body.accepted_analysis)&&id(body.accepted_analysis.id)&&typeof body.accepted_analysis.current==='boolean'&&(body.accepted_analysis.graph_version===undefined||body.accepted_analysis.graph_version===null||typeof body.accepted_analysis.graph_version==='string')))throw new CaseError(0,correlation)
   if(body.extraction_url!==undefined&&body.extraction_url!==null&&body.extraction_url!==`${base}/${caseId}/extraction`)throw new CaseError(0,correlation)
   if(body.revision_id!==undefined&&!id(body.revision_id))throw new CaseError(0,correlation)
   const extra:Partial<CaseDetail>={}
   for(const field of ['invoice_date','remit_to_address','tax','shipping','discount'] as const)if(body[field]!==undefined){if(!(body[field]===null||typeof body[field]==='string'&&[...body[field]].length<=4096))throw new CaseError(0,correlation);extra[field]=body[field] as string|null}
   if(body.classifications_url!==undefined){if(!body.revision_id||body.classifications_url!==`${base}/${caseId}/values/revisions/${body.revision_id}`)throw new CaseError(0,correlation);extra.classifications_url=body.classifications_url as string}
   const a=body.accepted_analysis as CaseDetail['accepted_analysis']
   return {...project(body),...extra,...(body.revision_id?{revision_id:body.revision_id as string}:{}),extraction_url:body.extraction_url as string|null|undefined,accepted_analysis:a===null?null:{id:a.id,current:a.current,graph_version:a.graph_version}}
  }
 }
}
