import Ajv2020 from 'ajv/dist/2020'
import addFormats from 'ajv-formats'
import schema from './report.schema.json'
export type Metric={id:string;path:string;stage:string;suite:string;category:string;unit:string;statistic:string;status:'measured'|'unmeasured'|'undefined';reason:string|null;value:string|null;numerator:number|null;denominator:number|null;sample_count:number|null}
export type Sample={path:string;stage:string;suite:string;cases:number;families:number;batches:number;executions:number;completed:number;extraction_failed:number;processing_failed:number;abstained:number}
export type Aggregate={cases:number;families:number;batches:number;samples:Sample[];metrics:Metric[]}
export type Report={schema_version:'evaluation-v1';organization_id:string;run_id:string;dataset_version:string;executed_at:string;frozen_at:string|null;cohort:'independent_heldout'|'development'|'compromised';versions:{software:string;graph:string;policy:string;provider:string;model:string};limitations:string[];aggregate:Aggregate;batch_slices:{batch_id:string;aggregate:Aggregate}[]}
export type Published={availability:'available';published_at:string;report:Report}
export type Run={run_id:string;dataset_version:string;cohort:Report['cohort'];executed_at:string;published_at:string}
export type Runs={organization_id:string;items:Run[];next_cursor:string|null;default_run_id:string|null}
export class EvaluationError extends Error{status:number;constructor(status=0){super('Evaluation is temporarily unavailable.');this.status=status}}
const ajv=new Ajv2020({strict:false,allErrors:false});addFormats(ajv)
const validate=ajv.compile(schema)
const uuid=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i
const date=(v:unknown)=>typeof v==='string'&&Number.isFinite(Date.parse(v))
function checkAggregate(a:Aggregate){
 if(a.families>a.cases||a.batches>a.families)throw new EvaluationError()
 const keys=a.samples.map(s=>`${s.path}:${s.stage}:${s.suite}`)
 if(new Set(keys).size!==keys.length)throw new EvaluationError()
 for(const s of a.samples)if(s.cases>a.cases||s.families>a.families||s.batches>a.batches||s.families>s.cases||s.batches>s.families||s.cases>s.executions||s.completed+s.extraction_failed+s.processing_failed+s.abstained!==s.executions)throw new EvaluationError()
 const seen=new Set<string>()
 for(const m of a.metrics){
  const k=`${m.path}:${m.stage}:${m.suite}`,sample=a.samples[keys.indexOf(k)],key=`${k}:${m.id}:${m.category}:${m.statistic}`
  if(!sample||seen.has(key))throw new EvaluationError();seen.add(key)
  if(m.status==='unmeasured'){if(!m.reason||m.reason==='zero_denominator'||[m.value,m.numerator,m.denominator,m.sample_count].some(v=>v!==null))throw new EvaluationError();continue}
  if(m.status==='undefined'){if(m.statistic!=='ratio'||m.reason!=='zero_denominator'||m.value!==null||m.numerator!==0||m.denominator!==0||m.sample_count!==null)throw new EvaluationError()}
  else{
   if(m.reason!==null||m.value===null)throw new EvaluationError()
   const n=Number(m.value)
   if(m.statistic==='ratio'){if(m.numerator===null||!m.denominator||m.numerator>m.denominator||m.sample_count!==null||Math.abs(n-m.numerator/m.denominator)>1.1e-12)throw new EvaluationError()}
   else if(m.statistic==='count'){if(n!==m.numerator||m.denominator!==null||m.sample_count!==null)throw new EvaluationError()}
   else if(!m.sample_count||m.numerator!==null||m.denominator!==null)throw new EvaluationError()
  }
  if(['structured_output_validity','failure_isolation'].includes(m.id)&&(m.unit!=='execution'||m.denominator!==sample.executions))throw new EvaluationError()
  if(['unsafe_auto_clear_rate','unsafe_review_required_rate'].includes(m.id)&&(m.unit!=='invoice_case'||m.denominator===null||m.denominator>sample.cases))throw new EvaluationError()
 }
}
export function published(value:unknown,org:string,run:string):Published{
 const v=value as Published
 if(!v||Object.keys(v).sort().join(',')!=='availability,published_at,report'||v.availability!=='available'||!date(v.published_at)||!validate(v.report)||v.report.organization_id!==org||v.report.run_id!==run)throw new EvaluationError()
 const r=v.report
 if(r.cohort==='independent_heldout'&&(!r.frozen_at||Date.parse(r.frozen_at)>Date.parse(r.executed_at)||r.limitations.some(l=>['development_verification','cohort_compromised'].includes(l))))throw new EvaluationError()
 if(!r.limitations.includes('small_synthetic_cohort')||(r.cohort==='development'&&!r.limitations.includes('development_verification'))||(r.cohort==='compromised'&&!r.limitations.includes('cohort_compromised')))throw new EvaluationError()
 checkAggregate(r.aggregate);for(const s of r.batch_slices){checkAggregate(s.aggregate);if(s.aggregate.batches!==1||s.aggregate.cases>r.aggregate.cases||s.aggregate.families>r.aggregate.families)throw new EvaluationError()}
 if(new Set(r.batch_slices.map(s=>s.batch_id)).size!==r.batch_slices.length||r.batch_slices.length>r.aggregate.batches)throw new EvaluationError()
 return v
}
export function runs(value:unknown,org:string):Runs{
 const v=value as Runs
 if(!v||Object.keys(v).sort().join(',')!=='default_run_id,items,next_cursor,organization_id'||v.organization_id!==org||!Array.isArray(v.items)||v.items.length>100||(v.next_cursor!==null&&(typeof v.next_cursor!=='string'||v.next_cursor.length>512)))throw new EvaluationError()
 for(const r of v.items)if(!r||Object.keys(r).sort().join(',')!=='cohort,dataset_version,executed_at,published_at,run_id'||!uuid.test(r.run_id)||!['independent_heldout','development','compromised'].includes(r.cohort)||typeof r.dataset_version!=='string'||!/^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$/.test(r.dataset_version)||!date(r.published_at)||!date(r.executed_at))throw new EvaluationError()
 if(v.default_run_id!==null&&!uuid.test(v.default_run_id))throw new EvaluationError()
 if(new Set(v.items.map(r=>r.run_id)).size!==v.items.length)throw new EvaluationError()
 return v
}
export function client(org:string,signal:AbortSignal,endSession:()=>void,fetcher:typeof fetch=(...args)=>fetch(...args)){
 async function read(path:string){
  try{
   if(!uuid.test(org))throw new EvaluationError()
   signal.throwIfAborted()
   const response=await fetcher(`/api/v1/organizations/${org}/evaluations${path}`,{credentials:'same-origin',cache:'no-store',signal:AbortSignal.any([signal,AbortSignal.timeout(15000)])})
   signal.throwIfAborted()
   if(!response.ok){if(response.status===401)endSession();throw new EvaluationError(response.status)}
   const reader=response.body?.getReader();if(!reader)throw new EvaluationError()
   let size=0,text='';const decoder=new TextDecoder()
   try{for(;;){const part=await reader.read();signal.throwIfAborted();if(part.done)break;size+=part.value.byteLength;if(size>1048576)throw new EvaluationError();text+=decoder.decode(part.value,{stream:true})}text+=decoder.decode()}finally{await reader.cancel().catch(()=>{});reader.releaseLock()}
   signal.throwIfAborted();return JSON.parse(text)
  }catch(e){signal.throwIfAborted();if(e instanceof EvaluationError)throw e;throw new EvaluationError()}
 }
 return {async list(cursor:string|null=null){return runs(await read(cursor?'?'+new URLSearchParams({cursor}):''),org)},async detail(run:string){if(!uuid.test(run))throw new EvaluationError(404);return published(await read('/'+run),org,run)}}
}
