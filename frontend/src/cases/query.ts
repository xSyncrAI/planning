import {object,statuses,types,uuid} from './api'
export const defaultQuery='limit=25'
const allowed=['q','status','cohort','type','supplier_id','batch_id','limit','cursor']
export function parseQuery(search:string){
 const q=new URLSearchParams(search);let valid=true
 for(const [k,v] of q){if(!allowed.includes(k)||q.getAll(k).length!==1||!v||v.includes('\0'))valid=false}
 if(q.has('q')&&[...q.get('q')!].length>200)valid=false
 if(q.has('cohort')&&(q.get('cohort')!=='review_required'||q.has('status')))valid=false
 if(q.has('status')&&!(statuses as readonly string[]).includes(q.get('status')!))valid=false
 if(q.has('type')&&!(types as readonly string[]).includes(q.get('type')!))valid=false
 if(q.has('batch_id')&&!uuid.test(q.get('batch_id')!))valid=false
 if([...(q.get('supplier_id')??'')].length>2048||(q.get('cursor')?.length??0)>4096)valid=false
 if(q.has('limit')&&!['25','50','100'].includes(q.get('limit')!))valid=false
 if(!q.has('limit'))q.set('limit','25')
 return {query:q,valid}
}
export interface QueueContext {scope:string;url:string;starts:string[];row?:string;top?:number;left?:number;windowTop?:number}
export function context(value:unknown,scope:string,url?:string):QueueContext|null {
 if(!object(value)||value.scope!==scope||typeof value.url!=='string'||!value.url.startsWith('/review?')||value.url.includes('#')||!parseQuery(value.url.slice(8)).valid||url&&url!==value.url)return null
 if(!Array.isArray(value.starts)||value.starts.length>1000||!value.starts.every(v=>typeof v==='string'&&v.length<=4096)||value.row!==undefined&&!(typeof value.row==='string'&&uuid.test(value.row)))return null
 if([value.top,value.left,value.windowTop].some(v=>v!==undefined&&(typeof v!=='number'||!Number.isFinite(v)||v<0)))return null
 return {scope,url:value.url,starts:[...value.starts] as string[],row:value.row as string|undefined,top:value.top as number|undefined,left:value.left as number|undefined,windowTop:value.windowTop as number|undefined}
}
