import {object,uuid} from './api'
export const resultLabels:Record<string,string>={price:'Price mismatch',quantity:'Quantity mismatch',missing:'Missing evidence',duplicate:'Possible duplicate',extraction:'Extraction issue',unsupported:'Unsupported check',processing:'Processing issue',other:'Other reported check'}
const keys=['reported','passed','review_needed','not_evaluated','human_resolved'] as const
export type QueueResult={projection_version:'queue-result-v1';available:boolean;reason:string|null;analysis_id:string|null;current:boolean;categories:string[];totals:Record<typeof keys[number],string|null>}
export function parseQueueResult(v:unknown):QueueResult|null {
 if(v===null||v===undefined)return null
 if(!object(v)||v.projection_version!=='queue-result-v1'||typeof v.available!=='boolean'||typeof v.current!=='boolean'||!(v.analysis_id===null||typeof v.analysis_id==='string'&&uuid.test(v.analysis_id))||!Array.isArray(v.categories)||v.categories.length>8||!v.categories.every(c=>typeof c==='string'&&Object.hasOwn(resultLabels,c))||new Set(v.categories).size!==v.categories.length||!object(v.totals))throw new Error('Invalid queue result')
 const totals=v.totals
 if(!keys.every(k=>v.available?typeof totals[k]==='string'&&/^(0|[1-9][0-9]{0,19})$/.test(totals[k] as string):totals[k]===null)||!(v.available?v.reason===null:['no_accepted_analysis','identity_unavailable','no_reported_checks'].includes(v.reason as string)))throw new Error('Invalid queue coverage')
 if(v.available&&(v.analysis_id===null||BigInt(totals.reported as string)<keys.slice(1).reduce((n,k)=>n+BigInt(totals[k] as string),0n)))throw new Error('Invalid queue totals')
 return v as QueueResult
}
export function resultText(r:QueueResult|null|undefined) {
 if(!r?.available)return r?.reason==='no_accepted_analysis'?'Not analyzed':'Result unavailable'
 const labels=r.categories.map(c=>resultLabels[c]).join(' · ')
 return (r.current?'':'Historical · ')+(labels|| (r.totals.passed===r.totals.reported?'Reported checks passed':'No reported discrepancy'))
}
