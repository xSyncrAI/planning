import {CaseError,createCaseClient,type CaseDetail} from './api'
import {parseQuery,defaultQuery} from './query'
export type NextDecisionCase={kind:'found';detail:CaseDetail;query:string}|{kind:'paused';cursor:string}|{kind:'exhausted'}
export async function findNextDecisionCase(org:string,savedId:string,queryString:string,signal:AbortSignal,unauthorized:()=>void,cursor:string|null=null):Promise<NextDecisionCase>{
 const parsed=parseQuery(queryString||defaultQuery)
 if(!parsed.valid)throw new Error('Invalid queue context')
 const q=new URLSearchParams(parsed.query);q.delete('cursor');const client=createCaseClient(org,signal,unauthorized)
 if(cursor)q.set('cursor',cursor)
 const seen=new Set<string>()
 for(let n=0;n<10;n++){
  const page=await client.list(q);signal.throwIfAborted()
  for(const row of page.items){
   if(row.id===savedId||row.status!=='awaiting_review')continue
   try{const d=await client.detail(row.id);signal.throwIfAborted()
    if(d.status==='awaiting_review')return {kind:'found',detail:d,query:q.toString()}
   }catch(e){signal.throwIfAborted();if(!(e instanceof CaseError&&e.status===404))throw e}
  }
  if(!page.next_cursor)return {kind:'exhausted'}
  if(seen.has(page.next_cursor))throw new Error('Repeated queue cursor')
  seen.add(page.next_cursor);q.set('cursor',page.next_cursor)
 }
 return {kind:'paused',cursor:q.get('cursor')!}
}
