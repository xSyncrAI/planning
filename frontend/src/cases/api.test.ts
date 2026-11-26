import {expect,it,vi} from 'vitest'
import {createCaseClient,CaseError} from './api'
import {context,parseQuery} from './query'
import {org,id,row} from './fixtures.test-support'
const q=()=>new URLSearchParams('limit=25&q=INV_%25&status=awaiting_review&type=price&supplier_id=SUP-1&batch_id='+id)
it('composes scoped literal filters and validates/project pages without leaking extras',async()=>{
 const query=q();const next=new URLSearchParams(query);next.set('cursor','opaque')
 const fetcher=vi.fn(async(_path:RequestInfo|URL,_init?:RequestInit)=>new Response(JSON.stringify({total_count:'5',items:[{...row(),private:'excluded'}],next_cursor:'opaque',next_url:`/api/v1/organizations/${org}/cases?${next}`})))
 const c=createCaseClient(org,new AbortController().signal,vi.fn(),fetcher)
 const v=await c.list(query);expect(v.items[0].invoice_total).toBe('9007199254740993.012345');expect(v.items[0]).not.toHaveProperty('private');expect(fetcher.mock.calls[0][0]).toContain(query.toString())
 expect(fetcher.mock.calls[0][1]).toMatchObject({credentials:'same-origin',cache:'no-store'})
})
it.each([401,403,404,409,422,503])('preserves HTTP %s and invalidates only 401',async status=>{
 const unauthorized=vi.fn();const c=createCaseClient(org,new AbortController().signal,unauthorized,async()=>new Response('{}',{status}))
 await expect(c.list(q())).rejects.toMatchObject({status});expect(unauthorized).toHaveBeenCalledTimes(status===401?1:0)
})
it.each(['https://evil.example/path','//evil.example/path',`/api/v1/organizations/${id}/cases?limit=25&cursor=x`,`/api/v1/organizations/${org}/cases?limit=25&cursor=x&cursor=y`,`/api/v1/organizations/${org}/cases?limit=25&cursor=x#fragment`])('rejects hostile/mismatched continuations',async next_url=>{
 const c=createCaseClient(org,new AbortController().signal,vi.fn(),async()=>new Response(JSON.stringify({total_count:'5',items:[row()],next_cursor:'x',next_url})))
 await expect(c.list(q())).rejects.toBeInstanceOf(CaseError)
})
it.each([row({organization_id:id}),row({state:{processing:'invented'}}),row({invoice_total:123}),row({id:'bad'})])('rejects malformed and foreign rows',async item=>{
 const c=createCaseClient(org,new AbortController().signal,vi.fn(),async()=>new Response(JSON.stringify({total_count:'5',items:[item],next_cursor:null,next_url:null})))
 await expect(c.list(q())).rejects.toBeInstanceOf(CaseError)
})
it('validates minimal detail identity and accepted analysis',async()=>{
 const c=createCaseClient(org,new AbortController().signal,vi.fn(),async()=>new Response(JSON.stringify({...row(),accepted_analysis:null,lines:{private:'unused'}})))
 const d=await c.detail(id);expect(d.accepted_analysis).toBeNull();expect(d).not.toHaveProperty('lines')
 await expect(c.detail(org)).rejects.toBeInstanceOf(CaseError)
})
it('discards late success and failure after cancellation',async()=>{
 for(const status of [200,401]){
 const controller=new AbortController(),unauthorized=vi.fn();let resolve!:(r:Response)=>void
 const c=createCaseClient(org,controller.signal,unauthorized,()=>new Promise(r=>{resolve=r}))
 const pending=c.list(q());controller.abort();resolve(new Response('{}',{status}));await expect(pending).rejects.toMatchObject({name:'AbortError'});expect(unauthorized).not.toHaveBeenCalled()
 }
})
it('validates query bounds, duplicate fields and safe transient return context',()=>{
 for(const s of ['q='+encodeURIComponent('🙂'.repeat(201)),'status=bad','status=pending&status=stale','batch_id=bad','limit=101','cursor=x&evil=y'])expect(parseQuery(s).valid).toBe(false)
 expect(parseQuery('q='+encodeURIComponent('🙂'.repeat(200))).valid).toBe(true)
 const state={scope:'current',url:'/review?limit=25',starts:[''],row:id,top:100}
 expect(context(state,'current')).toEqual(state);expect(context(state,'other')).toBeNull()
 for(const url of ['https://evil.example','/review?limit=25#secret','/review?evil=x'])expect(context({...state,url},'current')).toBeNull()
})
it.each(['cohort=other','cohort=review_required&status=pending','cohort=review_required&cohort=review_required'])('rejects conflicting cohort query %s',q=>expect(parseQuery(q).valid).toBe(false))
it.each([null,12,'-1','1.5','01',''])('rejects malformed matching count %s',async total_count=>{
 const c=createCaseClient(org,new AbortController().signal,vi.fn(),async()=>new Response(JSON.stringify({total_count,items:[],next_cursor:null,next_url:null})))
 await expect(c.list(new URLSearchParams('limit=25'))).rejects.toBeInstanceOf(CaseError)
})
it('retains exact counts above numeric precision and cohort continuations',async()=>{
 const q=new URLSearchParams('cohort=review_required&limit=25')
 const c=createCaseClient(org,new AbortController().signal,vi.fn(),async()=>new Response(JSON.stringify({total_count:'9007199254740993',items:[row()],next_cursor:'next',next_url:`/api/v1/organizations/${org}/cases?cohort=review_required&limit=25&cursor=next`})))
 expect((await c.list(q)).total_count).toBe('9007199254740993')
})
