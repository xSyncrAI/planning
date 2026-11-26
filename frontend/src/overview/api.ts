import {createCaseClient, object, statuses, types, uuid, type CaseRow} from '../cases/api'

export const processingKeys = ['not_started','queued','running','completed','failed'] as const
export const freshnessKeys = ['never_analyzed','current','stale'] as const
export const batchKeys = ['staging','ready','analyzing','failed'] as const
export const reviewStatuses = ['awaiting_review','awaiting_information'] as const
export type Issue = typeof types[number]
export type Status = typeof statuses[number]
export interface QueueFilter {status:typeof reviewStatuses[number];type:Issue;batch_id:string|null}
type Group<K extends string> = Record<K,string> & {denominator:string}
export interface Summary {
 scope:{organization_id:string;batch_id:string|null;observed_at:string;counting_unit:'invoice_case'}
 batches:{total:string;denominator:string;by_state:Record<typeof batchKeys[number],string>}
 cases:{total:string;processing:Group<typeof processingKeys[number]>;freshness:Group<typeof freshnessKeys[number]>;outcomes:Group<Status>}
 review_required:{count:string;denominator:string}
 attention:{counting_unit:'case_per_type';categories_overlap:true;items:{type:Issue;count:string;denominator:string;filters:QueueFilter[]}[]}
 amount_under_review:{basis:'invoice_total';eligible_case_count:string;included_case_count:string;excluded_case_count:string;missing_amount_count:string;missing_currency_count:string;currencies:{currency:string;amount:string;included_case_count:string}[]}
}
export class SummaryError extends Error {
 status:number;correlation:string
 constructor(status=0,correlation=''){super(status===403?'You no longer have access to this overview.':'The overview service is unavailable. Please retry.');this.status=status;this.correlation=correlation}
}
const record=(v:unknown):Record<string,unknown>=>{if(!object(v))throw new SummaryError();return v}
const count=(v:unknown):string=>{if(typeof v!=='string'||!/^(0|[1-9][0-9]{0,19})$/.test(v))throw new SummaryError();return v}
const same=(a:string,b:string)=>{if(BigInt(a)!==BigInt(b))throw new SummaryError()}
const atMost=(a:string,b:string)=>{if(BigInt(a)>BigInt(b))throw new SummaryError()}
const sum=(xs:string[])=>xs.reduce((a,b)=>a+BigInt(b),0n).toString()
function counts<K extends string>(v:unknown,keys:readonly K[]):Record<K,string>{const r=record(v);return Object.fromEntries(keys.map(k=>[k,count(r[k])])) as Record<K,string>}
function group<K extends string>(v:unknown,keys:readonly K[],total:string):Group<K>{const r=record(v),values=counts(r,keys),denominator=count(r.denominator);same(denominator,total);same(sum(Object.values(values) as string[]),total);return {...values,denominator}}
export function validateSummary(value:unknown,org:string,batch:string|null=null):Summary {
 const r=record(value),scope=record(r.scope),b=record(r.batches),c=record(r.cases),rev=record(r.review_required),a=record(r.attention),m=record(r.amount_under_review)
 if(scope.organization_id!==org||!uuid.test(org)||scope.batch_id!==batch||(batch!==null&&!uuid.test(batch))||scope.counting_unit!=='invoice_case'||typeof scope.observed_at!=='string'||scope.observed_at.length>64||!/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)$/.test(scope.observed_at)||!Number.isFinite(Date.parse(scope.observed_at)))throw new SummaryError()
 const total=count(c.total),batchTotal=count(b.total),batchDenominator=count(b.denominator),by_state=counts(b.by_state,batchKeys)
 same(batchTotal,batchDenominator);same(sum(Object.values(by_state)),batchTotal)
 const processing=group(c.processing,processingKeys,total),freshness=group(c.freshness,freshnessKeys,total),outcomes=group(c.outcomes,statuses,total)
 const review_required={count:count(rev.count),denominator:count(rev.denominator)}
 same(review_required.denominator,total);same(review_required.count,sum([outcomes.awaiting_review,outcomes.awaiting_information]))
 if(a.counting_unit!=='case_per_type'||a.categories_overlap!==true||!Array.isArray(a.items)||a.items.length!==types.length)throw new SummaryError()
 const items=a.items.map(v=>{
  const x=record(v);if(!types.includes(x.type as Issue))throw new SummaryError()
  const type=x.type as Issue,n=count(x.count),denominator=count(x.denominator);same(denominator,review_required.count);atMost(n,denominator)
  if(!Array.isArray(x.filters)||x.filters.length!==2)throw new SummaryError()
  const filters=x.filters.map(v=>{const f=record(v);if(!reviewStatuses.includes(f.status as typeof reviewStatuses[number])||f.type!==type||f.batch_id!==batch)throw new SummaryError();return {status:f.status as typeof reviewStatuses[number],type,batch_id:batch}})
  if(new Set(filters.map(f=>f.status)).size!==2)throw new SummaryError()
  return {type,count:n,denominator,filters}
 })
 if(new Set(items.map(i=>i.type)).size!==types.length||m.basis!=='invoice_total'||!Array.isArray(m.currencies)||m.currencies.length>100)throw new SummaryError()
 const coverage=counts(m,['eligible_case_count','included_case_count','excluded_case_count','missing_amount_count','missing_currency_count'] as const)
 same(coverage.eligible_case_count,review_required.count);same(sum([coverage.included_case_count,coverage.excluded_case_count]),coverage.eligible_case_count)
 for(const k of ['missing_amount_count','missing_currency_count'] as const)atMost(coverage[k],coverage.excluded_case_count)
 atMost(coverage.excluded_case_count,sum([coverage.missing_amount_count,coverage.missing_currency_count]))
 const currencies=m.currencies.map(v=>{const x=record(v);if(typeof x.currency!=='string'||!x.currency.length||[...x.currency].length>4096||typeof x.amount!=='string'||x.amount.length>128||!/^-?[0-9]+(?:\.[0-9]+)?$/.test(x.amount))throw new SummaryError();const n=count(x.included_case_count);if(n==='0')throw new SummaryError();return {currency:x.currency,amount:x.amount,included_case_count:n}})
 if(new Set(currencies.map(v=>v.currency)).size!==currencies.length)throw new SummaryError()
 same(sum(currencies.map(v=>v.included_case_count)),coverage.included_case_count)
 return {scope:{organization_id:org,batch_id:batch,observed_at:scope.observed_at,counting_unit:'invoice_case'},batches:{total:batchTotal,denominator:batchDenominator,by_state},cases:{total,processing,freshness,outcomes},review_required,attention:{counting_unit:'case_per_type',categories_overlap:true,items},amount_under_review:{basis:'invoice_total',...coverage,currencies}}
}
export function createSummaryClient(org:string,signal:AbortSignal,unauthorized:()=>void,fetcher:typeof fetch=(...args)=>fetch(...args)) {
 return {async read(batch:string|null=null):Promise<Summary>{
  const correlation=crypto.randomUUID()
  try{
   if(!uuid.test(org)||(batch!==null&&!uuid.test(batch)))throw new SummaryError()
   signal.throwIfAborted()
   const response=await fetcher(`/api/v1/organizations/${org}/summary${batch?`?batch_id=${batch}`:''}`,{credentials:'same-origin',cache:'no-store',signal:AbortSignal.any([signal,AbortSignal.timeout(15000)]),headers:{'X-Correlation-ID':correlation}})
   signal.throwIfAborted()
   if(!response.ok){if(response.status===401)unauthorized();throw new SummaryError(response.status,correlation)}
   // Bound bytes before JSON parsing, including chunked responses without Content-Length.
   const reader=response.body?.getReader();if(!reader)throw new SummaryError()
   const decoder=new TextDecoder();let text='',size=0
   try{for(;;){const {value,done}=await reader.read();signal.throwIfAborted();if(done)break;size+=value.byteLength;if(size>1048576)throw new SummaryError();text+=decoder.decode(value,{stream:true})}text+=decoder.decode()}finally{await reader.cancel().catch(()=>{});reader.releaseLock()}
   signal.throwIfAborted();return validateSummary(JSON.parse(text),org,batch)
  }catch(e){signal.throwIfAborted();if(e instanceof SummaryError)throw new SummaryError(e.status,correlation);throw new SummaryError(0,correlation)}
 }}
}
export function queueUrl(status:Status,type?:Issue){return '/review?'+new URLSearchParams({status,...(type?{type}:{}),limit:'25'})}
export const exactMoney=(amount:string,currency:string|null)=>`${amount} ${currency??'Unknown currency'}`
export async function reviewCandidate(org:string,signal:AbortSignal,unauthorized:()=>void,fetcher?:typeof fetch):Promise<CaseRow|null>{
 const client=createCaseClient(org,signal,unauthorized,fetcher)
 for(const status of reviewStatuses){const page=await client.list(new URLSearchParams({status,limit:'25'}));if(page.items.length){if(page.items.some(r=>r.status!==status))throw new SummaryError();return page.items[0]}}
 return null
}
