import {describe,it,expect,vi} from 'vitest'
import examples from '../../contracts/releases/9.2.1/examples/summary.json'
import {org,id,row} from '../cases/fixtures.test-support'
import {summaryFixture,populatedSummary} from './fixtures.test-support'
import {createSummaryClient,validateSummary,exactMoney,reviewCandidate,queueUrl,reviewStatuses} from './api'
import {parseQuery} from '../cases/query'
import {types,statuses} from '../cases/api'
describe('summary consumer',()=>{
 it('accepts pinned organization examples and projects private extras away',()=>{
  for(const e of examples.filter(e=>e.component==='Summary'&&e.value.scope?.batch_id===null))expect(validateSummary(e.value,e.value.scope!.organization_id).scope.batch_id).toBeNull()
  expect(validateSummary({...summaryFixture(),secret:'private'},org)).not.toHaveProperty('secret')
 })
 it.each([
  (v:any)=>v.scope.organization_id='foreign',(v:any)=>v.scope.batch_id=org,(v:any)=>v.scope.observed_at='bad',
  (v:any)=>v.cases.processing.completed='1',(v:any)=>v.review_required.count='1',
  (v:any)=>v.attention.items[0].filters[0].status='pending',(v:any)=>v.attention.items[0].filters[0].batch_id=org,
  (v:any)=>v.attention.items[0].filters[1]=v.attention.items[0].filters[0],
  (v:any)=>v.attention.items[0].count='1',(v:any)=>v.amount_under_review.included_case_count='1',
 ])('rejects inconsistent or foreign data',mutate=>{const v=summaryFixture();mutate(v);expect(()=>validateSummary(v,org)).toThrow()})
 it('retains exact large counts and signed decimals with overlapping missingness',()=>{
  const v=summaryFixture(),n='9007199254740993';v.cases.total=n;v.review_required.denominator=n
  for(const [g,k] of [['processing','completed'],['freshness','current'],['outcomes','auto_cleared']]){for(const key in v.cases[g])v.cases[g][key]='0';v.cases[g].denominator=n;v.cases[g][k]=n}
  expect(validateSummary(v,org).cases.processing.completed).toBe(n)
  const p=validateSummary(populatedSummary(),org);expect(exactMoney(p.amount_under_review.currencies[0].amount,'USD')).toBe('-9007199254740993.012345 USD')
 })
 it.each([401,403,503])('handles %s safely',async status=>{const end=vi.fn(),fetcher=vi.fn().mockResolvedValue(new Response('{}',{status}));await expect(createSummaryClient(org,new AbortController().signal,end,fetcher).read()).rejects.toMatchObject({status});expect(end).toHaveBeenCalledTimes(status===401?1:0)})
 it('uses read-only noncacheable requests and rejects malformed/oversize bodies',async()=>{
  for(const body of ['{','x'.repeat(1048577)]){await expect(createSummaryClient(org,new AbortController().signal,vi.fn(),vi.fn().mockResolvedValue(new Response(body))).read()).rejects.toThrow()}
  const f=vi.fn().mockResolvedValue(new Response(JSON.stringify(summaryFixture())));await createSummaryClient(org,new AbortController().signal,vi.fn(),f).read();expect(f.mock.calls[0][1]).toMatchObject({cache:'no-store',credentials:'same-origin'})
 })
 it('does not restore a response after abort',async()=>{const c=new AbortController();const f=vi.fn().mockImplementation(async()=>{c.abort();return new Response(JSON.stringify(summaryFixture()))});await expect(createSummaryClient(org,c.signal,vi.fn(),f).read()).rejects.toThrow()})
 it('builds supported single-status URLs',()=>{for(const s of statuses)for(const t of [undefined,...types]){const url=queueUrl(s,t);expect(parseQuery(url.slice(8)).valid).toBe(true);expect(new URLSearchParams(url.slice(8)).getAll('status')).toEqual([s])}})
})
describe('bounded candidate discovery',()=>{
 it('uses first server item and never follows continuation',async()=>{const f=vi.fn().mockResolvedValue(new Response(JSON.stringify({total_count:'5',items:[row({status:'awaiting_review'})],next_cursor:null,next_url:null})));expect((await reviewCandidate(org,new AbortController().signal,vi.fn(),f))?.invoice_number).toBe('INV-1');expect(f).toHaveBeenCalledTimes(1)})
 it('falls back only after empty success',async()=>{const f=vi.fn().mockResolvedValueOnce(new Response(JSON.stringify({total_count:'5',items:[],next_cursor:null,next_url:null}))).mockResolvedValueOnce(new Response(JSON.stringify({total_count:'5',items:[row({status:'awaiting_information'})],next_cursor:null,next_url:null})));expect((await reviewCandidate(org,new AbortController().signal,vi.fn(),f))?.status).toBe('awaiting_information');expect(f.mock.calls.map(c=>new URL(c[0],'http://local').searchParams.get('status'))).toEqual([...reviewStatuses])})
 it('distinguishes both empty from failure without fallback',async()=>{const f=vi.fn().mockImplementation(()=>Promise.resolve(new Response(JSON.stringify({total_count:'5',items:[],next_cursor:null,next_url:null}))));expect(await reviewCandidate(org,new AbortController().signal,vi.fn(),f)).toBeNull();expect(f).toHaveBeenCalledTimes(2);const bad=vi.fn().mockResolvedValue(new Response('{}',{status:503}));await expect(reviewCandidate(org,new AbortController().signal,vi.fn(),bad)).rejects.toThrow();expect(bad).toHaveBeenCalledTimes(1)})
})
it('validates optional batch scope and matching attention descriptors',()=>{
 const v=populatedSummary();v.scope.batch_id=id
 for(const item of v.attention.items)for(const f of item.filters)f.batch_id=id
 expect(validateSummary(v,org,id).scope.batch_id).toBe(id)
 expect(()=>validateSummary(v,org)).toThrow()
 v.attention.items[0].filters[0].batch_id=null
 expect(()=>validateSummary(v,org,id)).toThrow()
})
