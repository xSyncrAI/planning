import {afterEach,expect,it,vi} from 'vitest'
import {correctionWriter,fieldCommand,readCorrectionSources} from './correctionWrites'
import {org,id} from './fixtures.test-support'
const a='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',b='bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb'
const base=`/api/v1/organizations/${org}/cases/${id}`,context={input_revision:'3',case_version:'7',accepted_result_id:b,analysis_current:true}
const receipt={command_id:a,changed:true,input_revision:'4',case_version:'8',batch_context_generation:'9',correction_url:base+'/corrections/'+a,case_url:base}
const json=(v:unknown,status=200)=>new Response(JSON.stringify(v),{status})
function transport(path:string){if(path===base+'/history?limit=1')return json({context});if(path==='/api/v1/auth/csrf')return json({csrf_token:'x'.repeat(43)});if(path===base+'/corrections')return json(receipt);return json({},404)}
const command=()=>fieldCommand(context,'po_number',undefined,'PO-1045',a,'Verified against source.')
const writer=(c=command(),signal=new AbortController().signal,end=vi.fn())=>correctionWriter(org,id,context,c,signal,end)
afterEach(()=>{vi.unstubAllGlobals();vi.clearAllMocks()})
it('sends exact strings, stable line IDs, version and one citation without arithmetic',async()=>{
 const raw='9007199254740993.012345',reason='  Human rationale  '
 const c=fieldCommand(context,'unit_price',b,raw,a,reason),fetcher=vi.fn(async(path:string)=>transport(path));vi.stubGlobal('fetch',fetcher)
 expect(await writer(c).send()).toEqual(receipt)
 expect(fetcher.mock.calls.map(c=>c[0])).toEqual([base+'/history?limit=1','/api/v1/auth/csrf',base+'/corrections'])
 const init=vi.mocked(fetch).mock.calls[2][1]!
 expect(init).toMatchObject({method:'POST',credentials:'same-origin',cache:'no-store',redirect:'error',headers:{'Content-Type':'application/json','X-CSRF-Token':'x'.repeat(43)}})
 expect(JSON.parse(init.body as string)).toEqual({...c,expected_case_version:'7',rationale:reason,fields:[{field:'unit_price',line_id:b,replacement_raw:raw,citation_ids:[a]}],links:[]})
})
it('keeps null distinct from empty and validates bounded rationale/targets locally',()=>{
 expect(fieldCommand(context,'po_number',undefined,null,a,'Reason').fields[0].replacement_raw).toBeNull()
 for(const raw of ['', '  ', 'x'.repeat(4097), '\0'])expect(()=>fieldCommand(context,'po_number',undefined,raw,a,'Reason')).toThrow()
 expect(()=>fieldCommand(context,'quantity',undefined,'2',a,'Reason')).toThrow()
 expect(()=>fieldCommand(context,'po_number',b,'PO-2',a,'Reason')).toThrow()
 for(const rationale of ['', ' ', 'x'.repeat(4097)])expect(()=>fieldCommand(context,'po_number',undefined,'PO-2',a,rationale)).toThrow()
})
it.each(['input_revision','case_version','accepted_result_id','analysis_current'])('blocks %s drift before obtaining proof or dispatching',async key=>{
 const f=vi.fn(async()=>json({context:{...context,[key]:key==='analysis_current'?false:'different'}}));vi.stubGlobal('fetch',f)
 await expect(writer().send()).rejects.toMatchObject({status:409,uncertain:false});expect(f).toHaveBeenCalledTimes(1)
})
it('refuses malformed proof before sending the correction',async()=>{
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>path==='/api/v1/auth/csrf'?json({csrf_token:'CANARY'}):transport(path)))
 await expect(writer().send()).rejects.toMatchObject({uncertain:false});expect(fetch).toHaveBeenCalledTimes(2)
})
it('retries identical bytes with fresh proof after a possible commit, without the obsolete context guard',async()=>{
 let sends=0,proofs=0;const f=vi.fn(async(path:string)=>path===base+'/corrections'?++sends===1?Promise.reject(new TypeError('network CANARY')):json(receipt):path==='/api/v1/auth/csrf'?json({csrf_token:String(++proofs).repeat(43)}):transport(path));vi.stubGlobal('fetch',f)
 const c=command(),w=writer(c);await expect(w.send()).rejects.toMatchObject({uncertain:true})
 expect(sends).toBe(1);c.fields[0].replacement_raw='SHOULD NOT BE SENT';c.rationale='also changed'
 expect(await w.send(true)).toEqual(receipt)
 const requests=vi.mocked(fetch).mock.calls.filter(([p])=>p===base+'/corrections')
 expect(requests[0][1]?.body).toBe(requests[1][1]?.body)
 expect(JSON.parse(requests[1][1]?.body as string).fields[0].replacement_raw).toBe('PO-1045')
 expect(f.mock.calls.filter(([p])=>p.endsWith('/history?limit=1'))).toHaveLength(1)
 expect(proofs).toBe(2)
})
it('validates no-op receipts without advancing revisions',async()=>{
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>path===base+'/corrections'?json({...receipt,changed:false,input_revision:'3',case_version:'7'}):transport(path)))
 expect((await writer().send()).changed).toBe(false)
})
it.each(['command_id','case_url','correction_url','input_revision','case_version','changed','batch_context_generation'])('treats invalid %s in a success response as uncertain',async field=>{
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>path===base+'/corrections'?json({...receipt,[field]:field==='input_revision'?'3':field==='case_version'?'7':'INVALID'}):transport(path)))
 await expect(writer().send()).rejects.toMatchObject({uncertain:true})
})
it.each([401,403,404,409,422,503,408])('maps status %s safely and never retries automatically',async status=>{
 const end=vi.fn();vi.stubGlobal('fetch',vi.fn(async(path:string)=>path===base+'/corrections'?json({CANARY:'private error text'},status):transport(path)))
 await expect(writer(command(),new AbortController().signal,end).send()).rejects.toMatchObject({status,uncertain:status>=500||status===408})
 expect(end).toHaveBeenCalledTimes(status===401?1:0);expect(fetch).toHaveBeenCalledTimes(3)
})
it('treats malformed success JSON as unconfirmed and does not expose returned bodies',async()=>{
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>path===base+'/corrections'?new Response('CANARY',{status:200}):transport(path)))
 await expect(writer().send()).rejects.toMatchObject({uncertain:true});expect(fetch).toHaveBeenCalledTimes(3)
})
it('ignores a late unauthorized response after the correction scope ends',async()=>{
 let release!:(r:Response)=>void;const c=new AbortController(),end=vi.fn()
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>path===base+'/corrections'?new Promise<Response>(r=>{release=r}):transport(path)))
 const promise=writer(command(),c.signal,end).send();await vi.waitFor(()=>expect(release).toBeTypeOf('function'));c.abort();release(json({},401))
 await expect(promise).rejects.toMatchObject({name:'AbortError'});expect(end).not.toHaveBeenCalled()
})

it.each([base+'/history?limit=1','/api/v1/auth/csrf'])('keeps pre-dispatch network failure definite at %s',async target=>{
 const f=vi.fn(async(path:string)=>{if(path===target)throw new TypeError('network');return transport(path)})
 vi.stubGlobal('fetch',f)
 await expect(writer().send()).rejects.toMatchObject({status:0,uncertain:false})
 expect(f.mock.calls.some(([path])=>path===base+'/corrections')).toBe(false)
})

const sourceCell = {id:a,document_id:b,record_number:28,value:'10.0000',truncated:false}
const sourceResponse = {context,field:'unit_price',line_id:b,has_more:false,items:[sourceCell]}

it('accepts explicitly typed pending PDF references without inventing CSV rows',async()=>{
 const pdf={...sourceCell,record_number:null,location_kind:'pdf',page:1,purpose:'document_anchor'}
 vi.stubGlobal('fetch',vi.fn(async()=>json({...sourceResponse,items:[pdf]})))
 const result=await readCorrectionSources(org,id,context,'unit_price',b,new AbortController().signal,vi.fn())
 expect(result.items).toEqual([pdf])
})

it.each([
 {record_number:2}, {page:2}, {page:true}, {purpose:'field_value'}, {purpose:'unknown'},
])('rejects inconsistent PDF correction-reference metadata %j',async override=>{
 const pdf={...sourceCell,record_number:null,location_kind:'pdf',page:1,purpose:'prepared_region',...override}
 vi.stubGlobal('fetch',vi.fn(async()=>json({...sourceResponse,items:[pdf]})))
 await expect(readCorrectionSources(org,id,context,'unit_price',b,new AbortController().signal,vi.fn())).rejects.toBeInstanceOf(Error)
})

it.each([
 ['case version', {context:{...context,case_version:'8'}}, 409],
 ['analysis', {context:{...context,analysis_current:false}}, 409],
 ['field', {field:'quantity'}, 0],
 ['line', {line_id:a}, 0],
 ['duplicate citation IDs', {items:[sourceCell,{...sourceCell,record_number:29}]}, 0],
])('rejects a correction source response with mismatched %s', async (_reason, override, status) => {
 vi.stubGlobal('fetch',vi.fn(async () => json({...sourceResponse,...override})))
 await expect(readCorrectionSources(org,id,context,'unit_price',b,new AbortController().signal,vi.fn()))
  .rejects.toMatchObject({status})
})
