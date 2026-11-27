import {clearReviewRecovery} from './reviewRecovery'
import {object,uuid} from './api'
export const historySections=['inputs','inputs/lines','inputs/evidence','checks','explanation','citations','participations','decisions'] as const
export type HistorySection=typeof historySections[number]
export interface RunContext {organization_id:string;case_id:string;case_version:string;current_accepted_result_id:string|null;current_analysis_fresh:boolean;request_id:string|null;result_id:string|null;selected_run_is_accepted:boolean;availability:string;acceptance_applicability:string}
export interface RevisionEntry {id:string;revision:string;created_at:string;actor_id:string|null;current_input:boolean;membership_quality:string;detail_url:string;lines_url:string;evidence_url:string}
export interface RunEntry {id:string;submission_id:string|null;case_revision_id:string;input_revision:string;context_generation:string;snapshot_id:string;snapshot_analysis_id:string;expected_case_version:string;configuration:Record<string,string>;created_at:string;processing:string;disposition:string|null;last_error:string|null;active:boolean;accepted:boolean;analysis_current:boolean;result_id:string|null;availability:string;detail_url:string}
export interface HistoricalItem {id:string;kind:string;label:string;value_preview:string;incomplete:boolean;value_url:string;check_type:string|null;execution_state:string|null;result:string|null;decision_id:string|null;receipt_url:string|null;at_acceptance:boolean|null;currently_applicable:boolean|null;acceptance_reason:string|null;current_reason:string|null}
export interface RunPage<T> {context:RunContext;items:T[];next_url:string|null}
export interface SelectedRun {context:RunContext;run:RunEntry;urls:Record<HistorySection,string>;versions_url:string|null}
export type RevisionReference=Pick<RevisionEntry,'id'|'revision'|'detail_url'|'lines_url'|'evidence_url'>
export interface RevisionValue {id:string;revision:number;created_at:string;changed_by:string|null;link_membership_quality:string|null;lines_url:string;evidence_url:string;values:Record<string,string|null>}
export interface RevisionPage {items:Record<string,unknown>[];next_url:string|null}
export const headerKeys=['invoice_number','supplier_id','supplier_name','remit_to_address','po_number','invoice_date','currency','tax','shipping','discount','invoice_total'] as const
const id=(v:unknown):v is string=>typeof v==='string'&&uuid.test(v)
const text=(v:unknown,max=4096):v is string=>typeof v==='string'&&[...v].length<=max&&!v.includes('\0')
const maybeId=(v:unknown):v is string|null=>v===null||id(v)
const version=(v:unknown):v is string=>typeof v==='string'&&/^[1-9][0-9]{0,18}$/.test(v)&&BigInt(v)<=9223372036854775807n
const member=(v:unknown,values:readonly unknown[])=>values.includes(v)
const availability=['available','not_produced','unsupported','invalid']
const date=(v:unknown):v is string=>text(v,100)&&Number.isFinite(Date.parse(v))
const nullable=(v:unknown,max=4096):v is string|null=>v===null||text(v,max)
export class RunReadError extends Error {
 status:number
 constructor(status=0){super(status===409||status===422?'History context changed. Refresh the selected revision or run.':status===401||status===403?'History access is no longer available.':status===404?'This historical resource is unavailable.':'Historical inspection is unavailable. Retry the read.');this.status=status}
}
export const runBinding=(c:RunContext)=>JSON.stringify(c)
export function runHistoryReader(org:string,caseId:string,signal:AbortSignal,unauthorized:()=>void,denied:()=>void){
 if(!id(org)||!id(caseId))throw new RunReadError(404)
 const base=`/api/v1/organizations/${org}/cases/${caseId}`
 async function get(path:string){
  signal.throwIfAborted()
  try{
   const r=await fetch(path,{credentials:'same-origin',redirect:'error',cache:'no-store',signal:AbortSignal.any([signal,AbortSignal.timeout(15000)])});signal.throwIfAborted()
   if([401,403].includes(r.status))clearReviewRecovery();if(r.status===401)unauthorized();if(r.status===403)denied();if(!r.ok)throw new RunReadError(r.status)
   const raw=await r.text();signal.throwIfAborted();if(new TextEncoder().encode(raw).length>1048576)throw new RunReadError()
   return JSON.parse(raw) as unknown
  }catch(e){signal.throwIfAborted();if(e instanceof RunReadError)throw e;throw new RunReadError()}
 }
 function context(v:unknown,request?:string):RunContext {
  if(!object(v)||v.organization_id!==org||v.case_id!==caseId||!version(v.case_version)||!maybeId(v.current_accepted_result_id)||typeof v.current_analysis_fresh!=='boolean'||!maybeId(v.request_id)||!maybeId(v.result_id)||typeof v.selected_run_is_accepted!=='boolean'||!member(v.availability,availability)||!member(v.acceptance_applicability,['recorded','unknown','not_accepted'])||request!==undefined&&v.request_id!==request)throw new RunReadError()
  return {organization_id:org,case_id:caseId,case_version:v.case_version,current_accepted_result_id:v.current_accepted_result_id,current_analysis_fresh:v.current_analysis_fresh,request_id:v.request_id,result_id:v.result_id,selected_run_is_accepted:v.selected_run_is_accepted,availability:v.availability as string,acceptance_applicability:v.acceptance_applicability as string}
 }
 function continuation(v:unknown,path:string,fragment=false):v is string {
  if(!text(v)||!v.startsWith(path+'?'))return false
  const u=new URL(v,'http://history.local'),allowed=fragment?['cursor','offset']:['cursor','limit']
  return u.pathname===path&&!u.hash&&!!u.searchParams.get('cursor')&&u.searchParams.get('cursor')!.length<=4096&&[...u.searchParams.keys()].every(k=>allowed.includes(k)&&u.searchParams.getAll(k).length===1)&&(!u.searchParams.has('limit')||/^(?:[1-9]|[1-9][0-9]|100)$/.test(u.searchParams.get('limit')!))&&(!u.searchParams.has('offset')||/^(?:0|[1-9][0-9]{0,9})$/.test(u.searchParams.get('offset')!))
 }
 function page<T>(v:unknown,path:string,parse:(x:unknown)=>T):{items:T[];next_url:string|null}{
  if(!object(v)||!Array.isArray(v.items)||v.items.length>100||!(v.next_cursor===null||text(v.next_cursor)&&!!v.next_cursor)||!(v.next_url===null||continuation(v.next_url,path))||(v.next_url===null)!==(v.next_cursor===null)||typeof v.next_url==='string'&&new URL(v.next_url,'http://history.local').searchParams.get('cursor')!==v.next_cursor)throw new RunReadError()
  const items=v.items.map(parse),ids=items.map(x=>(x as {id:string|null}).id).filter(x=>x!==null);if(new Set(ids).size!==ids.length)throw new RunReadError()
  return {items,next_url:v.next_url as string|null}
 }
 function revision(v:unknown):RevisionEntry {
  if(!object(v)||!id(v.id)||!version(v.revision)||!date(v.created_at)||!maybeId(v.actor_id)||typeof v.current_input!=='boolean'||!member(v.membership_quality,['current','legacy_current','unknown'])||v.detail_url!==base+'/revisions/'+v.id||v.lines_url!==v.detail_url+'/lines'||v.evidence_url!==v.detail_url+'/evidence')throw new RunReadError()
  return {id:v.id,revision:v.revision,created_at:v.created_at,actor_id:v.actor_id,current_input:v.current_input,membership_quality:v.membership_quality as string,detail_url:v.detail_url,lines_url:v.lines_url as string,evidence_url:v.evidence_url as string}
 }
 function run(v:unknown):RunEntry {
  if(!object(v)||!id(v.id)||!id(v.case_revision_id)||![v.submission_id,v.result_id].every(maybeId)||![v.snapshot_id,v.snapshot_analysis_id].every(id)||![v.input_revision,v.context_generation,v.expected_case_version].every(version)||!date(v.created_at)||!member(v.processing,['pending','running','failed','completed'])||!member(v.disposition,[null,'stored_unpromoted','historical','accepted','invalid'])||!nullable(v.last_error,80)||![v.active,v.accepted,v.analysis_current].every(x=>typeof x==='boolean')||!member(v.availability,availability)||v.detail_url!==base+'/runs/'+v.id||!object(v.configuration))throw new RunReadError()
  const config=v.configuration
  if(!['business_pack_id','pack_version','schema_version','evaluator_version'].every(k=>text(config[k],256)&&!!config[k])||!id(config.rule_set_id)||typeof config.definition_fingerprint!=='string'||!/^[0-9a-f]{64}$/.test(config.definition_fingerprint))throw new RunReadError()
  return {id:v.id,submission_id:v.submission_id as string|null,case_revision_id:v.case_revision_id,input_revision:v.input_revision as string,context_generation:v.context_generation as string,snapshot_id:v.snapshot_id as string,snapshot_analysis_id:v.snapshot_analysis_id as string,expected_case_version:v.expected_case_version as string,configuration:Object.fromEntries(['business_pack_id','pack_version','rule_set_id','schema_version','evaluator_version','definition_fingerprint'].map(k=>[k,config[k] as string])),created_at:v.created_at,processing:v.processing as string,disposition:v.disposition as string|null,last_error:v.last_error,active:v.active as boolean,accepted:v.accepted as boolean,analysis_current:v.analysis_current as boolean,result_id:v.result_id as string|null,availability:v.availability as string,detail_url:v.detail_url}
 }
 function historical(v:unknown,request:string):HistoricalItem {
  if(!object(v)||!id(v.id)||!text(v.kind,40)||!text(v.label,256)||!text(v.value_preview,1024)||typeof v.incomplete!=='boolean'||!text(v.value_url)||!['inputs','lines','evidence','checks','explanation','citations','participations','decisions','versions'].includes(v.kind))throw new RunReadError()
  const path=base+'/runs/'+request+'/values/'+v.kind+'/'+v.id
  if(!continuation(v.value_url,path,true))throw new RunReadError()
  if(![v.at_acceptance??null,v.currently_applicable??null].every(x=>x===null||typeof x==='boolean')||![v.check_type??null,v.execution_state??null,v.result??null,v.acceptance_reason??null,v.current_reason??null].every(x=>nullable(x,256))||!maybeId(v.decision_id??null)||!(v.receipt_url===undefined||v.receipt_url===null||id(v.decision_id)&&v.receipt_url===base+'/decisions/'+v.decision_id))throw new RunReadError()
  return {id:v.id,kind:v.kind,label:v.label,value_preview:v.value_preview,incomplete:v.incomplete,value_url:v.value_url,check_type:v.check_type as string??null,execution_state:v.execution_state as string??null,result:v.result as string??null,decision_id:v.decision_id as string??null,receipt_url:v.receipt_url as string??null,at_acceptance:v.at_acceptance as boolean??null,currently_applicable:v.currently_applicable as boolean??null,acceptance_reason:v.acceptance_reason as string??null,current_reason:v.current_reason as string??null}
 }
 async function discovery(kind:'runs'|'revisions',next?:string,binding?:RunContext):Promise<RunPage<RunEntry|RevisionEntry>> {
  const path=base+'/'+kind;if(next&&!continuation(next,path))throw new RunReadError()
  const v=await get(next??path+'?limit=25');if(!object(v))throw new RunReadError()
  const c=context(v.context);if(binding&&runBinding(binding)!==runBinding(c))throw new RunReadError(409)
  return {context:c,...page<RunEntry|RevisionEntry>(v,path,kind==='runs'?run:revision)}
 }
 return {
  discovery,
  async selected(request:string):Promise<SelectedRun>{
   if(!id(request))throw new RunReadError()
   const path=base+'/runs/'+request,v=await get(path);if(!object(v))throw new RunReadError()
   const c=context(v.context,request),entry=run(v.run);if(entry.id!==request||entry.result_id!==c.result_id||entry.availability!==c.availability)throw new RunReadError()
   const mapping:Record<HistorySection,string>={'inputs':v.inputs_url as string,'inputs/lines':path+'/inputs/lines','inputs/evidence':path+'/inputs/evidence',checks:v.checks_url as string,explanation:v.explanation_url as string,citations:v.citations_url as string,participations:v.participations_url as string,decisions:v.decisions_url as string}
   for(const section of historySections)if(mapping[section]!==path+'/'+section)throw new RunReadError()
   if(v.corrections_url!==base+'/corrections'||v.decision_receipts_url!==base+'/decisions'||!(v.versions_url===null||text(v.versions_url)&&(()=>{const root=path+'/values/versions/',u=new URL(v.versions_url,'http://history.local');return u.pathname.startsWith(root)&&id(u.pathname.slice(root.length))&&continuation(v.versions_url,u.pathname,true)})()))throw new RunReadError()
   return {context:c,run:entry,urls:mapping,versions_url:v.versions_url as string|null}
  },
  async section(selected:SelectedRun,kind:HistorySection,next?:string):Promise<RunPage<HistoricalItem>>{
   const path=selected.urls[kind];if(next&&!continuation(next,path))throw new RunReadError()
   const v=await get(next??path+'?limit=25');if(!object(v))throw new RunReadError()
   const c=context(v.context,selected.run.id);if(runBinding(c)!==runBinding(selected.context))throw new RunReadError(409)
   return {context:c,...page(v,path,x=>historical(x,selected.run.id))}
  },
  async fragment(selected:SelectedRun,url:string,offset:number){
   const path=new URL(url,'http://history.local').pathname,root=base+'/runs/'+selected.run.id+'/values/'
   const tail=path.slice(root.length).split('/');if(!path.startsWith(root)||tail.length!==2||!['inputs','lines','evidence','checks','explanation','citations','participations','decisions','versions'].includes(tail[0])||!id(tail[1])||!continuation(url,path,true)||Number(new URL(url,'http://history.local').searchParams.get('offset')??0)!==offset)throw new RunReadError()
   const v=await get(url);if(!object(v)||v.encoding!=='json'||v.offset!==offset||!text(v.text,4096)||!(v.next_offset===null||v.next_offset===offset+[...v.text].length&&v.next_offset>offset)||!(v.next_url===null||continuation(v.next_url,path,true)&&new URL(v.next_url,'http://history.local').searchParams.get('cursor')===new URL(url,'http://history.local').searchParams.get('cursor')&&Number(new URL(v.next_url,'http://history.local').searchParams.get('offset'))===v.next_offset)||(v.next_url===null)!==(v.next_offset===null)||runBinding(context(v.context,selected.run.id))!==runBinding(selected.context))throw new RunReadError(409)
   return {text:v.text,next_url:v.next_url as string|null,next_offset:v.next_offset as number|null}
  },
  async revision(entry:RevisionReference):Promise<RevisionValue>{
   if(!id(entry.id)||entry.detail_url!==base+'/revisions/'+entry.id)throw new RunReadError()
   const v=await get(entry.detail_url);if(!object(v)||!Array.isArray(v.items)||v.items.length!==1||v.next_cursor!==null||v.next_url!==null)throw new RunReadError()
   const h=v.items[0];if(!object(h)||h.id!==entry.id||!Number.isSafeInteger(h.revision)||String(h.revision)!==entry.revision||!date(h.created_at)||!maybeId(h.changed_by)||!member(h.link_membership_quality,[null,'unknown','current','legacy_current'])||h.lines_url!==entry.lines_url||h.evidence_url!==entry.evidence_url||!headerKeys.every(k=>nullable(h[k])))throw new RunReadError()
   return {id:h.id,revision:h.revision as number,created_at:h.created_at,changed_by:h.changed_by,link_membership_quality:h.link_membership_quality as string|null,lines_url:h.lines_url as string,evidence_url:h.evidence_url as string,values:Object.fromEntries(headerKeys.map(k=>[k,h[k] as string|null]))}
  },
  async revisionPage(entry:RevisionReference,kind:'lines'|'evidence',next?:string):Promise<RevisionPage>{
   const path=base+'/revisions/'+entry.id+'/'+kind;if(!id(entry.id)||next&&!continuation(next,path))throw new RunReadError()
   const v=await get(next??path+'?limit=25')
   return page(v,path,x=>{
    if(!object(x)||!(kind==='lines'?id(x.id):maybeId(x.id)))throw new RunReadError()
    const keys=kind==='lines'?['id','line_id','line_number','po_line_number','item_code','quantity','unit','unit_price','line_amount']:['id','line_id','state','method','supplier_version_id','po_version_id','po_line_version_id','receipt_version_id','email_version_id']
    if(kind==='lines'){if(!id(x.line_id)||![x.line_number,x.po_line_number].every(v=>v===null||Number.isSafeInteger(v))||!['item_code','quantity','unit','unit_price','line_amount'].every(k=>nullable(x[k])))throw new RunReadError()}
    else if(!maybeId(x.line_id)||!member(x.state,['candidate','confirmed','rejected'])||!nullable(x.method)||!keys.filter(k=>k.endsWith('_id')).every(k=>maybeId(x[k])))throw new RunReadError()
    return Object.fromEntries(keys.map(k=>[k,x[k]]))
   })
  },
 }
}
