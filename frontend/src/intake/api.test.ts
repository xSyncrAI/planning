import { describe,it,expect,vi } from 'vitest'
import { createIntakeClient,IntakeError,selectable,validInspection } from './api'
import { safeReturnTarget } from '../session/context'
const org='20000000-0000-4000-8000-000000000001', batch='30000000-0000-4000-8000-000000000001', doc='40000000-0000-4000-8000-000000000001'
const json=(value:unknown,status=200)=>new Response(JSON.stringify(value),{status})
function setup(fetcher=vi.fn()) { const controller=new AbortController(),ended=vi.fn();return {client:createIntakeClient(org,controller.signal,ended,fetcher),controller,ended,fetcher} }
describe('authorized intake transport',()=>{
  it('rejects malformed and foreign collection records',async()=>{
    for(const items of [[{id:batch}], [{id:batch,organization_id:doc,name:'foreign',state:'staging',created_at:new Date().toISOString()}]]){
      const {client}=setup(vi.fn().mockResolvedValue(json({items,next_cursor:null})))
      await expect(client.batches()).rejects.toBeInstanceOf(IntakeError)
    }
  })
  it('clears shared context on 401, and never replays a forbidden mutation',async()=>{
    const fetcher=vi.fn().mockResolvedValue(json({error:{code:'unauthenticated'}},401));const {client,ended}=setup(fetcher)
    await expect(client.batches()).rejects.toMatchObject({status:401});expect(ended).toHaveBeenCalledOnce()
    fetcher.mockReset().mockResolvedValueOnce(json({csrf_token:'a'.repeat(43)})).mockResolvedValueOnce(json({error:{code:'forbidden'}},403))
    await expect(client.create('Synthetic')).rejects.toMatchObject({status:403});expect(fetcher).toHaveBeenCalledTimes(2)
  })
  it('discards a late read after organization scope disposal',async()=>{
    let resolve!:(v:Response)=>void
    const {client,controller}=setup(vi.fn(()=>new Promise<Response>(r=>{resolve=r})))
    const pending=client.batches();controller.abort();resolve(json({items:[],next_cursor:null}))
    await expect(pending).rejects.toMatchObject({name:'AbortError'})
  })
  it('preserves explicit finalization sets and key on retries',async()=>{
    const fetcher=vi.fn().mockImplementation((path:string)=>Promise.resolve(path.endsWith('/csrf')?json({csrf_token:'a'.repeat(43)}):json({error:{code:'dependency_unavailable'}},503)))
    const {client}=setup(fetcher)
    for(let i=0;i<2;i++)await expect(client.finalize(batch,'same-key',[doc],[])).rejects.toMatchObject({status:503})
    const writes=fetcher.mock.calls.filter(([p])=>String(p).endsWith('/finalize'))
    expect(writes.map(c=>c[1].headers['Idempotency-Key'])).toEqual(['same-key','same-key'])
    expect(writes.map(c=>c[1].body)).toEqual([JSON.stringify({included_document_ids:[doc],excluded_document_ids:[]}),JSON.stringify({included_document_ids:[doc],excluded_document_ids:[]})])
  })
  it('rejects active content, error bodies and mismatched lengths',async()=>{
    for(const response of [new Response('<script>x</script>',{headers:{'Content-Type':'text/html','Content-Length':'18','Content-Disposition':'inline; filename="x.html"'}}),json({error:{code:'evidence_unavailable'}},409),new Response('12345',{headers:{'Content-Type':'text/plain','Content-Length':'4','Content-Disposition':'inline; filename="x.txt"'}})]){
      const {client}=setup(vi.fn().mockResolvedValue(response));await expect(client.content(doc)).rejects.toBeInstanceOf(IntakeError)
    }
  })
  it('keeps EML markup inert in a plain text blob',async()=>{
    const text='Subject: Synthetic\r\n\r\n<script>never execute</script>'
    const {client}=setup(vi.fn().mockResolvedValue(new Response(text,{headers:{'Content-Type':'text/plain; charset=utf-8','Content-Length':String(new TextEncoder().encode(text).length),'Content-Disposition':'inline; filename="mail.eml"'}})))
    const result=await client.content(doc);expect(result.type).toBe('text/plain');expect(await result.blob.text()).toBe(text)
  })
})
describe('selection and guarded URLs',()=>{
  it('bounds count, extensions and decimal bytes',()=>{
    expect(selectable([])).not.toBe('');expect(selectable([new File(['x'],'x.html')])).not.toBe('')
    expect(selectable([new File([new Uint8Array(10_000_001)],'x.pdf')])).not.toBe('')
    expect(selectable([new File(['x'],'notes.txt')])).toBe('')
  })
  it('rejects malformed inspection state',()=>expect(validInspection({id:batch,organization_id:org,name:'x',state:'ready',finalization:null,intakes:[{}]})).toBe(false))
  it('allows only scoped detail/filter return shapes',()=>{
    expect(safeReturnTarget(`/batches/${batch}`)).toBe(`/batches/${batch}`)
    expect(safeReturnTarget(`/evidence?batch_id=${batch}`)).toBe(`/evidence?batch_id=${batch}`)
    for(const v of [`/batches/${batch}?token=x`,`/evidence?batch_id=${batch}&token=x`,'//evil.test'])expect(safeReturnTarget(v)).toBe('/overview')
  })
})

it('retries the identical ordered upload with its original key and real progress callbacks',async()=>{
  const requests: { headers:Record<string,string>; form:FormData; xhr:XMLHttpRequest }[]=[]
  class Transport {
    headers:Record<string,string>={};status=201;responseText=JSON.stringify({occurrence_id:batch,document_ids:[doc,org]});upload:{onprogress?: (e:unknown)=>void}={}
    onload?:()=>void;onerror?:()=>void;onabort?:()=>void
    open(){} setRequestHeader(k:string,v:string){this.headers[k]=v}
    send(form:FormData){requests.push({headers:this.headers,form,xhr:this as unknown as XMLHttpRequest});queueMicrotask(()=>{this.upload.onprogress?.({lengthComputable:true,loaded:3,total:4});if(requests.length===1)this.onerror?.();else this.onload?.()})}
    abort(){this.onabort?.()}
  }
  vi.stubGlobal('XMLHttpRequest',Transport)
  try {
    const {client}=setup(vi.fn().mockImplementation(async()=>json({csrf_token:'a'.repeat(43)})))
    const files=[new File(['first'],'same.txt'),new File(['second'],'same.txt')],progress=vi.fn()
    await expect(client.upload(batch,'retained-key',files,progress,new AbortController().signal)).rejects.toMatchObject({status:0})
    await client.upload(batch,'retained-key',files,progress,new AbortController().signal)
    expect(requests.map(r=>r.headers['Idempotency-Key'])).toEqual(['retained-key','retained-key'])
    for(const r of requests)expect(await Promise.all(r.form.getAll('files').map(f=>(f as File).text()))).toEqual(['first','second'])
    expect(progress).toHaveBeenCalledWith(75)
  }finally{vi.unstubAllGlobals()}
})
