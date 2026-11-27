import {clearReviewRecovery} from './reviewRecovery'
import {object,uuid,createCaseClient,type CaseDetail} from './api'

export type DecisionKind='resolve'|'reject'|'request_more'
export interface DecisionScope {issue_id:string;observation_id:string}
export interface DecisionIssue extends DecisionScope {check_type:string;category:'business'|'input'|'unsupported';eligible:boolean;resolved:boolean;blocked_reason:string|null}
export interface DecisionContext {case_id:string;case_version:string;input_revision:string;batch_context_generation:string;accepted_result_id:string|null;analysis_freshness:'current'|'stale'|null;can_resolve:boolean;can_reject:boolean;can_request_more:boolean;blocker_count:number;items:DecisionIssue[];next_cursor:string|null}
export interface DecisionCommand {kind:DecisionKind;expected_case_version:string;idempotency_key:string;rationale:string;authority_basis:string;scopes:DecisionScope[];provenance_ids:string[]}
export interface DecisionState {processing:string;analysis_freshness:string|null;current_outcome:string|null;last_accepted_outcome:string|null;can_close:boolean}
export interface DecisionReceipt {decision_id:string;case_id:string;actor_id:string;kind:DecisionKind;rationale:string;authority_basis:string;scopes:DecisionScope[];provenance_ids:string[];created_at:string;expected_case_version:string;resulting_case_version:string;committed_state:DecisionState}
export interface LegacyDecision {decision_id:string;case_id:string;actor_id:string;kind:DecisionKind;created_at:string;expected_case_version:string;receipt_available:false;rationale_url:string}
export type DecisionRecord=DecisionReceipt|LegacyDecision
export interface DecisionPage {items:DecisionRecord[];next_cursor:string|null}
const id=(v:unknown):v is string=>typeof v==='string'&&uuid.test(v)
const version=(v:unknown):v is string=>typeof v==='string'&&/^[1-9][0-9]{0,18}$/.test(v)&&BigInt(v)<=9223372036854775807n
const text=(v:unknown,max=4096,min=0):v is string=>typeof v==='string'&&[...v].length<=max&&[...v.trim()].length>=min&&!v.includes('\0')
const member=(v:unknown,values:readonly unknown[])=>values.includes(v)
const kind=(v:unknown):v is DecisionKind=>member(v,['resolve','reject','request_more'])
const cursor=(v:unknown):v is string|null=>v===null||text(v,4096,1)
const scopes=(v:unknown):v is DecisionScope[]=>Array.isArray(v)&&v.length<=100&&v.every(s=>object(s)&&id(s.issue_id)&&id(s.observation_id))&&new Set(v.map(s=>s.issue_id)).size===v.length
const ids=(v:unknown):v is string[]=>Array.isArray(v)&&v.length<=32&&v.every(id)&&new Set(v).size===v.length
export class DecisionError extends Error {
 status:number;uncertain:boolean
 constructor(status=0,uncertain=false){super(uncertain?'Decision outcome unconfirmed. It may already be saved. Retry the same decision or inspect recorded decisions before starting another.':status===401||status===403?'Decision access or security proof changed. Refresh the case.':status===409||status===422?'The decision context changed or the command was refused. Refresh eligibility and review the scope before preparing a new decision.':status===404?'Decision information is unavailable for this case.':'The decision service is unavailable. Retry the read or refresh the case.');this.status=status;this.uncertain=uncertain}
}
export const decisionBinding=(c:DecisionContext)=>JSON.stringify([c.case_id,c.case_version,c.input_revision,c.batch_context_generation,c.accepted_result_id,c.analysis_freshness,c.can_resolve,c.can_reject,c.can_request_more,c.blocker_count])
export function contextMatches(c:DecisionContext,d:CaseDetail){return c.case_id===d.id&&c.case_version===d.version&&c.input_revision===d.input_revision&&c.accepted_result_id===(d.accepted_analysis?.id??null)&&c.analysis_freshness===d.state.analysis_freshness}
export function parseDecisionContext(v:unknown,caseId:string):DecisionContext {
 if(!object(v)||v.case_id!==caseId||![v.case_version,v.input_revision,v.batch_context_generation].every(version)||!(v.accepted_result_id===null||id(v.accepted_result_id))||!member(v.analysis_freshness,[null,'current','stale'])||![v.can_resolve,v.can_reject,v.can_request_more].every(x=>typeof x==='boolean')||!Number.isSafeInteger(v.blocker_count)||Number(v.blocker_count)<0||!cursor(v.next_cursor)||!Array.isArray(v.items)||v.items.length>100)throw new DecisionError()
 const items=v.items.map(s=>{if(!object(s)||!id(s.issue_id)||!id(s.observation_id)||!text(s.check_type,256,1)||!member(s.category,['business','input','unsupported'])||typeof s.eligible!=='boolean'||typeof s.resolved!=='boolean'||!(s.blocked_reason===null||text(s.blocked_reason,256)))throw new DecisionError();return {issue_id:s.issue_id,observation_id:s.observation_id,check_type:s.check_type,category:s.category as DecisionIssue['category'],eligible:s.eligible,resolved:s.resolved,blocked_reason:s.blocked_reason as string|null}})
 if(new Set(items.map(s=>s.issue_id)).size!==items.length)throw new DecisionError()
 return {case_id:caseId,case_version:v.case_version as string,input_revision:v.input_revision as string,batch_context_generation:v.batch_context_generation as string,accepted_result_id:v.accepted_result_id as string|null,analysis_freshness:v.analysis_freshness as DecisionContext['analysis_freshness'],can_resolve:v.can_resolve as boolean,can_reject:v.can_reject as boolean,can_request_more:v.can_request_more as boolean,blocker_count:v.blocker_count as number,items,next_cursor:v.next_cursor}
}
function parseState(v:unknown):DecisionState {
 if(!object(v)||!member(v.processing,['not_started','queued','running','completed','failed'])||!member(v.analysis_freshness,[null,'current','stale'])||!member(v.current_outcome,[null,'pending','awaiting_review','auto_cleared','human_resolved','rejected'])||!member(v.last_accepted_outcome,[null,'pending','awaiting_review','auto_cleared','human_resolved'])||typeof v.can_close!=='boolean')throw new DecisionError()
 return {processing:v.processing as string,analysis_freshness:v.analysis_freshness as string|null,current_outcome:v.current_outcome as string|null,last_accepted_outcome:v.last_accepted_outcome as string|null,can_close:v.can_close}
}
export function parseDecision(v:unknown,base:string,caseId:string):DecisionRecord {
 if(!object(v)||!id(v.decision_id)||v.case_id!==caseId||!id(v.actor_id)||!kind(v.kind)||!text(v.created_at,128)||!Number.isFinite(Date.parse(v.created_at))||!version(v.expected_case_version))throw new DecisionError()
 const common={decision_id:v.decision_id,case_id:caseId,actor_id:v.actor_id,kind:v.kind,created_at:v.created_at,expected_case_version:v.expected_case_version}
 if(v.receipt_available===false){if(v.rationale_url!==base+'/values/decisions/'+v.decision_id)throw new DecisionError();return {...common,receipt_available:false,rationale_url:v.rationale_url}}
 if(!text(v.rationale,4096,12)||!text(v.authority_basis,4096,1)||!scopes(v.scopes)||!ids(v.provenance_ids)||!version(v.resulting_case_version)||BigInt(v.resulting_case_version)!==BigInt(v.expected_case_version)+1n||v.kind==='resolve'&&!v.scopes.length||v.kind==='reject'&&v.scopes.length)throw new DecisionError()
 return {...common,rationale:v.rationale,authority_basis:v.authority_basis,scopes:v.scopes.map(s=>({...s})),provenance_ids:[...v.provenance_ids],resulting_case_version:v.resulting_case_version,committed_state:parseState(v.committed_state)}
}
export function makeDecision(c:DecisionContext,kindValue:DecisionKind,selected:DecisionIssue[],rationale:string,basis:string):DecisionCommand {
 const target=kindValue==='reject'?[]:selected
 if(!kind(kindValue)||!(kindValue==='resolve'?c.can_resolve:kindValue==='reject'?c.can_reject:c.can_request_more)||!text(rationale,4096,12)||!text(basis,4096,1)||!scopes(target)||kindValue==='resolve'&&(!target.length||target.some(s=>!s.eligible||s.resolved||s.category!=='business')))throw new DecisionError(422)
 const command={kind:kindValue,expected_case_version:c.case_version,idempotency_key:crypto.randomUUID(),rationale:rationale.trim(),authority_basis:basis.trim(),scopes:target.map(({issue_id,observation_id})=>({issue_id,observation_id})),provenance_ids:[]}
 if(new TextEncoder().encode(JSON.stringify(command)).length>65536)throw new DecisionError(422)
 return command
}
const sameSet=(a:unknown[],b:unknown[])=>JSON.stringify([...a].sort())===JSON.stringify([...b].sort())
export function decisionClient(org:string,caseId:string,signal:AbortSignal,unauthorized:()=>void,denied:()=>void=()=>{}) {
 if(!id(org)||!id(caseId))throw new DecisionError(404)
 const base=`/api/v1/organizations/${org}/cases/${caseId}`
 async function request(path:string,method='GET',body?:string,proof?:string){
  signal.throwIfAborted()
  const r=await fetch(path,{method,credentials:'same-origin',cache:'no-store',redirect:'error',signal:AbortSignal.any([signal,AbortSignal.timeout(15000)]),headers:{'X-Correlation-ID':crypto.randomUUID(),...(body?{'Content-Type':'application/json'}:{}),...(proof?{'X-CSRF-Token':proof}:{})},...(body?{body}:{})})
  signal.throwIfAborted()
  if([401,403].includes(r.status))clearReviewRecovery();if(r.status===401)unauthorized();if(r.status===403)denied()
  if(!r.ok)throw new DecisionError(r.status,method==='POST'&&path===base+'/decisions'&&(r.status>=500||r.status===408))
  const v:unknown=await r.json();signal.throwIfAborted();return v
 }
 async function context(next:string|null=null){
  if(!cursor(next))throw new DecisionError()
  return parseDecisionContext(await request(base+'/decision-context?'+new URLSearchParams({limit:'25',...(next?{cursor:next}:{})})),caseId)
 }
 return {context,detail:()=>createCaseClient(org,signal,unauthorized).detail(caseId),
  async receipt(decisionId:string):Promise<DecisionRecord>{if(!id(decisionId))throw new DecisionError();const value=parseDecision(await request(base+'/decisions/'+decisionId),base,caseId);if(value.decision_id!==decisionId)throw new DecisionError();return value},
  async receipts(next:string|null=null):Promise<DecisionPage>{
   if(!cursor(next))throw new DecisionError()
   const v=await request(base+'/decisions?'+new URLSearchParams({limit:'25',...(next?{cursor:next}:{})}))
   if(!object(v)||!Array.isArray(v.items)||v.items.length>25||!cursor(v.next_cursor))throw new DecisionError()
   const items=v.items.map(r=>parseDecision(r,base,caseId));if(new Set(items.map(r=>r.decision_id)).size!==items.length)throw new DecisionError()
   return {items,next_cursor:v.next_cursor}
  },
  async legacyRationale(decisionId:string,offset=0){
   if(!id(decisionId)||!Number.isSafeInteger(offset)||offset<0)throw new DecisionError()
   const path=base+'/values/decisions/'+decisionId
   const v=await request(path+'?offset='+offset)
   if(!object(v)||v.encoding!=='text'||v.offset!==offset||!text(v.text,4096)||!(v.next_offset===null||Number.isSafeInteger(v.next_offset)&&v.next_offset===offset+[...v.text].length&&v.next_offset>offset)||v.next_url!==(v.next_offset===null?null:path+'?offset='+v.next_offset))throw new DecisionError()
   return {text:v.text,next:v.next_offset as number|null}
  },
  writer(command:DecisionCommand,binding:DecisionContext,actorId:string){
   const frozen=structuredClone(command),body=JSON.stringify(frozen)
   return {async send(retry=false):Promise<DecisionReceipt>{
    let dispatched=false
    try{
     if(!retry){const [fresh,d]=await Promise.all([context(),createCaseClient(org,signal,unauthorized).detail(caseId)]);if(!contextMatches(fresh,d)||decisionBinding(fresh)!==decisionBinding(binding))throw new DecisionError(409)}
     const proof=await request('/api/v1/auth/csrf','POST')
     if(!object(proof)||typeof proof.csrf_token!=='string'||!/^[A-Za-z0-9_-]{43}$/.test(proof.csrf_token))throw new DecisionError()
     signal.throwIfAborted();dispatched=true
     const value=await request(base+'/decisions','POST',body,proof.csrf_token),r=parseDecision(value,base,caseId)
     if('receipt_available'in r||r.actor_id!==actorId||r.kind!==frozen.kind||r.expected_case_version!==frozen.expected_case_version||r.rationale!==frozen.rationale||r.authority_basis!==frozen.authority_basis||!sameSet(r.scopes.map(s=>s.issue_id+':'+s.observation_id),frozen.scopes.map(s=>s.issue_id+':'+s.observation_id))||!sameSet(r.provenance_ids,frozen.provenance_ids))throw new DecisionError(0,true)
     return r
    }catch(e){signal.throwIfAborted();if(e instanceof DecisionError){if(dispatched&&e.status===0)throw new DecisionError(0,true);throw e}throw new DecisionError(0,dispatched)}
   }}
  }
 }
}
