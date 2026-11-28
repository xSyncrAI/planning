import {expect,it,vi} from 'vitest'
import {source} from './fixtures.test-support'
import {client,published,runs,type Published} from './api'
const org=source.organization_id,run=source.run_id
export function fixture():Published{return {availability:'available',published_at:'2026-11-28T01:00:00Z',report:structuredClone(source) as Published['report']}}
it('preserves measured zero, unmeasured and undefined and rejects scope/ratio/private fields',()=>{
 const value=fixture();expect(published(value,org,run).report.aggregate.metrics[0].value).toBe('0')
 expect(()=>published(value,'foreign',run)).toThrow()
 value.report.aggregate.metrics[0].value='1';expect(()=>published(value,org,run)).toThrow()
 const extra=fixture();Object.assign(extra.report.aggregate,{labels:[]});expect(()=>published(extra,org,run)).toThrow()
 const counts=fixture();counts.report.aggregate.samples[0].completed=99;expect(()=>published(counts,org,run)).toThrow()
})
it('rejects malformed lists and duplicate identities',()=>{
 const item={run_id:run,dataset_version:'dev-v1',cohort:'development',executed_at:source.executed_at,published_at:source.executed_at}
 expect(runs({organization_id:org,items:[item],next_cursor:null,default_run_id:null},org).items).toHaveLength(1)
 expect(()=>runs({organization_id:org,items:[item,item],next_cursor:null,default_run_id:null},org)).toThrow()
})
it('uses bounded no-store reads and ends expired sessions',async()=>{
 const end=vi.fn(),fetcher=vi.fn(async(_path:RequestInfo | URL,_init?:RequestInit)=>new Response(JSON.stringify(fixture())))
 await client(org,new AbortController().signal,end,fetcher).detail(run)
 expect(fetcher.mock.calls[0][1]).toMatchObject({cache:'no-store',credentials:'same-origin'})
 await expect(client(org,new AbortController().signal,end,async()=>new Response('',{status:401})).detail(run)).rejects.toMatchObject({status:401});expect(end).toHaveBeenCalledOnce()
 await expect(client(org,new AbortController().signal,end,async()=>new Response(' '.repeat(1048577))).detail(run)).rejects.toThrow()
})
it('ignores a response after cancellation even if transport completes',async()=>{
 const abort=new AbortController();let release!:(r:Response)=>void
 const pending=client(org,abort.signal,vi.fn(),()=>new Promise(r=>{release=r})).detail(run)
 abort.abort();release(new Response(JSON.stringify(fixture())));await expect(pending).rejects.toThrow()
})
