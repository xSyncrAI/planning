import {afterEach,describe,expect,it,vi} from 'vitest'
import examples from '../../contracts/releases/21.1.1/examples/history.json'
import {runHistoryReader,runBinding,type SelectedRun} from './runHistoryReads'
const org='01000000-0000-0000-0000-000000000001',caseId='01000000-0000-0000-0000-000000000002',request='01000000-0000-0000-0000-000000000004'
const base=`/api/v1/organizations/${org}/cases/${caseId}`
const fixture=(name:string)=>structuredClone(examples.find(x=>x.name===name)!.value) as unknown as Record<string,unknown>
const make=()=>runHistoryReader(org,caseId,new AbortController().signal,vi.fn(),vi.fn())
const respond=(value:unknown)=>vi.stubGlobal('fetch',vi.fn().mockResolvedValue(new Response(JSON.stringify(value))))
afterEach(()=>vi.unstubAllGlobals())
describe('pinned historical reads',()=>{
 it('reads recorded revision and run wire examples without replacing historical markers',async()=>{
  respond(fixture('historical revision discovery'));const r=await make().discovery('revisions');expect(r.items[0]).toMatchObject({revision:'1',current_input:false,membership_quality:'current'})
  respond(fixture('retained logical run'));const runs=await make().discovery('runs');expect(runs.items[0]).toMatchObject({processing:'completed',accepted:true,input_revision:'1'})
 })
 it.each(['not_produced','unsupported','invalid','available'])('retains %s availability',async availability=>{const f=fixture('retained logical run') as any;f.context.availability=availability;f.items[0].availability=availability;respond(f);expect((await make().discovery('runs')).context.availability).toBe(availability)})
 it.each(['recorded','unknown','not_accepted'])('retains %s acceptance proof',async proof=>{const f=fixture('retained logical run') as any;f.context.acceptance_applicability=proof;respond(f);expect((await make().discovery('runs')).context.acceptance_applicability).toBe(proof)})
 it.each(['https://evil.test/runs?cursor=x',base+'/runs/other?cursor=x',base+'/runs?cursor=x&cursor=y',base+'/runs?cursor=x&limit=101',base+'/runs?cursor=x#fragment'])('rejects unsafe continuation %s before fetch',async url=>{const f=vi.fn();vi.stubGlobal('fetch',f);await expect(make().discovery('runs',url)).rejects.toThrow();expect(f).not.toHaveBeenCalled()})
 it('rejects case/version drift across pages',async()=>{const f=fixture('retained logical run') as any;respond(f);const first=await make().discovery('runs');f.context.case_version='5';respond(f);await expect(make().discovery('runs',undefined,first.context)).rejects.toMatchObject({status:409})})
 it('does not publish a late response after disposal',async()=>{const c=new AbortController();vi.stubGlobal('fetch',vi.fn().mockImplementation(async()=>{c.abort();return new Response(JSON.stringify(fixture('retained logical run')))}));await expect(runHistoryReader(org,caseId,c.signal,vi.fn(),vi.fn()).discovery('runs')).rejects.toThrow()})
 it.each([401,403])('notifies access loss for %s',async status=>{const ended=vi.fn(),denied=vi.fn();vi.stubGlobal('fetch',vi.fn().mockResolvedValue(new Response('{}',{status})));await expect(runHistoryReader(org,caseId,new AbortController().signal,ended,denied).discovery('runs')).rejects.toMatchObject({status});expect(status===401?ended:denied).toHaveBeenCalledOnce()})
 it('keeps exact Unicode offsets and refuses cross-run fragments',async()=>{
  const f=fixture('retained logical run') as any,ctx=f.context,selected={context:ctx,run:f.items[0],urls:{},versions_url:null} as SelectedRun
  const url=base+'/runs/'+request+'/values/inputs/'+caseId+'?cursor=token'
  respond({context:ctx,text:'"😀',offset:0,next_offset:2,next_url:url+'&offset=2',encoding:'json'})
  expect(await make().fragment(selected,url,0)).toMatchObject({text:'"😀',next_offset:2})
  await expect(make().fragment(selected,url.replace(request,org),0)).rejects.toThrow()
  respond({context:{...ctx,request_id:org},text:'null',offset:0,next_offset:null,next_url:null,encoding:'json'});await expect(make().fragment(selected,url,0)).rejects.toThrow()
  expect(runBinding(ctx)).not.toBe(runBinding({...ctx,case_version:'5'}))
 })
})

it.each(['current','legacy_current','unknown'])('retains %s revision membership proof',async membership=>{const f=fixture('historical revision discovery') as any;f.items[0].membership_quality=membership;respond(f);expect((await make().discovery('revisions')).items[0]).toMatchObject({membership_quality:membership})})
it.each(['pending','running','failed','completed'])('retains %s run processing without invented findings',async processing=>{const f=fixture('retained logical run') as any;f.items[0].processing=processing;respond(f);expect((await make().discovery('runs')).items[0]).toMatchObject({processing})})
