import {afterEach,expect,it,vi} from 'vitest'
import {findNextDecisionCase} from './decisionNext'
import {org,id,row} from './fixtures.test-support'
import {other,issue,detail} from './decisions.test-support'
const base=`/api/v1/organizations/${org}/cases`,json=(v:unknown,status=200)=>new Response(JSON.stringify(v),{status})
afterEach(()=>vi.unstubAllGlobals())
it('restarts stale cursors, preserves filters and server order, skips saved/waiting cases and confirms current candidates',async()=>{
 vi.stubGlobal('fetch',vi.fn(async(p:string)=>p===base+'/'+other?json({...detail,id:other,status:'awaiting_information'}):p===base+'/'+issue?json({...detail,id:issue}):json({items:[row({status:'awaiting_review'}),row({id:other,status:'awaiting_review'}),row({id:issue,status:'awaiting_review'})],total_count:'3',next_cursor:null,next_url:null})))
 const q='cohort=review_required&q=PO-1&type=price&batch_id='+id+'&limit=50&cursor=stale'
 const found=await findNextDecisionCase(org,id,q,new AbortController().signal,vi.fn())
 expect(found).toMatchObject({kind:'found',detail:{id:issue}})
 const first=String(vi.mocked(fetch).mock.calls[0][0]);expect(first).not.toContain('stale');expect(first).toContain('cohort=review_required');expect(first).toContain('type=price');expect(first).toContain('limit=50');expect(first).toContain('q=PO-1')
 expect(vi.mocked(fetch).mock.calls).toHaveLength(3)
})
it('pauses at ten pages and continues from the returned cursor without mutations',async()=>{
 let page=0
 vi.stubGlobal('fetch',vi.fn(async(p:string)=>{page++;const q=new URLSearchParams(p.split('?')[1]);q.set('cursor','page'+page);return json({items:[row({status:'awaiting_information'})],total_count:'20',next_cursor:'page'+page,next_url:base+'?'+q})}))
 const result=await findNextDecisionCase(org,id,'status=awaiting_information&limit=25',new AbortController().signal,vi.fn())
 expect(result).toEqual({kind:'paused',cursor:'page10'});expect(fetch).toHaveBeenCalledTimes(10)
 vi.mocked(fetch).mockImplementation(async()=>json({items:[],total_count:'0',next_cursor:null,next_url:null}))
 await expect(findNextDecisionCase(org,id,'status=awaiting_information&limit=25',new AbortController().signal,vi.fn(),'page10')).resolves.toEqual({kind:'exhausted'})
 expect(String(vi.mocked(fetch).mock.calls[10][0])).toContain('cursor=page10')
 expect(vi.mocked(fetch).mock.calls.every(([,o])=>!o?.method||o.method==='GET')).toBe(true)
})
it('keeps outage and cursor drift distinct from successful exhaustion and fences aborted discovery',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>json({},409)))
 await expect(findNextDecisionCase(org,id,'limit=25',new AbortController().signal,vi.fn())).rejects.toMatchObject({status:409})
 const c=new AbortController();c.abort();await expect(findNextDecisionCase(org,id,'limit=25',c.signal,vi.fn())).rejects.toThrow()
})
