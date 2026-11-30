export const stageIds=['readiness','extraction','matching','reconciliation','outcomes'] as const
export type StageId=typeof stageIds[number]
export type Stage={stage:StageId;state:'queued'|'running'|'completed'|'failed'|'unavailable'|'blocked';unit:'files'|'requests'|'member_work';total:number|null;completed:number;running:number;failed:number;queued:number;blocked?:number}
export type Execution={total:number;pending:number;running:number;failed:number;completed:number;superseded:number;outcome_pending:number;accepted?:number;historical?:number;invalid?:number;sync_available:boolean;reason_codes:string[]}
export type Progress={progress_version:'batch-progress-v1'|'batch-progress-v2';organization_id:string;batch_id:string;submission_id:string;revision:number;observed_at:string|null;last_progress_at:string|null;observation:'available'|'unavailable'|'stalled';processing:'queued'|'running'|'completed'|'partial_failure'|'failed';active_stage:StageId;stages:Stage[];files:{included:number;excluded:number;ready:number;pending:number;failed:number};execution:Execution}
export type Ref={batch_id:string;submission_id:string;request_count?:number}
const object=(x:unknown):x is Record<string,unknown>=>!!x&&typeof x==='object'&&!Array.isArray(x)
const count=(v:unknown)=>typeof v==='number'&&Number.isSafeInteger(v)&&v>=0&&v<=1_000_000
const uuid=(v:unknown):v is string=>typeof v==='string'&&/^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/.test(v)
const timestamp=(v:unknown)=>v===null||typeof v==='string'&&v.length<=64&&Number.isFinite(Date.parse(v))
export function validExecution(v:unknown):v is Execution {
 return object(v)&&['total','pending','running','failed','completed','superseded','outcome_pending'].every(k=>count(v[k]))&&['accepted','historical','invalid'].every(k=>v[k]===undefined||count(v[k]))&&typeof v.sync_available==='boolean'&&Array.isArray(v.reason_codes)&&v.reason_codes.length<=16&&v.reason_codes.every(x=>typeof x==='string'&&x.length<=128)&&(v.pending as number)+(v.running as number)+(v.failed as number)+(v.completed as number)===v.total
}
export function validProgress(v:unknown,org:string,ref?:Ref):v is Progress {
 if(!object(v)||!['batch-progress-v1','batch-progress-v2'].includes(String(v.progress_version))||v.organization_id!==org||!uuid(v.batch_id)||!uuid(v.submission_id)||ref&&(v.batch_id!==ref.batch_id||v.submission_id!==ref.submission_id)||!Number.isSafeInteger(v.revision)||Number(v.revision)<0||!timestamp(v.observed_at)||!timestamp(v.last_progress_at)||!['available','unavailable','stalled'].includes(String(v.observation))||!['queued','running','completed','partial_failure','failed'].includes(String(v.processing))||!stageIds.includes(v.active_stage as StageId)||!validExecution(v.execution)||!object(v.files)||!['included','excluded','ready','pending','failed'].every(k=>count((v.files as Record<string,unknown>)[k]))||!Array.isArray(v.stages)||v.stages.length!==5)return false
 if(ref?.request_count!==undefined&&v.execution.total!==ref.request_count)return false
 return v.stages.every((s,i)=>object(s)&&s.stage===stageIds[i]&&['queued','running','completed','failed','unavailable','blocked'].includes(String(s.state))&&['files','requests','member_work'].includes(String(s.unit))&&(s.total===null||count(s.total))&&['completed','running','failed','queued'].every(k=>count(s[k]))&&(v.progress_version==='batch-progress-v1'||count(s.blocked))&&(s.total===null||(s.completed as number)+(s.running as number)+(s.failed as number)+(s.queued as number)+(v.progress_version==='batch-progress-v2'?s.blocked as number:0)===s.total))
}
export function validPage(v:unknown,org:string):v is {items:Progress[];next_cursor:string|null} {
 return object(v)&&Array.isArray(v.items)&&v.items.length<=20&&v.items.every(p=>validProgress(p,org))&&new Set(v.items.map(p=>p.submission_id)).size===v.items.length&&(v.next_cursor===null||typeof v.next_cursor==='string'&&v.next_cursor.length<=4096)
}
export const refKey=(r:Ref)=>r.submission_id
export const terminal=(p:Progress)=>['completed','partial_failure','failed'].includes(p.processing)

export type RunOutcomes={summary_version:'accepted-run-outcomes-v1';organization_id:string;batch_id:string;submission_id:string;observed_at:string;basis:'recorded_run_acceptance';total:number;accepted:number;auto_cleared:number;review_required:number;human_resolved:number;unavailable:number;historical:number;invalid:number;superseded:number}
export function validOutcomes(v:unknown,org:string,ref:Ref):v is RunOutcomes {
 return object(v)&&v.summary_version==='accepted-run-outcomes-v1'&&v.organization_id===org&&v.batch_id===ref.batch_id&&v.submission_id===ref.submission_id&&v.basis==='recorded_run_acceptance'&&typeof v.observed_at==='string'&&timestamp(v.observed_at)&&['total','accepted','auto_cleared','review_required','human_resolved','unavailable','historical','invalid','superseded'].every(k=>count(v[k]))&&(ref.request_count===undefined||v.total===ref.request_count)&&(v.auto_cleared as number)+(v.review_required as number)+(v.human_resolved as number)+(v.unavailable as number)===v.accepted&&(v.accepted as number)+(v.historical as number)+(v.invalid as number)<=(v.total as number)&&(v.superseded as number)<=(v.total as number)
}
export type RequestActivity={request_id:string;processing?:'pending'|'running'|'failed'|'completed';reason?:string|null;observation:null|{progress_version:'stage-observation-v1';request_id:string;organization_id:string;case_id:string;job_id:string;attempt_generation:number;sequence:number;last_progress_at:string;stages:Stage[]}}
export type ActivityPage={items:RequestActivity[];next_cursor:string|null}
export function validActivity(v:unknown,org:string):v is ActivityPage {
 if(!object(v)||!Array.isArray(v.items)||v.items.length>100||!(v.next_cursor===null||typeof v.next_cursor==='string'&&v.next_cursor.length<=4096))return false
 const seen=new Set<string>()
 return v.items.every(item=>{
  if(!object(item)||!uuid(item.request_id)||seen.has(item.request_id))return false
  seen.add(item.request_id)
  const o=item.observation
  if(o===null)return true
  if(!object(o)||o.progress_version!=='stage-observation-v1'||o.organization_id!==org||o.request_id!==item.request_id||!uuid(o.case_id)||!uuid(o.job_id)||!Number.isSafeInteger(o.attempt_generation)||Number(o.attempt_generation)<1||!Number.isSafeInteger(o.sequence)||Number(o.sequence)<1||typeof o.last_progress_at!=='string'||!timestamp(o.last_progress_at)||!Array.isArray(o.stages)||o.stages.length<1||o.stages.length>4)return false
  const stages=new Set<string>()
  return o.stages.every(s=>{
   if(!object(s)||!stageIds.slice(1).includes(s.stage as never)||stages.has(String(s.stage))||!['queued','running','completed','failed','unavailable','blocked'].includes(String(s.state))||!['files','requests','member_work'].includes(String(s.unit))||!(s.total===null||count(s.total))||!['completed','running','failed','queued'].every(k=>count(s[k])))return false
   stages.add(String(s.stage));return s.total===null||(s.completed as number)+(s.running as number)+(s.failed as number)+(s.queued as number)===s.total
  })
 })
}

export function joinActivity(stagePage:ActivityPage,raw:unknown):ActivityPage|null {
 if(!object(raw)||!Array.isArray(raw.items)||raw.items.length!==stagePage.items.length||raw.next_cursor!==stagePage.next_cursor)return null
 const items:RequestActivity[]=[]
 for(let i=0;i<stagePage.items.length;i++){
  const row=raw.items[i],stage=stagePage.items[i]
  if(!object(row)||row.id!==stage.request_id||!['pending','running','failed','completed'].includes(String(row.processing))||!(row.last_error===null||typeof row.last_error==='string'&&/^[a-z0-9_]{1,80}$/.test(row.last_error)))return null
  items.push({...stage,processing:row.processing as RequestActivity['processing'],reason:row.last_error as string|null})
 }
 return {...stagePage,items}
}
