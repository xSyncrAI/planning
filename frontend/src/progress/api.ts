export const stageIds=['readiness','extraction','matching','reconciliation','outcomes'] as const
export type StageId=typeof stageIds[number]
export type Stage={stage:StageId;state:'queued'|'running'|'completed'|'failed'|'unavailable'|'blocked';unit:'files'|'requests'|'member_work';total:number|null;completed:number;running:number;failed:number;queued:number}
export type Execution={total:number;pending:number;running:number;failed:number;completed:number;superseded:number;outcome_pending:number;accepted?:number;historical?:number;invalid?:number;sync_available:boolean;reason_codes:string[]}
export type Progress={progress_version:'batch-progress-v1';organization_id:string;batch_id:string;submission_id:string;revision:number;observed_at:string|null;last_progress_at:string|null;observation:'available'|'unavailable'|'stalled';processing:'queued'|'running'|'completed'|'partial_failure'|'failed';active_stage:StageId;stages:Stage[];files:{included:number;excluded:number;ready:number;pending:number;failed:number};execution:Execution}
export type Ref={batch_id:string;submission_id:string;request_count?:number}
const object=(x:unknown):x is Record<string,unknown>=>!!x&&typeof x==='object'&&!Array.isArray(x)
const count=(v:unknown)=>typeof v==='number'&&Number.isSafeInteger(v)&&v>=0&&v<=1_000_000
const uuid=(v:unknown)=>typeof v==='string'&&/^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/.test(v)
const timestamp=(v:unknown)=>v===null||typeof v==='string'&&v.length<=64&&Number.isFinite(Date.parse(v))
export function validExecution(v:unknown):v is Execution {
 return object(v)&&['total','pending','running','failed','completed','superseded','outcome_pending'].every(k=>count(v[k]))&&['accepted','historical','invalid'].every(k=>v[k]===undefined||count(v[k]))&&typeof v.sync_available==='boolean'&&Array.isArray(v.reason_codes)&&v.reason_codes.length<=16&&v.reason_codes.every(x=>typeof x==='string'&&x.length<=128)&&(v.pending as number)+(v.running as number)+(v.failed as number)+(v.completed as number)===v.total
}
export function validProgress(v:unknown,org:string,ref?:Ref):v is Progress {
 if(!object(v)||v.progress_version!=='batch-progress-v1'||v.organization_id!==org||!uuid(v.batch_id)||!uuid(v.submission_id)||ref&&(v.batch_id!==ref.batch_id||v.submission_id!==ref.submission_id)||!Number.isSafeInteger(v.revision)||Number(v.revision)<0||!timestamp(v.observed_at)||!timestamp(v.last_progress_at)||!['available','unavailable','stalled'].includes(String(v.observation))||!['queued','running','completed','partial_failure','failed'].includes(String(v.processing))||!stageIds.includes(v.active_stage as StageId)||!validExecution(v.execution)||!object(v.files)||!['included','excluded','ready','pending','failed'].every(k=>count((v.files as Record<string,unknown>)[k]))||!Array.isArray(v.stages)||v.stages.length!==5)return false
 if(ref?.request_count!==undefined&&v.execution.total!==ref.request_count)return false
 return v.stages.every((s,i)=>object(s)&&s.stage===stageIds[i]&&['queued','running','completed','failed','unavailable','blocked'].includes(String(s.state))&&['files','requests','member_work'].includes(String(s.unit))&&(s.total===null||count(s.total))&&['completed','running','failed','queued'].every(k=>count(s[k]))&&(s.total===null||(s.completed as number)+(s.running as number)+(s.failed as number)+(s.queued as number)===s.total))
}
export function validPage(v:unknown,org:string):v is {items:Progress[];next_cursor:string|null} {
 return object(v)&&Array.isArray(v.items)&&v.items.length<=20&&v.items.every(p=>validProgress(p,org))&&new Set(v.items.map(p=>p.submission_id)).size===v.items.length&&(v.next_cursor===null||typeof v.next_cursor==='string'&&v.next_cursor.length<=4096)
}
export const refKey=(r:Ref)=>r.submission_id
export const terminal=(p:Progress)=>['completed','partial_failure','failed'].includes(p.processing)
