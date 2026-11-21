import {StrictMode} from 'react'
import {afterEach,expect,it,vi} from 'vitest'
import {act,render,screen,within} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {MemoryRouter} from 'react-router'
import {CaseHistory} from './CaseHistory'
import {historyReader} from './historyReads'
import {App} from '../app/App'
import {createSessionRuntime} from '../session/runtime'
import {org,id,row} from './fixtures.test-support'

const a='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',b='bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',c='cccccccc-cccc-4ccc-8ccc-cccccccccccc'
const base=`/api/v1/organizations/${org}/cases/${id}`,command=base+'/corrections/'+a
const context={input_revision:'3',case_version:'7',accepted_result_id:b,analysis_current:false}
const receipt={command_id:a,changed:true,input_revision:'2',case_version:'5',batch_context_generation:'4',correction_url:command,case_url:base}
const summary={id:a,created_at:'2026-11-20T00:00:00Z',actor_id:id,changed:true,base_revision_id:b,revision_id:c,receipt}
const operation={id:b,ordinal:1,target:'unit_price',before_value:'9007199254740993.012345',after_value:'105.0000',replacement_raw:'105.0000',citation_ids:[c],provenance_ids:[b]}
const page=(items:unknown[],extra={})=>({items,next_cursor:null,next_url:null,...extra})
const event={id:a,created_at:'2026-11-20T00:00:00Z',event_type:'case_created',actor_id:id,request_id:null,decision_id:null,decision_kind:null,rationale_url:null}
const detail={...summary,authority_reference:'owner membership at correction',rationale_url:command+'/rationale',operations:page([],{next_url:command+'/operations'})}
const rationale={text:'Verified against the original invoice.',offset:0,encoding:'text',next_offset:null,next_url:null}
const props={org,caseId:id,actorId:id,context,unauthorized:vi.fn(),onRefresh:vi.fn()}
const response=(body:unknown,status=200)=>new Response(JSON.stringify(body),{status})
function transport(path:string){
 if(path===base+'/history')return response({...page([event]),context})
 if(path===base+'/history?limit=1')return response({...page([]),context})
 if(path===base+'/corrections')return response(page([summary]))
 if(path===command)return response(detail)
 if(path===command+'/operations')return response(page([operation]))
 if(path===command+'/rationale')return response(rationale)
 return response({},404)
}
function reader(end=vi.fn(),signal=new AbortController().signal){return historyReader(org,id,context,signal,end)}
function open(){vi.stubGlobal('fetch',vi.fn(async(path:string)=>transport(path)));return render(<StrictMode><CaseHistory {...props}/></StrictMode>)}
afterEach(()=>{vi.unstubAllGlobals();vi.clearAllMocks()})

it('loads actual history with only scoped credentialed GETs and whitelists event metadata',async()=>{
 const fetcher=vi.fn(async()=>response({...page([{...event,private_metadata:'CANARY'}]),context}));vi.stubGlobal('fetch',fetcher)
 expect((await reader().activity()).items).toEqual([Object.fromEntries(Object.entries(event).filter(([k])=>k!=='rationale_url'))])
 expect(fetcher).toHaveBeenCalledWith(base+'/history',expect.objectContaining({credentials:'same-origin',cache:'no-store'}))
 expect(vi.mocked(fetch).mock.calls[0][1]).not.toHaveProperty('method')
})
it.each(['input_revision','case_version','accepted_result_id','analysis_current'])('refuses history %s drift',async key=>{
 vi.stubGlobal('fetch',vi.fn(async()=>response({...page([event]),context:{...context,[key]:key==='analysis_current'?true:'changed'}})))
 await expect(reader().activity()).rejects.toMatchObject({status:409})
})
it.each(['before','after'])('fences correction pages %s reading a context-free collection',async stage=>{
 let guards=0
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>path.includes('/history')?response({...page([]),context:++guards===(stage==='before'?1:2)?{...context,case_version:'8'}:context}):transport(path)))
 await expect(reader().corrections()).rejects.toMatchObject({status:409})
})
it.each(['https://elsewhere.test/history',base+'/corrections?cursor=x',`/api/v1/organizations/${a}/cases/${id}/history?cursor=x`,base+'/history?cursor=x&cursor=y',base+'/history?cursor=x#secret'])('rejects foreign/malformed activity continuation without a request: %s',async url=>{
 const fetcher=vi.fn();vi.stubGlobal('fetch',fetcher)
 await expect(reader().activity(url)).rejects.toThrow();expect(fetcher).not.toHaveBeenCalled()
})
it('binds correction and operation continuations to their exact collection before dispatch',async()=>{
 const fetcher=vi.fn();vi.stubGlobal('fetch',fetcher)
 await expect(reader().corrections(base+'/history?cursor=x')).rejects.toThrow()
 await expect(reader().operations(a,base+'/corrections/'+b+'/operations?cursor=x')).rejects.toThrow()
 expect(fetcher).not.toHaveBeenCalled()
})
it('opens immutable correction metadata, exact values and rationale within one context fence',async()=>{
 const fetcher=vi.fn(async(path:string)=>transport(path));vi.stubGlobal('fetch',fetcher)
 const r=reader();const item=(await r.corrections()).items[0];fetcher.mockClear()
 const result=await r.detail(item)
 expect(result.operations.items[0].before_value).toBe('9007199254740993.012345')
 expect(result.rationale).toBe(rationale.text)
 expect(fetcher.mock.calls.map(x=>x[0])).toEqual([base+'/history?limit=1',command,command+'/operations',command+'/rationale',base+'/history?limit=1'])
})
it.each(['actor_id','revision_id','id','rationale_url'])('rejects a correction detail with contradictory %s',async field=>{
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>path===command?response({...detail,[field]:field==='rationale_url'?'https://elsewhere.test':b}):transport(path)))
 await expect(reader().detail(summary)).rejects.toThrow()
})
it('rejects a receipt bound to another command or case and duplicate records',async()=>{
 const fetcher=vi.fn(async(path:string)=>path===base+'/corrections'?response(page([{...summary,receipt:{...receipt,case_url:base+'/other'}}])):transport(path));vi.stubGlobal('fetch',fetcher)
 await expect(reader().corrections()).rejects.toThrow()
 fetcher.mockImplementation(async(path:string)=>path===base+'/corrections'?response(page([summary,summary])):transport(path));await expect(reader().corrections()).rejects.toThrow()
})
it.each([401,403,404,409,503])('preserves status %s without rendering error-body data',async status=>{
 const end=vi.fn();vi.stubGlobal('fetch',vi.fn(async()=>response({CANARY:'private body'},status)))
 await expect(reader(end).activity()).rejects.toMatchObject({status})
 expect(end).toHaveBeenCalledTimes(status===401?1:0)
})
it('rejects a non-text or unexpectedly continued correction rationale',async()=>{
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>path===command+'/rationale'?response({...rationale,encoding:'json'}):transport(path)))
 await expect(reader().detail(summary)).rejects.toThrow()
})
it('refuses unsafe numeric values without rounding and retains link state through a whitelist',async()=>{
 const fetcher=vi.fn(async(path:string)=>path===command+'/operations'?response(page([{...operation,before_value:9007199254740992}])):transport(path));vi.stubGlobal('fetch',fetcher)
 await expect(reader().detail(summary)).rejects.toThrow()
 const link={id:b,line_id:null,state:'candidate',method:'correction',supplier_version_id:null,po_version_id:c,po_line_version_id:null,receipt_version_id:null,email_version_id:null}
 fetcher.mockImplementation(async(path:string)=>path===command+'/operations'?response(page([{...operation,target:'links',after_value:{...link,secret:'CANARY'}}])):transport(path))
 expect((await reader().detail(summary)).operations.items[0].after_value).toEqual(link)
})
it('rejects drift after correction details and after an operation-page read',async()=>{
 let guards=0;vi.stubGlobal('fetch',vi.fn(async(path:string)=>path.includes('/history')?response({...page([]),context:++guards===2?{...context,case_version:'8'}:context}):transport(path)))
 await expect(reader().detail(summary)).rejects.toMatchObject({status:409})
 guards=0;await expect(reader().operations(a)).rejects.toMatchObject({status:409})
})
it('ignores a late unauthorized response from an ended history scope',async()=>{
 let release!:(r:Response)=>void
 const controller=new AbortController(),end=vi.fn();vi.stubGlobal('fetch',vi.fn(()=>new Promise<Response>(r=>{release=r})))
 const pending=reader(end,controller.signal).activity();controller.abort();release(response({},401))
 await expect(pending).rejects.toMatchObject({name:'AbortError'});expect(end).not.toHaveBeenCalled()
})

it('does not fetch until explicitly selected, supports StrictMode and shows recorded actors honestly',async()=>{
 open();expect(fetch).not.toHaveBeenCalled()
 await userEvent.click(screen.getByRole('tab',{name:'Activity'}))
 expect(await screen.findByRole('article',{name:'Case created'})).toBeVisible()
 expect(screen.getByText('Recorded by: Your account')).toBeVisible()
 expect(screen.queryByRole('button',{name:/approve|resolve|rerun/i})).not.toBeInTheDocument()
 expect(vi.mocked(fetch).mock.calls).toHaveLength(1)
})
it('opens both history views using the tablist keyboard controls',async()=>{
 open();screen.getByRole('tab',{name:'Activity'}).focus();await userEvent.keyboard('{Enter}')
 expect(await screen.findByRole('article',{name:'Case created'})).toBeVisible()
 screen.getByRole('tab',{name:'Activity'}).focus();await userEvent.keyboard('{ArrowRight}{Enter}')
 expect(await screen.findByRole('article',{name:'Recorded correction'})).toBeVisible()
 expect(screen.getByRole('tab',{name:'Corrections'})).toHaveAttribute('aria-selected','true')
})
it('shows historical before/after strings and rationale as text without inventing currency or current quotes',async()=>{
 open();await userEvent.click(screen.getByRole('tab',{name:'Corrections'}))
 await userEvent.click(await screen.findByRole('button',{name:'View correction details'}))
 expect(await screen.findByText(rationale.text)).toBeVisible()
 expect(screen.getByRole('cell',{name:'9007199254740993.012345'})).toBeVisible()
 expect(screen.getByRole('cell',{name:'105.0000'})).toBeVisible()
 expect(screen.queryByText('105.0000 USD')).not.toBeInTheDocument()
 expect(screen.queryByRole('button',{name:'Show quoted value'})).not.toBeInTheDocument()
 expect(screen.getByRole('heading',{name:'Correction details'})).toHaveFocus()
 await userEvent.click(screen.getByRole('button',{name:'Close correction details'}));expect(screen.queryByText(rationale.text)).not.toBeInTheDocument()
})
it('renders null, empty and zero distinctly and escapes rationale canaries',async()=>{
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>path===command+'/rationale'?response({...rationale,text:'<img src=x onerror=alert(1)>'}):path===command+'/operations'?response(page([{...operation,before_value:null,after_value:''},{...operation,id:c,ordinal:2,target:'line_number',before_value:1,after_value:0}])):transport(path)))
 render(<CaseHistory {...props}/>);await userEvent.click(screen.getByRole('tab',{name:'Corrections'}));await userEvent.click(await screen.findByRole('button',{name:'View correction details'}))
 expect(await screen.findByText('<img src=x onerror=alert(1)>')).toBeVisible();expect(screen.queryByRole('img')).not.toBeInTheDocument()
 expect(screen.getByRole('cell',{name:'No value (missing)'})).toBeVisible();expect(screen.getByRole('cell',{name:'(Empty value)'})).toBeVisible();expect(screen.getByRole('cell',{name:'0'})).toBeVisible()
})
it('shows no-op receipts separately from changed revisions and empty history without fabricated events',async()=>{
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>path===base+'/corrections'?response(page([{...summary,changed:false,revision_id:b,receipt:{...receipt,changed:false}}])):path===base+'/history'?response({...page([]),context}):transport(path)))
 render(<CaseHistory {...props}/>);await userEvent.click(screen.getByRole('tab',{name:'Corrections'}))
 expect(await screen.findByText('No input change')).toBeVisible()
 await userEvent.click(screen.getByRole('tab',{name:'Activity'}));expect(await screen.findByText('No activity records on this page.')).toBeVisible();expect(screen.queryByText('No input change')).not.toBeInTheDocument()
})
it('pages history forward and backward with a scoped heading focus destination',async()=>{
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>response({...page([{...event,event_type:path.includes('cursor')?'analysis_accepted':'case_created'}],path.includes('cursor')?{}:{next_cursor:'next',next_url:base+'/history?cursor=next'}),context})))
 render(<CaseHistory {...props}/>);await userEvent.click(screen.getByRole('tab',{name:'Activity'}))
 await userEvent.click(await screen.findByRole('button',{name:'More history'}));expect(await screen.findByRole('article',{name:'Analysis accepted'})).toBeVisible();expect(screen.getByRole('heading',{name:'Case activity'})).toHaveFocus()
 await userEvent.click(screen.getByRole('button',{name:'Previous history page'}));expect(await screen.findByRole('article',{name:'Case created'})).toBeVisible();expect(screen.queryByRole('button',{name:'Previous history page'})).not.toBeInTheDocument()
})
it('pages correction operations without losing the reason or inferring current values',async()=>{
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>path===command+'/operations'?response(page([operation],{next_cursor:'next',next_url:command+'/operations?cursor=next'})):path.includes('/operations?')?response(page([{...operation,id:c,target:'po_number',before_value:null,after_value:'PO-1045'}])):transport(path)))
 render(<CaseHistory {...props}/>);await userEvent.click(screen.getByRole('tab',{name:'Corrections'}));await userEvent.click(await screen.findByRole('button',{name:'View correction details'}))
 await userEvent.click(await screen.findByRole('button',{name:'More changes'}));expect(await screen.findByRole('cell',{name:'PO-1045'})).toBeVisible();expect(screen.getByText(rationale.text)).toBeVisible();expect(screen.getByRole('heading',{name:'Changes in this correction'})).toHaveFocus()
 await userEvent.click(screen.getByRole('button',{name:'Previous change page'}));expect(await screen.findByRole('cell',{name:'105.0000'})).toBeVisible()
})
it('clears loaded history after detail denial and offers a focused safe refresh',async()=>{
 const refresh=vi.fn();const fetcher=vi.fn(async(path:string)=>transport(path));vi.stubGlobal('fetch',fetcher)
 render(<CaseHistory {...props} onRefresh={refresh}/>);await userEvent.click(screen.getByRole('tab',{name:'Corrections'}));await screen.findByText('Values changed')
 fetcher.mockImplementation(async()=>response({},403));await userEvent.click(screen.getByRole('button',{name:'View correction details'}))
 expect(await screen.findByRole('alert')).toHaveTextContent('Access to this case history is no longer available')
 expect(screen.queryByText('Values changed')).not.toBeInTheDocument();expect(screen.getByRole('heading',{name:'History unavailable'})).toHaveFocus()
 await userEvent.click(screen.getByRole('button',{name:'Refresh case'}));expect(refresh).toHaveBeenCalledOnce()
})
it('keeps a deliberate focus move during a pending history page request',async()=>{
 let release!:(r:Response)=>void
 vi.stubGlobal('fetch',vi.fn((path:string)=>path.includes('cursor')?new Promise<Response>(r=>{release=r}):Promise.resolve(response({...page([event],{next_cursor:'next',next_url:base+'/history?cursor=next'}),context}))))
 render(<><CaseHistory {...props}/><button>Elsewhere</button></>);await userEvent.click(screen.getByRole('tab',{name:'Activity'}));await userEvent.click(await screen.findByRole('button',{name:'More history'}))
 await userEvent.tab();expect(screen.getByRole('button',{name:'Elsewhere'})).toHaveFocus()
 await act(async()=>release(response({...page([event]),context})));expect(await screen.findByRole('article',{name:'Case created'})).toBeVisible();expect(screen.getByRole('button',{name:'Elsewhere'})).toHaveFocus()
})
it('discards loaded history and pending old responses on case or revision replacement',async()=>{
 let release!:(r:Response)=>void
 const fetcher=vi.fn(async(path:string)=>transport(path));vi.stubGlobal('fetch',fetcher)
 const view=render(<CaseHistory {...props}/>);await userEvent.click(screen.getByRole('tab',{name:'Activity'}));await screen.findByText('Recorded by: Your account')
 fetcher.mockImplementation(()=>new Promise<Response>(r=>{release=r}));await userEvent.click(screen.getByRole('tab',{name:'Corrections'}))
 view.rerender(<CaseHistory {...props} caseId={b} context={{...context,case_version:'8'}}/>);expect(screen.queryByText('Recorded by: Your account')).not.toBeInTheDocument()
 await act(async()=>release(response({...page([event]),context})));expect(screen.queryByRole('article')).not.toBeInTheDocument()
})
it('wires the real case route into a context-bound read-only history panel',async()=>{
 const actorId='dddddddd-dddd-4ddd-8ddd-dddddddddddd'
 const profile={user:{id:actorId,display_name:'Synthetic Reader',email:'reader@example.test'},expires_at:'2099-01-01T00:00:00Z',memberships:[{organization_id:org,organization_name:'Org',role:'viewer'}]}
 vi.stubGlobal('matchMedia',vi.fn((query:string)=>({matches:query.includes('min-width'),media:query,addEventListener:vi.fn(),removeEventListener:vi.fn()})));vi.stubGlobal('scrollTo',vi.fn())
 const fetcher=vi.fn(async(path:string)=>{
  if(path.endsWith('/auth/me'))return response(profile)
  if(path===base)return response(row({batch_id:c,input_revision:'3',version:'7',accepted_analysis:{id:b,current:false}}))
  if(path===base+'/lines')return response({...page([]),context})
  if(path===base+'/explanation')return response({organization_id:org,case_id:id,analysis_id:b,current:false,items:[],next_url:null})
  if(path===base+'/history')return response({...page([{...event,actor_id:actorId}]),context})
  return transport(path)
 });vi.stubGlobal('fetch',fetcher)
 render(<MemoryRouter initialEntries={['/review/'+id]}><App runtime={createSessionRuntime()}/></MemoryRouter>)
 await userEvent.click(await screen.findByRole('tab',{name:'Activity'}));expect(await screen.findByText('Recorded by: Your account')).toBeVisible()
 expect(screen.queryByText(/This case changed/)).not.toBeInTheDocument();expect(fetcher.mock.calls.filter(([p])=>p.includes('/history')).every(([p])=>p.startsWith(base))).toBe(true)
 expect(vi.mocked(fetch).mock.calls.every(([,init])=>!init?.method||init.method==='GET')).toBe(true)
})

it.each([
 ['PO-33837',null,['PO-33837','No value (missing)']],
 [null,'PO-77001',['No value (missing)','PO-77001']],
])('describes a recorded missing-value change from %s to %s accurately',async(before,after,labels)=>{
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>path===command+'/operations'?response(page([{...operation,target:'po_number',before_value:before,after_value:after}])):transport(path)))
 render(<CaseHistory {...props}/>);await userEvent.click(screen.getByRole('tab',{name:'Corrections'}))
 await userEvent.click(await screen.findByRole('button',{name:'View correction details'}))
 const table=await screen.findByRole('table',{name:'PO number change'})
 expect(within(table).getAllByRole('cell').map(cell=>cell.textContent)).toEqual(labels)
 expect(within(table).queryByText('Not recorded')).not.toBeInTheDocument()
 expect(screen.getByRole('article',{name:'Recorded correction'})).toHaveTextContent('Values changed')
})

it.each([[b,'User bbbbbbbb'],[null,'Actor not recorded']])('preserves recorded actor identity %s without inventing a display name',async(actorId,label)=>{
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>path===base+'/history'?response({...page([{...event,actor_id:actorId,display_name:'Invented Person'}]),context}):transport(path)))
 render(<CaseHistory {...props}/>);await userEvent.click(screen.getByRole('tab',{name:'Activity'}))
 expect(await screen.findByText('Recorded by: '+label)).toBeVisible()
 expect(screen.queryByText(/Invented Person/)).not.toBeInTheDocument()
 expect(screen.queryByText('Recorded by: Your account')).not.toBeInTheDocument()
})

it('resets loaded correction history when only the current case revision context changes',async()=>{
 const fetcher=vi.fn(async(path:string)=>transport(path));vi.stubGlobal('fetch',fetcher)
 const view=render(<CaseHistory {...props}/>);await userEvent.click(screen.getByRole('tab',{name:'Corrections'}))
 await userEvent.click(await screen.findByRole('button',{name:'View correction details'}))
 expect(await screen.findByText(rationale.text)).toBeVisible()
 const next={...context,input_revision:'4',case_version:'8'}
 view.rerender(<CaseHistory {...props} context={next}/>)
 expect(screen.queryByText(rationale.text)).not.toBeInTheDocument()
 expect(screen.queryByRole('article')).not.toBeInTheDocument()
 expect(screen.getByRole('tab',{name:'Corrections'})).toHaveAttribute('aria-selected','false')
 fetcher.mockImplementation(async(path:string)=>path.includes('/history')?response({...page([]),context:next}):transport(path))
 await userEvent.click(screen.getByRole('tab',{name:'Corrections'}));await userEvent.click(await screen.findByRole('button',{name:'View correction details'}))
 expect(await screen.findByText(rationale.text)).toBeVisible()
})

it('returns through every visited correction-change page after advancing more than once',async()=>{
 const urls=[command+'/operations',command+'/operations?cursor=one',command+'/operations?cursor=two']
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>{
  const index=urls.indexOf(path)
  return index<0?transport(path):response(page([{...operation,after_value:String(100+index)}],{next_cursor:index<2?['one','two'][index]:null,next_url:urls[index+1]??null}))
 }))
 render(<CaseHistory {...props}/>);await userEvent.click(screen.getByRole('tab',{name:'Corrections'}));await userEvent.click(await screen.findByRole('button',{name:'View correction details'}))
 await screen.findByRole('cell',{name:'100'})
 for(const value of ['101','102']){await userEvent.click(screen.getByRole('button',{name:'More changes'}));expect(await screen.findByRole('cell',{name:value})).toBeVisible()}
 expect(screen.queryByRole('button',{name:'More changes'})).not.toBeInTheDocument()
 for(const value of ['101','100']){await userEvent.click(screen.getByRole('button',{name:'Previous change page'}));expect(await screen.findByRole('cell',{name:value})).toBeVisible();expect(screen.getByText(rationale.text)).toBeVisible()}
 expect(screen.queryByRole('button',{name:'Previous change page'})).not.toBeInTheDocument()
})
