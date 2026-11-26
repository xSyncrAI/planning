import {object,uuid,type CaseDetail} from './api'
import type {Finding} from './checkPresentation'
export const states=['review_needed','not_evaluated','human_resolved','passed','not_applicable'] as const
const countKeys=['reported','applicable','passed','review_needed','not_evaluated','human_resolved','not_applicable'] as const
export type OutcomePage={projection_version:string;organization_id:string;case_id:string;analysis_id:string|null;input_revision:string;case_version:string;current:boolean;resolution_observation:string;coverage_available:boolean;coverage_reason:string|null;totals:Record<typeof countKeys[number],string|null>;items:Finding[];next_cursor:string|null;next_url:string|null}
const bounded=(v:unknown):v is string=>typeof v==='string'&&[...v].length<=4096
const nullable=(v:unknown)=>v===null||bounded(v)
export function parseOutcomes(v:unknown,org:string,caseId:string,analysisId:string,invoice?:CaseDetail):OutcomePage{
 const prefix=`/api/v1/organizations/${org}/cases/${caseId}`
 if(!object(v)||v.projection_version!=='check-outcomes-v1'||v.organization_id!==org||v.case_id!==caseId||v.analysis_id!==analysisId||typeof v.current!=='boolean'||!['input_revision','case_version'].every(k=>typeof v[k]==='string'&&/^[1-9][0-9]{0,18}$/.test(v[k] as string))||invoice&&(v.input_revision!==invoice.input_revision||v.case_version!==invoice.version||v.current!==invoice.accepted_analysis?.current)||typeof v.resolution_observation!=='string'||!/^[a-f0-9]{64}$/.test(v.resolution_observation)||typeof v.coverage_available!=='boolean'||!object(v.totals)||!Array.isArray(v.items)||v.items.length>100)throw new Error('Invalid outcomes')
 const totals=v.totals
 if(!countKeys.every(k=>v.coverage_available?typeof totals[k]==='string'&&/^(0|[1-9][0-9]{0,19})$/.test(totals[k] as string):totals[k]===null)||!(v.coverage_available?v.coverage_reason===null:['no_accepted_analysis','identity_unavailable','no_reported_checks'].includes(v.coverage_reason as string)))throw new Error('Invalid coverage')
 if(v.coverage_available){const n=(k:typeof countKeys[number])=>BigInt(totals[k] as string);if(n('reported')!==n('applicable')+n('not_applicable')||n('applicable')!==n('passed')+n('review_needed')+n('not_evaluated')+n('human_resolved')||n('reported')<BigInt(v.items.length))throw new Error('Invalid totals')}
 const ids=new Set<string>();let rank=-1
 const items=v.items.map((f:unknown)=>{
  if(!object(f)||typeof f.storage_check_id!=='string'||!uuid.test(f.storage_check_id)||typeof f.id!=='string'||!uuid.test(f.id)||ids.has(f.id)||!(f.canonical_check_id===null||typeof f.canonical_check_id==='string'&&uuid.test(f.canonical_check_id))||!(f.line_id===null||typeof f.line_id==='string'&&uuid.test(f.line_id))||typeof f.shared!=='boolean'||!bounded(f.check_type)||!['invoice','line','field','reference','po_line'].includes(f.scope as string)||![null,'business','input','unsupported','processing'].includes(f.issue_category as string|null)||!['not_run','pending','processing_failed','completed'].includes(f.execution_state as string)||![null,'pass','fail','unable_to_evaluate','not_applicable'].includes(f.result as string|null)||!states.includes(f.display_state as typeof states[number])||!object(f.compared)||!Object.values(f.compared).every(nullable)||!nullable(f.sentence)||typeof f.incomplete!=='boolean'||!nullable(f.reason_code)||f.citations_url!==prefix+'/citations')throw new Error('Invalid check')
  const state=f.display_state as typeof states[number];const nextRank=states.indexOf(state);if(nextRank<rank)throw new Error('Unordered checks');rank=nextRank
  ids.add(f.id)
  if(state==='passed'&&(f.execution_state!=='completed'||f.result!=='pass')||state==='human_resolved'&&(f.execution_state!=='completed'||f.result!=='fail'||f.issue_category!=='business'||!v.current)||state==='not_applicable'&&(f.execution_state!=='completed'||f.result!=='not_applicable')||state==='review_needed'&&(f.execution_state!=='completed'||f.result!=='fail'))throw new Error('Invalid state')
  if(state==='human_resolved'?typeof f.decision_id!=='string'||!uuid.test(f.decision_id)||f.receipt_url!==`${prefix}/decisions/${f.decision_id}`:f.decision_id!==null||f.receipt_url!==null)throw new Error('Invalid resolution')
  if(f.sentence===null?f.sentence_url!==null||f.incomplete:f.sentence_url!==`${prefix}/values/explanations/${f.canonical_check_id}`)throw new Error('Invalid explanation')
  return {...f,sentence:f.sentence??'',sentence_url:f.sentence_url??''} as unknown as Finding
 })
 if(v.coverage_available)for(const state of states){if(BigInt(items.filter(f=>f.display_state===state).length)>BigInt(totals[state] as string))throw new Error('Page exceeds cohort count')}
 if(!(v.next_cursor===null||typeof v.next_cursor==='string'&&v.next_cursor.length>0&&v.next_cursor.length<=4096)||!(v.next_url===null||validOutcomeNext(v.next_url,prefix,v.next_cursor))||(v.next_cursor===null)!==(v.next_url===null))throw new Error('Invalid continuation')
 return {...v,items} as unknown as OutcomePage
}
export function validOutcomeNext(value:unknown,prefix:string,cursor:unknown){
 if(typeof value!=='string'||value.length>4096||!value.startsWith(prefix+'/check-outcomes?'))return false
 const u=new URL(value,'http://case.local')
 return u.pathname===prefix+'/check-outcomes'&&!u.hash&&u.searchParams.get('cursor')===cursor&&[...u.searchParams.keys()].every(k=>['cursor','limit'].includes(k)&&u.searchParams.getAll(k).length===1)&&/^(100|[1-9][0-9]?)$/.test(u.searchParams.get('limit')??'')
}
