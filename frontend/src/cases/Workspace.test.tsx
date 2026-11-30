import {outcomes} from './fixtures.test-support'
import {StrictMode} from 'react'
import {configure,render,screen,waitFor,act,within} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {MemoryRouter,useLocation,useNavigate} from 'react-router'
import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {App} from '../app/App'
import {createSessionRuntime} from '../session/runtime'
import {safeReturnTarget} from '../session/context'
import {populatedSummary} from '../overview/fixtures.test-support'
import {org,id,row} from './fixtures.test-support'
configure({asyncUtilTimeout:5000})
const other='20000000-0000-4000-8000-000000000002'
let fetcher:ReturnType<typeof vi.fn>;let status=200;let items:unknown[];let count=0
const profile={user:{id,display_name:'Synthetic Reviewer',email:'reviewer@example.test'},expires_at:'2099-01-01T00:00:00Z',memberships:[{organization_id:org,organization_name:'Org A',role:'viewer'},{organization_id:other,organization_name:'Org B',role:'viewer'}]}
beforeEach(()=>{
 status=200;items=[row()];count=0
 vi.stubGlobal('matchMedia',vi.fn().mockImplementation((query:string)=>({matches:query.includes('min-width'),media:query,addEventListener:vi.fn(),removeEventListener:vi.fn()})))
 vi.stubGlobal('scrollTo',vi.fn())
 fetcher=vi.fn(async(path:string)=>{
  if(path.endsWith('/auth/me'))return new Response(JSON.stringify(profile))
  if(path.includes('/analysis-progress'))return new Response(JSON.stringify({items:[],next_cursor:null}))
  if(path.includes('/summary')){const v=populatedSummary();const u=new URL(path,'http://local');v.scope.organization_id=u.pathname.includes(other)?other:org;v.scope.batch_id=u.searchParams.get('batch_id');for(const item of v.attention.items)for(const f of item.filters)f.batch_id=v.scope.batch_id;return new Response(JSON.stringify(v))}
  count++;if(status!==200)return new Response('{}',{status})
  if(path.endsWith('/'+id))return new Response(JSON.stringify({...row(),accepted_analysis:null}))
  const u=new URL(path,'http://local');const next=new URLSearchParams(u.search);next.set('cursor','second')
  return new Response(JSON.stringify({total_count:String(items.length),items:items.map(v=>({...v as object,organization_id:u.pathname.includes(other)?other:org})),next_cursor:u.searchParams.has('cursor')?null:'second',next_url:u.searchParams.has('cursor')?null:u.pathname+'?'+next}))
 });vi.stubGlobal('fetch',fetcher)
})
afterEach(()=>vi.unstubAllGlobals())
function State(){const l=useLocation();const n=useNavigate();return <><output data-testid="url">{l.pathname+l.search}</output><button onClick={()=>n(-1)}>History back</button><button onClick={()=>n(1)}>History forward</button></>}
function open(path='/review',runtime=createSessionRuntime()){return render(<StrictMode><MemoryRouter initialEntries={[path]}><App runtime={runtime}/><State/></MemoryRouter></StrictMode>)}
it('uses the real Community grid with explicit states and exact decimals',async()=>{
 open();expect(await screen.findByRole('grid',{}, {timeout:5000})).toBeVisible()
 expect(await screen.findByText('9007199254740993.012345 USD')).toBeVisible();expect(screen.getByRole('gridcell',{name:'No price variance total'})).toBeVisible()
 await userEvent.click(screen.getByText('Analysis details',{selector:'summary'}));expect(screen.getByText('Processing: not started')).toBeVisible();expect(screen.getByText(/matching cases/)).toBeVisible()
 expect(screen.queryByRole('button',{name:/sort/i})).not.toBeInTheDocument()
 expect(fetcher.mock.calls.filter(([p])=>String(p).includes('/cases')).every(([,init])=>!init?.method||init.method==='GET')).toBe(true)
})
it('sends combined filters and debounced literal text with Unicode bounds',async()=>{
 open('/review?status=awaiting_review&type=price&supplier_id=SUP-1&batch_id='+id+'&limit=25')
 const input=await screen.findByLabelText('Search invoice, supplier or PO');await userEvent.type(input,'INV_%')
 await waitFor(()=>expect(screen.getByTestId('url').textContent).toContain('q=INV_%25'))
 const last=new URL(fetcher.mock.calls.filter(([p])=>String(p).includes('/cases')).at(-1)![0],'http://local')
 expect(Object.fromEntries(last.searchParams)).toMatchObject({q:'INV_%',type:'price',supplier_id:'SUP-1',batch_id:id,status:'awaiting_review'})
 await userEvent.clear(screen.getByLabelText('Search invoice, supplier or PO'));await userEvent.paste('🙂'.repeat(201));expect(await screen.findByText('Use at most 200 characters for search.')).toBeVisible()
})
it('pages on the server, restores visited pages and restarts on page-size change',async()=>{
 open();await screen.findByRole('grid');await userEvent.click(screen.getByRole('button',{name:'Next'}));await waitFor(()=>expect(screen.getByTestId('url')).toHaveTextContent('cursor=second'))
 await screen.findByRole('grid');expect(screen.getByRole('button',{name:'Next'})).toBeDisabled();await userEvent.click(screen.getByRole('button',{name:'Previous'}));await screen.findByRole('grid');expect(screen.getByTestId('url').textContent).not.toContain('cursor=')
 await userEvent.click(screen.getByLabelText('Page size'));await userEvent.click(screen.getByRole('option',{name:'50'}));await waitFor(()=>expect(screen.getByTestId('url')).toHaveTextContent('limit=50'))
})
it('opens current detail and restores query through explicit return and browser history',async()=>{
 open('/review?status=pending&q=INV&limit=25');await screen.findByRole('grid');await userEvent.click(screen.getByRole('button',{name:/Open INV-1/}));expect(await screen.findByRole('heading',{name:'Case inspection'})).toBeVisible();expect(await screen.findByText(/No accepted analysis/)).toBeVisible()
 expect(screen.queryByRole('button',{name:/resolve|rerun|reject invoice/i})).not.toBeInTheDocument();expect(screen.getByRole('link',{name:'Review queue'})).toHaveAttribute('aria-current','page')
 await userEvent.click(screen.getByRole('link',{name:'Back to queue'}));await screen.findByRole('grid');expect(screen.getByTestId('url')).toHaveTextContent('q=INV')
 await userEvent.click(screen.getByRole('button',{name:'History back'}));await screen.findByRole('heading',{name:'Case inspection'});await userEvent.click(screen.getByRole('button',{name:'History forward'}));await screen.findByRole('grid')
})
it('recovers invalid URLs without issuing case reads',async()=>{
 open('/review?status=bad');await screen.findByText(/This queue URL has invalid filters/);expect(count).toBe(0)
 await userEvent.click(screen.getByRole('button',{name:'Reset filters'}));await screen.findByRole('grid');expect(screen.getByTestId('url')).toHaveTextContent('/review?limit=25')
})
it.each([403,409,422,503])('distinguishes %s from empty data and supports recovery',async code=>{
 status=code;open();await screen.findByRole('button',{name:code===409||code===422?'Restart queue':'Retry'});expect(screen.queryByText(/No cases/)).not.toBeInTheDocument();status=200
 await userEvent.click(screen.getByRole('button',{name:code===409||code===422?'Restart queue':'Retry'}));await screen.findByRole('grid')
})
it('shows an honest empty queue before production and generic missing detail',async()=>{
 items=[];const r=open('/review?limit=25');await screen.findByText(/No cases yet/);r.unmount();status=404;open('/review/'+id);await screen.findByText('This case is unavailable.');expect(screen.getByRole('link',{name:'Back to queue'})).toHaveAttribute('href','/review?limit=25')
})
it('renders stale outcomes as history and failed processing independently',async()=>{
 items=[row({status:'stale',currency:null,state:{processing:'failed',analysis_freshness:'stale',current_outcome:null,last_accepted_outcome:'auto_cleared',can_close:false}})];open();await screen.findByText('Historical: Auto-cleared');await userEvent.click(screen.getByText('Analysis details',{selector:'summary'}));expect(screen.getByText('Processing: failed')).toBeInTheDocument();expect(screen.getByText(/Unknown currency/)).toBeVisible()
})
it('keeps exact invoice values in the summary and identifies stale checks as historical',async()=>{
 fetcher.mockImplementation(async (path:string)=>{
  if(path.endsWith('/auth/me'))return new Response(JSON.stringify(profile))
  if(path.endsWith('/'+id))return new Response(JSON.stringify(row({
   status:'stale',po_number:null,
   state:{processing:'failed',analysis_freshness:'stale',current_outcome:null,last_accepted_outcome:'auto_cleared',can_close:false},
   accepted_analysis:{id,current:false,graph_version:'business-pipeline-v2'},
  })))
  return new Response('{}',{status:404})
 })
 open('/review/'+id)
 const summary=within(await screen.findByRole('region',{name:'INV-1'}))
 expect(summary.getByText('9007199254740993.012345 USD')).toBeVisible()
 expect(summary.getByText('Unknown PO')).toBeVisible()
 expect(summary.getByText('Stale analysis')).toBeVisible()
 expect(summary.getByText('Analysis out of date')).toBeVisible()
 expect(summary.getByText('Processing: failed')).toBeVisible()
 expect(summary.getByText(/Last accepted outcome: Auto-cleared/)).toBeVisible()
 expect(summary.queryByText(/Concurrency version|Accepted result identity/)).not.toBeInTheDocument()
 const matches=screen.getByRole('heading',{name:'Suggested matches'})
 const scrollIntoView=vi.fn()
 Object.defineProperty(matches,'scrollIntoView',{value:scrollIntoView})
 await userEvent.click(summary.getByRole('button',{name:'Jump to suggested matches'}))
 expect(matches).toHaveFocus()
 expect(scrollIntoView).toHaveBeenCalledWith({block:'start'})
})
it('discards late organization data and clears private content on 401',async()=>{
 const runtime=createSessionRuntime();open('/review',runtime);await screen.findByRole('grid')
 let release!:(r:Response)=>void
 fetcher.mockImplementation((path:string)=>path.endsWith('/auth/me')?Promise.resolve(new Response(JSON.stringify(profile))):new Promise(r=>{release=r}))
 await userEvent.click(screen.getByRole('button',{name:'Refresh'}));await waitFor(()=>expect(release).toBeDefined())
 fetcher.mockImplementation(async(path:string)=>path.endsWith('/auth/me')?new Response(JSON.stringify(profile)):new Response(JSON.stringify({total_count:'5',items:[row({organization_id:other,supplier_name:'Other tenant'})],next_cursor:null,next_url:null})))
 await act(async()=>runtime.selectOrganization(other));await act(async()=>release(new Response(JSON.stringify({total_count:'5',items:[row()],next_cursor:null,next_url:null}))))
 await screen.findByText('Other tenant');expect(screen.queryByText('Synthetic supplier')).not.toBeInTheDocument()
 fetcher.mockImplementation(async()=>new Response('{}',{status:401}));await userEvent.click(screen.getByRole('button',{name:'Refresh'}))
 await screen.findByRole('heading',{name:'Welcome back.'});expect(screen.queryByText('Other tenant')).not.toBeInTheDocument()
})
it('allowlists only exact internal case paths for account return',()=>{
 expect(safeReturnTarget('/review/'+id)).toBe('/review/'+id)
 for(const path of ['//evil.example','/review/bad','/review/'+id+'?token=x','/review/'+id+'#token'])expect(safeReturnTarget(path)).toBe('/overview')
})

it('keeps current clearance when unchanged processing failed and renders missing identity honestly',async()=>{
 items=[row({status:'auto_cleared',supplier_name:null,invoice_total:null,state:{processing:'failed',analysis_freshness:'current',current_outcome:'auto_cleared',last_accepted_outcome:'auto_cleared',can_close:true}})];open();await screen.findByText('Unknown supplier');expect(screen.getByText('Unknown amount')).toBeVisible();expect(screen.getAllByText('Auto-cleared').length).toBeGreaterThan(0);expect(screen.getByText('Processing: failed')).toBeInTheDocument()
})
it('announces when the initiating case disappears on return',async()=>{
 open();await screen.findByRole('grid');await userEvent.click(screen.getByRole('button',{name:/Open INV-1/}));await screen.findByRole('heading',{name:'Case inspection'});items=[]
 await userEvent.click(screen.getByRole('link',{name:'Back to queue'}));await screen.findByText(/previously opened case is no longer/);expect(screen.getByRole('heading',{name:'Review queue'})).toHaveFocus()
})

it('wires accepted analysis, revision and batch identity from the real case route into checks and sources',async()=>{
 const analysis='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',check='bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb'
 const batch='cccccccc-cccc-4ccc-8ccc-cccccccccccc'
 const base=`/api/v1/organizations/${org}/cases/${id}`
 const binding={input_revision:'7',case_version:'12',accepted_result_id:analysis,analysis_current:true}
 fetcher.mockImplementation(async(path:string)=>{
  if(path.endsWith('/auth/me'))return new Response(JSON.stringify(profile))
  if(path===base)return new Response(JSON.stringify(row({batch_id:batch,input_revision:'7',version:'12',accepted_analysis:{id:analysis,current:true,graph_version:'business-pipeline-v1'}})))
  if(path===base+'/lines')return new Response(JSON.stringify({context:binding,items:[{id:check,line_id:check,line_number:1,po_line_number:1,item_code:'ROUTE-LINE',quantity:'30',unit:'EA',unit_price:'50',line_amount:'1500'}],next_cursor:null,next_url:null}))
  if(path.startsWith(base+'/check-outcomes'))return new Response(JSON.stringify(outcomes([{id:check,check_type:'input_validation',scope:'field',result:'fail',compared:{},incomplete:false,sentence:`Input validation failed for ${id}.po_number. Findings: required_field_blocked.`,sentence_url:base+'/values/explanations/'+check}],{input_revision:'7',case_version:'12'})))
  if(path.startsWith(base+'/citations'))return new Response(JSON.stringify({context:binding,items:[{id:check,document_id:id,field_path:'invoice.quantity',location_kind:'csv',record_number:2,column_name:'quantity',page:null,header_name:null,char_start:null,char_end:null,method:'normalized',text_url:base+'/values/citations/'+check,document_provenance_url:`/api/v1/organizations/${org}/documents/${id}/provenance`}],next_cursor:null,next_url:null}))
  if(path.startsWith(`/api/v1/organizations/${org}/documents?`))return new Response(JSON.stringify({items:[{id,filename:'route-invoice.csv',organization_id:org,batch_id:batch,batch_name:'Route batch',created_at:'2026-11-20T00:00:00Z',disposition:'included',byte_count:100,ordinal:0,state:'validated',failure_code:null,validation:{state:'succeeded'},normalization:{state:'succeeded'}}],next_cursor:null}))
  return new Response('{}',{status:404})
 })
 open('/review/'+id)
 expect(await screen.findByText('ROUTE-LINE',{}, {timeout:2000})).toBeVisible()
 expect(screen.queryByRole('button',{name:'Jump to suggested matches'})).not.toBeInTheDocument()
 const checksToggle=await screen.findByRole('button',{name:'Reconciliation checks'});if(checksToggle.getAttribute('aria-expanded')==='false')await userEvent.click(checksToggle)
 expect(await screen.findByText('Reason: Required value missing or not validated')).toBeVisible()
 await userEvent.click(screen.getByRole('button',{name:'View cited source values'}))
 expect(await screen.findByText('route-invoice.csv · '+id.slice(0,8))).toBeVisible()
 expect(screen.getByRole('link',{name:'View source evidence'})).toHaveAttribute('href','/batches/'+batch)
 expect(fetcher.mock.calls.some(([p])=>String(p).startsWith(`/api/v1/organizations/${org}/documents?`)&&new URL(String(p),'http://local').searchParams.get('batch_id')===batch)).toBe(true)
 expect(screen.queryByText(/This case changed/)).not.toBeInTheDocument()
})
it('uses paired review cards and atomically clears refinements while retaining batch and size',async()=>{
 open('/review?status=awaiting_review&type=price&supplier_id=SUP-1&batch_id='+id+'&limit=50&cursor=second')
 await screen.findByRole('grid')
 const cards=()=>within(screen.getByRole('region',{name:'Queue summary'}))
 expect(cards().getByRole('button',{name:/^Review required/})).toHaveAttribute('aria-pressed','false')
 await userEvent.type(screen.getByLabelText('Search invoice, supplier or PO'),'new')
 await userEvent.click(cards().getByRole('button',{name:/^Amount under review/}))
 await waitFor(()=>expect(screen.getByTestId('url')).toHaveTextContent('cohort=review_required'))
 await new Promise(r=>setTimeout(r,350))
 const url=screen.getByTestId('url').textContent!
 expect(url).toContain('batch_id='+id);expect(url).toContain('limit=50')
 for(const key of ['q=','type=','supplier_id=','cursor=','status='])expect(url).not.toContain(key)
 expect(cards().getByRole('button',{name:/^Review required/})).toHaveAttribute('aria-pressed','true')
 expect(cards().getByRole('button',{name:/^Amount under review/})).toHaveAttribute('aria-pressed','true')
 expect(screen.queryByLabelText('Supplier identifier')).not.toBeInTheDocument()
 await userEvent.click(cards().getByRole('button',{name:/^Invoices in scope/}))
 expect(screen.getByTestId('url')).not.toHaveTextContent('cohort=')
 expect(screen.queryByLabelText('Case status')).not.toBeInTheDocument()
})
it('filters the selected batch to invoices whose analysis is out of date',async()=>{
 open('/review?limit=50&batch_id='+id)
 const stale=await screen.findByRole('button',{name:/invoice.*need.*reanalysis/i})
 await userEvent.click(stale)
 const url=screen.getByTestId('url')
 expect(url).toHaveTextContent('status=stale')
 expect(url).toHaveTextContent('batch_id='+id)
 expect(url).toHaveTextContent('limit=50')
})
it('opens noninteractive row content once but protects text selection',async()=>{
 open();await screen.findByRole('grid')
 const selection=vi.spyOn(window,'getSelection').mockReturnValue({toString:()=> 'selected'} as Selection)
 await userEvent.click(screen.getByRole('gridcell',{name:'No price variance total'}));expect(screen.getByRole('heading',{name:'Review queue'})).toBeVisible()
 selection.mockRestore()
 await userEvent.click(screen.getByRole('gridcell',{name:'No price variance total'}));await screen.findByRole('heading',{name:'Case inspection'})
 await userEvent.click(screen.getByRole('button',{name:'History back'}));await screen.findByRole('grid')
 expect(screen.getByRole('heading',{name:'Review queue'})).toBeVisible()
})
it('keeps table reads usable through a summary outage and clears them on summary denial',async()=>{
 const base=fetcher.getMockImplementation() as (path:string)=>Promise<Response>
 let summaryCode=503
 fetcher.mockImplementation(async(path:string)=>path.includes('/summary')&&summaryCode!==200?new Response('{}',{status:summaryCode}):base(path))
 open();await screen.findByRole('grid');await screen.findByText(/Summary unavailable/)
 expect(screen.getByText('Synthetic supplier')).toBeVisible()
 summaryCode=200;await userEvent.click(screen.getByRole('button',{name:'Retry summary'}))
 await waitFor(()=>expect(screen.queryByText(/Summary unavailable/)).not.toBeInTheDocument())
 summaryCode=403;await userEvent.click(screen.getByRole('button',{name:'Refresh'}))
 await screen.findByText('You no longer have access to these cases.')
 expect(screen.queryByRole('grid')).not.toBeInTheDocument();expect(screen.queryByRole('region',{name:'Queue summary'})).not.toBeInTheDocument()
})

it.each(['failed','suggested'] as const)('shows %s matching assistance for CSV batch results',async matchingState=>{
 const base=`/api/v1/organizations/${org}/cases/${id}`
 fetcher.mockImplementation(async(path:string)=>{
  if(path.endsWith('/auth/me'))return Response.json(profile)
  if(path===base)return Response.json(row({accepted_analysis:{id,current:true,graph_version:'csv-batch-pipeline-v1'}}))
  if(path===base+'/matching-assistance')return Response.json({
   organization_id:org,case_id:id,analysis_id:id,current:true,state:matchingState,
   failure_code:matchingState==='failed'?'matching_invalid_response':null,requested_model:'test-model',
   returned_model:matchingState==='suggested'?'test-model':null,call_count:1,next_cursor:null,next_url:null,
   items:matchingState==='failed'?[]:[{relation:'po_line',source:'CSV invoice row',target_id:id,disposition:'suggestion',hypothesis:'Possible PO line',uncertainty:'unconfirmed',references:[]}],
  })
  return Response.json({},{status:404})
 })
 open('/review/'+id)
 const panel=within(await screen.findByTestId('matching-assistance'))
 if(matchingState==='failed')expect(await panel.findByText('AI matching failed. The rule-based results are still available.')).toBeVisible()
 else expect(await panel.findByText('Possible purchase order line match.')).toBeVisible()
})
