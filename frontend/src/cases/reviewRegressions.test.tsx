import {afterEach,expect,it,vi} from 'vitest'
import {act,render,screen,waitFor,within} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {MemoryRouter,useLocation} from 'react-router'
import {Analysis} from './Analysis'
import {CaseSources} from './CaseSources'
import {CheckCard} from './CheckCard'
import {TechnicalExplanation} from './TechnicalExplanation'
import {checkSummary,checkTitle,comparisonRows,type Finding} from './checkPresentation'
import {sourceReader,type ReadContext,type SourceCitation} from './sourceReads'
import {citationGroups} from './sourcePresentation'
import {org,id,row} from './fixtures.test-support'
import type {CaseDetail} from './api'

const a='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',b='bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb'
const base=`/api/v1/organizations/${org}/cases/${id}`
const context:ReadContext={input_revision:'1',case_version:'2',accepted_result_id:a,analysis_current:true}
const page=(items:unknown[],extra={})=>({context,items,next_url:null,next_cursor:null,...extra})
const finding=(extra:Partial<Finding>={}):Finding=>({id:a,sentence:'Technical text.',incomplete:false,sentence_url:base+'/values/explanations/'+a,check_type:'receipt_coverage',result:'fail',scope:'po_line',compared:{confirmed_demand:'60',potential_demand:'0',limit:'30',shortfall:'30'},...extra})
const line={id:a,line_id:a,line_number:1,po_line_number:1,item_code:'OWN-LINE',quantity:'30',unit:'EA',unit_price:'50',line_amount:'1500'}
const citation=(key=a,document=id,extra={}):SourceCitation=>({id:key,document_id:document,field_path:'invoice.unit_price',location_kind:'csv',record_number:2,column_name:'unit_price',page:null,header_name:null,char_start:null,char_end:null,method:'normalized',text_url:base+'/values/citations/'+key,document_provenance_url:`/api/v1/organizations/${org}/documents/${document}/provenance`,...extra})
const document=(key:string,filename:string)=>({id:key,filename,organization_id:org,batch_id:id,batch_name:'Synthetic batch',created_at:'2026-11-20T00:00:00Z',disposition:'included',byte_count:100,ordinal:0,state:'validated',failure_code:null,validation:{state:'succeeded'},normalization:{state:'succeeded'}})
const explanation=(items:Finding[],next_url:string|null=null)=>({organization_id:org,case_id:id,analysis_id:a,current:true,items,next_url})
const props={org,caseId:id,context,currency:'USD',unauthorized:()=>{}}
const reviewInvoice:CaseDetail={...row(),status:'awaiting_review',state:{
 processing:'completed',analysis_freshness:'current',current_outcome:'awaiting_review',last_accepted_outcome:'awaiting_review',can_close:false,
},accepted_analysis:{id:a,current:true}}
afterEach(()=>vi.unstubAllGlobals())

it('distinguishes PO-line totals from this invoice and keeps currency off quantities',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify(page([line])))))
 render(<MemoryRouter><CheckCard finding={finding()} currency="USD"/><CheckCard finding={finding({id:b,check_type:'po_quantity_ceiling',compared:{confirmed_demand:'60',limit:'50',shortfall:'10'}})} currency="USD"/><CaseSources {...props}/></MemoryRouter>)
 const table=screen.getByRole('table',{name:'Goods received check comparison'})
 expect(within(table).getByRole('row',{name:'Confirmed quantity across this PO line 60'})).toBeVisible()
 expect(within(table).getByRole('row',{name:'Potential additional quantity across this PO line 0'})).toBeVisible()
 expect(within(table).queryByText(/USD/)).not.toBeInTheDocument()
 expect(screen.getByRole('row',{name:'Quantity above the PO order limit 10'})).toBeVisible()
 const own=await screen.findByRole('table',{name:'Current invoice lines'})
 expect(within(own).getByRole('cell',{name:'30'})).toBeVisible()
 expect(within(own).getByRole('cell',{name:'50 USD'})).toBeVisible()
 expect(comparisonRows(finding({scope:'line'}))[0].label).toBe('Confirmed invoice quantity')
})

it.each(['po_number','po_line_number'])('shows %s as a visible validation reason without opening technical details',async field=>{
 const f=finding({check_type:'input_validation',scope:'field',compared:{},sentence:`Input validation failed for ${id}${field==='po_number'?'':':records.'+b}.${field}. Findings: required_field_blocked.`})
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify(explanation([f])))))
 render(<MemoryRouter><Analysis org={org} caseId={id} analysisId={a} batchId={id} unauthorized={()=>{}}/></MemoryRouter>)
 expect(await screen.findByRole('heading',{name:field==='po_number'?'PO number validation':'PO line number validation'})).toBeVisible()
 expect(screen.getByText(field==='po_number'?'The PO number is missing or could not be validated.':'The PO line number is missing or could not be validated.')).toBeVisible()
 expect(screen.getByText('Reason: Required value missing or not validated')).toBeVisible()
 expect(screen.queryByText(f.sentence)).not.toBeInTheDocument()
 expect(checkSummary({...f,result:'unable_to_evaluate'})).toContain('missing or could not be validated')
 expect(checkTitle({...f,sentence:'Unrecognized prose.'})).toBe('Input validation')
})

it('has one heading per accordion and no heading element inside its summary button',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify(explanation([finding(),finding({id:b,sentence_url:base+'/values/explanations/'+b,result:'pass',check_type:'supplier_identity',compared:{}})])))))
 render(<MemoryRouter><Analysis org={org} caseId={id} analysisId={a} batchId={id} unauthorized={()=>{}}/></MemoryRouter>)
 const attention=await screen.findByRole('heading',{name:'Needs attention'})
 expect(attention).toHaveStyle({fontSize:'18px'})
 expect(screen.getAllByRole('heading',{name:'Passed checks (1 on this page)'})).toHaveLength(1)
 for(const button of screen.getAllByRole('button'))expect(button.querySelector('h1,h2,h3,h4,h5,h6')).toBeNull()
 expect(screen.getByRole('button',{name:'Passed checks (1 on this page)'})).toHaveTextContent('Passed checks')
})

it('can revisit check pages and warns that passing later pages do not clear earlier exceptions',async()=>{
 const next=base+'/explanation?cursor=second&limit=25'
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>new Response(JSON.stringify(path===next?explanation([finding({check_type:'supplier_identity',result:'pass',compared:{}})]):explanation([finding()],next)))))
 render(<MemoryRouter><Analysis org={org} caseId={id} analysisId={a} batchId={id} unauthorized={()=>{}}/></MemoryRouter>)
 await userEvent.click(await screen.findByRole('button',{name:'More checks'}))
 expect(await screen.findByText(/Earlier pages may contain items needing attention/)).toBeVisible()
 expect(screen.queryByRole('article',{name:'Goods received check'})).not.toBeInTheDocument()
 await userEvent.click(screen.getByRole('button',{name:'Previous checks'}))
 expect(await screen.findByRole('article',{name:'Goods received check'})).toBeVisible()
 expect(screen.queryByRole('button',{name:'Previous checks'})).not.toBeInTheDocument()
})

function RouteState(){const location=useLocation();return <output data-testid="route-state">{JSON.stringify(location.state)}</output>}
it('carries the original filtered queue and scroll context through duplicate navigation',async()=>{
 const state={scope:'user:organization:epoch',url:'/review?type=quantity&cursor=page2&limit=25',row:id,starts:[''],top:456,left:0,windowTop:222}
 render(<MemoryRouter initialEntries={[{pathname:'/review/'+id,state}]}><CheckCard finding={finding({check_type:'duplicate_detection',compared:{candidate_case_ids:b}})}/><RouteState/></MemoryRouter>)
 await userEvent.click(screen.getByRole('link',{name:'View possible duplicate 1'}))
 expect(JSON.parse(screen.getByTestId('route-state').textContent!)).toEqual(state)
})

it('puts the duplicate comparison before detailed checks and uses current scoped case data',async()=>{
 const invoice={...reviewInvoice,invoice_number:'INV-704',invoice_total:'40.00'}
 const candidate={...row({id:b,invoice_number:'INV-704',invoice_total:'60.00'}),accepted_analysis:null}
 const duplicate=finding({check_type:'duplicate_detection',scope:'invoice',compared:{candidate_case_ids:b}})
 const shortfall=finding({id:b,sentence_url:base+'/values/explanations/'+b})
 const fetcher=vi.fn(async(path:string)=>new Response(JSON.stringify(
  path===base+'/explanation'?explanation([shortfall,duplicate]):candidate)))
 vi.stubGlobal('fetch',fetcher)
 render(<MemoryRouter><Analysis org={org} caseId={id} analysisId={a} batchId={id} invoice={invoice} unauthorized={()=>{}}/></MemoryRouter>)
 const next=within(screen.getByRole('region',{name:'Review next'}))
 expect(await next.findByText(/same invoice number and confirmed supplier/)).toBeVisible()
 const compare=within(next.getByRole('table',{name:'Possible duplicate invoices'}))
 expect(await compare.findByRole('row',{name:'Invoice number INV-704 INV-704'})).toBeVisible()
 expect(compare.getByRole('row',{name:'Invoice amount 40.00 USD 60.00 USD'})).toBeVisible()
 expect(compare.getByRole('link',{name:'View possible duplicate 1'})).toHaveAttribute('href','/review/'+b)
 expect(fetcher).toHaveBeenCalledWith(`/api/v1/organizations/${org}/cases/${b}`,expect.objectContaining({credentials:'same-origin'}))
 const checks=screen.getByRole('button',{name:'Reconciliation checks'})
 expect(checks).toHaveAttribute('aria-expanded','false')
 expect(checks).toHaveTextContent('1 more check needs attention')
 await userEvent.click(checks)
 expect(await screen.findByRole('row',{name:'Quantity shortfall 30'})).toBeVisible()
 expect(screen.getAllByRole('table',{name:'Possible duplicate invoices'})).toHaveLength(1)
})

it.each([
 ['price mismatch',finding({check_type:'unit_price_vs_po',scope:'line',compared:{invoice_price:'105',po_price:'100',price_variance:'200'}}),'Invoice price vs. PO price'],
 ['receiving shortfall',finding({compared:{confirmed_demand:'60',limit:'50',shortfall:'10'}}),'Goods received check'],
 ['unconfirmed supplier',finding({check_type:'supplier_identity',result:'unable_to_evaluate',scope:'invoice',compared:{}}),'Supplier match'],
 ['missing PO',finding({check_type:'po_link',result:'unable_to_evaluate',scope:'invoice',compared:{}}),'Purchase order match'],
])('puts the primary %s check in Review next',async(_name,check,title)=>{
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify(explanation([check])))))
 render(<MemoryRouter><Analysis org={org} caseId={id} analysisId={a} batchId={id} invoice={reviewInvoice} unauthorized={()=>{}}/></MemoryRouter>)
 const next=within(screen.getByRole('region',{name:'Review next'}))
 expect(await next.findByRole('heading',{name:title})).toBeVisible()
 expect(screen.getByRole('button',{name:'Reconciliation checks'})).toHaveAttribute('aria-expanded','false')
})

it('gives a clean case a short result without opening all passed checks',async()=>{
 const passed=finding({check_type:'supplier_identity',result:'pass'})
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify(explanation([passed])))))
 render(<MemoryRouter><Analysis org={org} caseId={id} analysisId={a} batchId={id} invoice={{...reviewInvoice,status:'auto_cleared'}} unauthorized={()=>{}}/></MemoryRouter>)
 expect(await screen.findByText('No checks need attention.')).toBeVisible()
 expect(screen.getByRole('button',{name:'Reconciliation checks'})).toHaveAttribute('aria-expanded','false')
 expect(screen.queryByRole('article',{name:'Supplier match'})).not.toBeInTheDocument()
})

it('groups duplicate source locations without combining invoice and PO documents or losing field paths',()=>{
 const refs=[citation(),citation(b,id,{field_path:'checks.price.invoice_price'}),citation(id,b)]
 const groups=citationGroups(refs,false,'','')
 expect(groups).toHaveLength(2)
 expect(groups.find(g=>g.document===id)?.references.map(r=>r.field_path)).toEqual(['invoice.unit_price','checks.price.invoice_price'])
 expect(citationGroups(refs,false,b,'unit price')).toHaveLength(1)
 expect(citationGroups([citation(a,id,{location_kind:'derived'})],false,'','')).toEqual([])
})

it('names source documents, hides derived lineage by default, retains exact references and filters source fields',async()=>{
 const refs=[citation(),citation(b,b,{field_path:'po.unit_price'}),citation(id,id,{location_kind:'derived',field_path:'calculation.total'})]
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>new Response(JSON.stringify(path.includes('/documents?')?{items:[document(id,'invoice.csv'),document(b,'purchase-order.csv')],next_cursor:null}:path.includes('/lines')?page([line]):page(refs)))))
 render(<CaseSources {...props} batchId={id}/>)
 await userEvent.click(await screen.findByRole('button',{name:'View cited source values'}))
 expect(await screen.findByText('invoice.csv · '+id.slice(0,8))).toBeVisible()
 expect(screen.getByText('purchase-order.csv · '+b.slice(0,8),{selector:'p'})).toBeVisible()
 expect(screen.queryByText('Derived reference — not a direct document quote.')).not.toBeInTheDocument()
 const details=screen.getAllByText('Reference details (1)')[0]
 await userEvent.click(details)
 expect(screen.getByText('Field path: invoice.unit_price')).toBeVisible()
 expect(screen.getByText('Document ID: '+id)).toBeVisible()
 await userEvent.type(screen.getByLabelText('Find a source field'),'unit price')
 await userEvent.click(screen.getByRole('combobox',{name:'Source document'}))
 await userEvent.click(screen.getByRole('option',{name:'purchase-order.csv · '+b.slice(0,8)}))
 expect(screen.queryByText('invoice.csv · '+id.slice(0,8))).not.toBeInTheDocument()
 expect(screen.getByText('purchase-order.csv · '+b.slice(0,8),{selector:'p'})).toBeVisible()
 await userEvent.clear(screen.getByLabelText('Find a source field'))
 await userEvent.click(screen.getByRole('button',{name:'Show derived references (1 loaded)'}))
 expect(screen.getByText('Derived reference — not a direct document quote.')).toBeVisible()
 expect(screen.queryByText('CSV row 2 · Column: unit_price')).not.toBeInTheDocument()
})

it('offers back navigation between source pages and keeps single-page line navigation out of the UI',async()=>{
 const refs=Array.from({length:11},(_,n)=>citation('aaaaaaaa-aaaa-4aaa-8aaa-'+String(n).padStart(12,'0'),id,{record_number:n+2}))
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>new Response(JSON.stringify(page(path.includes('/lines')?[line]:refs)))))
 render(<CaseSources {...props}/>)
 await screen.findByText('OWN-LINE')
 expect(screen.queryByRole('button',{name:'First line page'})).not.toBeInTheDocument()
 expect(screen.queryByRole('button',{name:'Previous invoice lines'})).not.toBeInTheDocument()
 expect(screen.getByRole('columnheader',{name:'Quantity'})).toHaveStyle({whiteSpace:'nowrap',overflowWrap:'normal',wordBreak:'normal'})
 await userEvent.click(screen.getByRole('button',{name:'View cited source values'}))
 expect(await screen.findByText('CSV row 2 · Column: unit_price')).toBeVisible()
 await userEvent.click(screen.getByRole('button',{name:'Next source page'}))
 expect(screen.getByText('CSV row 12 · Column: unit_price')).toBeVisible()
 expect(screen.queryByText('CSV row 2 · Column: unit_price')).not.toBeInTheDocument()
 await userEvent.click(screen.getByRole('button',{name:'Previous source page'}))
 expect(screen.getByText('CSV row 2 · Column: unit_price')).toBeVisible()
})

it('loads at most five citation pages per explicit block, without dropping or duplicating references',async()=>{
 const fetcher=vi.fn(async(path:string)=>{
  const n=Number(new URL(path,'http://local').searchParams.get('cursor')??0)
  return new Response(JSON.stringify(page([citation('aaaaaaaa-aaaa-4aaa-8aaa-'+String(n).padStart(12,'0'))],{next_cursor:String(n+1),next_url:base+'/citations?limit=100&cursor='+(n+1)})))
 });vi.stubGlobal('fetch',fetcher)
 const reader=sourceReader(org,id,context,new AbortController().signal,()=>{})
 const result=await reader.citationBlock()
 expect(result.items).toHaveLength(5);expect(fetcher).toHaveBeenCalledTimes(5)
 expect(result.next_url).toBe(base+'/citations?limit=100&cursor=5')
 expect(fetcher.mock.calls[0][0]).toBe(base+'/citations?limit=100')
 fetcher.mockImplementation(async()=>new Response(JSON.stringify(page([citation()],{next_cursor:'repeat',next_url:base+'/citations?cursor=repeat'}))))
 await expect(reader.citationBlock()).rejects.toThrow()
})

it('refuses a non-text quote encoding rather than presenting serialized structure as source text',async()=>{
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>new Response(JSON.stringify(path.includes('/values/')?{text:'do not display',encoding:'json',offset:0,next_url:null,next_offset:null}:page([])))))
 await expect(sourceReader(org,id,context,new AbortController().signal,()=>{}).quotedText(citation())).rejects.toThrow()
})

it('aborts the old source scope and cannot replace new case data with a late prior response',async()=>{
 let release!:(r:Response)=>void;let priorSignal:AbortSignal|undefined
 const fetcher=vi.fn((path:string,init?:RequestInit)=>{
  if(path.includes('/cases/'+id+'/')){priorSignal=init?.signal as AbortSignal;return new Promise<Response>(r=>{release=r})}
  return Promise.resolve(new Response(JSON.stringify(page([{...line,item_code:'NEW-CASE'}]))))
 });vi.stubGlobal('fetch',fetcher)
 const view=render(<CaseSources {...props}/>)
 await waitFor(()=>expect(release).toBeDefined())
 view.rerender(<CaseSources {...props} caseId={b}/>)
 expect(await screen.findByText('NEW-CASE')).toBeVisible()
 expect(priorSignal?.aborted).toBe(true)
 await act(async()=>release(new Response(JSON.stringify(page([{...line,item_code:'STALE-CASE'}])))))
 expect(screen.getByText('NEW-CASE')).toBeVisible()
 expect(screen.queryByText('STALE-CASE')).not.toBeInTheDocument()
})

it.each(['source','analysis','technical'])('ignores a late unauthorized %s response after its request scope ends',async kind=>{
 let release!:(r:Response)=>void
 const denied=vi.fn();const controller=new AbortController()
 vi.stubGlobal('fetch',vi.fn(()=>new Promise<Response>(r=>{release=r})))
 if(kind==='source'){
  const pending=sourceReader(org,id,context,controller.signal,denied).lines()
  controller.abort();release(new Response('{}',{status:401}))
  await expect(pending).rejects.toMatchObject({name:'AbortError'})
 }else{
  const view=render(<MemoryRouter>{kind==='analysis'?<Analysis org={org} caseId={id} analysisId={a} batchId={id} unauthorized={denied}/>:<TechnicalExplanation finding={finding({incomplete:true})} onDenied={denied}/>}</MemoryRouter>)
  if(kind==='technical')await userEvent.click(screen.getByRole('button',{name:'Read full explanation'}))
  await waitFor(()=>expect(release).toBeDefined())
  view.unmount();await act(async()=>release(new Response('{}',{status:401})))
 }
 expect(denied).not.toHaveBeenCalled()
})

it.each([['unit price','unit_price'],['quantity','quantity'],['po','po_number']])('searches actual source fields for %s without matching a check-name prefix', (query,field)=>{
 const refs=['currency','unit_price','quantity','po_number'].map((column,n)=>citation('aaaaaaaa-aaaa-4aaa-8aaa-'+String(n).padStart(12,'0'),id,{column_name:column,field_path:'checks.unit_price_vs_po.source.'+column}))
 expect(citationGroups(refs,false,'',query).map(g=>g.references[0].column_name)).toEqual([field])
 expect(citationGroups(refs,false,'',' UNIT_PRICE ').map(g=>g.references[0].column_name)).toEqual(['unit_price'])
 const pdf=citation(a,id,{column_name:null,location_kind:'pdf',field_path:'checks.quantity.line.unit_price'})
 expect(citationGroups([pdf],false,'','quantity')).toHaveLength(0)
 expect(citationGroups([pdf],false,'','unit price')).toHaveLength(1)
})

it.each(['503','network','malformed'])('keeps authorized sources and invoice lines when only filename lookup fails with %s',async failure=>{
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>{
  if(path.includes('/documents?')){
   if(failure==='network')throw new TypeError('Synthetic network failure')
   return new Response(JSON.stringify(failure==='malformed'?{items:'invalid'}:{}),{status:failure==='503'?503:200})
  }
  return new Response(JSON.stringify(path.includes('/lines')?page([line]):path.includes('/values/')?{text:'105.0000',encoding:'text',offset:0,next_url:null,next_offset:null}:page([citation()])))
 }))
 render(<CaseSources {...props} batchId={id}/>)
 await screen.findByText('OWN-LINE')
 await userEvent.click(screen.getByRole('button',{name:'View cited source values'}))
 expect(await screen.findByText('Source document · '+id.slice(0,8))).toBeVisible()
 expect(screen.getByText('OWN-LINE')).toBeVisible()
 expect(screen.getByText(/Document names could not be loaded/)).toBeVisible()
 await userEvent.click(screen.getByRole('button',{name:'Show quoted value'}))
 expect(await screen.findByText('105.0000')).toBeVisible()
})

it.each([401,403,409])('does not treat filename lookup status %s as optional metadata failure',async status=>{
 const denied=vi.fn()
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>new Response(JSON.stringify(path.includes('/documents?')?{}:path.includes('/lines')?page([line]):page([citation()])),{status:path.includes('/documents?')?status:200})))
 render(<CaseSources {...props} batchId={id} unauthorized={denied}/>)
 await screen.findByText('OWN-LINE')
 await userEvent.click(screen.getByRole('button',{name:'View cited source values'}))
 await screen.findByRole('alert')
 expect(screen.queryByText('OWN-LINE')).not.toBeInTheDocument()
 expect(screen.queryByRole('region',{name:'Cited source values'})).not.toBeInTheDocument()
 expect(screen.queryByText(/Document names could not be loaded/)).not.toBeInTheDocument()
 expect(denied).toHaveBeenCalledTimes(status===401?1:0)
})

it('does not let optional filename fallback suppress citation revision drift',async()=>{
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>new Response(JSON.stringify(path.includes('/documents?')?{}:path.includes('/lines')?page([line]):page([citation()],{context:{...context,case_version:'3'}})),{status:path.includes('/documents?')?503:200})))
 render(<CaseSources {...props} batchId={id}/>)
 await screen.findByText('OWN-LINE')
 await userEvent.click(screen.getByRole('button',{name:'View cited source values'}))
 expect(await screen.findByRole('alert')).toHaveTextContent('This case changed')
 expect(screen.queryByText('OWN-LINE')).not.toBeInTheDocument()
})

it('keeps keyboard focus on source read controls while busy and prevents repeat dispatch',async()=>{
 let release!:(r:Response)=>void;let pending=''
 const fetcher=vi.fn((path:string)=>{
  if(pending&&(path.includes('/citations?limit=100')||path.includes('/values/')))return new Promise<Response>(r=>{release=r})
  return Promise.resolve(new Response(JSON.stringify(path.includes('/lines')?page([line]):page([citation()]))))
 });vi.stubGlobal('fetch',fetcher)
 render(<CaseSources {...props}/>)
 await screen.findByText('OWN-LINE')
 const view=screen.getByRole('button',{name:'View cited source values'});view.focus();pending='citations'
 await userEvent.keyboard('{Enter}')
 expect(view).toHaveFocus();expect(view).toHaveAttribute('aria-disabled','true');expect(view).not.toBeDisabled()
 const count=fetcher.mock.calls.length
 await userEvent.keyboard('{Enter}')
 expect(fetcher).toHaveBeenCalledTimes(count)
 await act(async()=>release(new Response(JSON.stringify(page([citation()])))))
 expect(view).toHaveFocus();expect(view).toHaveAttribute('aria-disabled','false')
 const quote=screen.getByRole('button',{name:'Show quoted value'});quote.focus();pending='quote'
 await userEvent.keyboard('{Enter}')
 await waitFor(()=>expect(quote).toHaveAttribute('aria-disabled','true'))
 expect(quote).toHaveFocus();expect(quote).not.toBeDisabled()
 await act(async()=>release(new Response(JSON.stringify({text:'105',encoding:'text',offset:0,next_url:null,next_offset:null}))))
 expect(await screen.findByText('105')).toBeVisible();expect(quote).toHaveFocus()
})

it('does not steal focus back if the reader tabs away during a citation load',async()=>{
 let release!:(r:Response)=>void
 vi.stubGlobal('fetch',vi.fn((path:string)=>path.includes('/lines')?Promise.resolve(new Response(JSON.stringify(page([line])))):new Promise<Response>(r=>{release=r})))
 render(<><CaseSources {...props}/><button>Outside control</button></>)
 await screen.findByText('OWN-LINE')
 screen.getByRole('button',{name:'View cited source values'}).focus()
 await userEvent.keyboard('{Enter}');await userEvent.tab()
 expect(screen.getByRole('button',{name:'Outside control'})).toHaveFocus()
 await act(async()=>release(new Response(JSON.stringify(page([citation()])))))
 expect(await screen.findByText('CSV row 2 · Column: unit_price')).toBeVisible()
 expect(screen.getByRole('button',{name:'Outside control'})).toHaveFocus()
})

it('labels an empty quoted cell explicitly instead of treating it as missing or zero',async()=>{
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>new Response(JSON.stringify(path.includes('/lines')?page([line]):path.includes('/values/')?{text:'',encoding:'text',offset:0,next_url:null,next_offset:null}:page([citation()])))))
 render(<CaseSources {...props}/>)
 await screen.findByText('OWN-LINE');await userEvent.click(screen.getByRole('button',{name:'View cited source values'}))
 await userEvent.click(await screen.findByRole('button',{name:'Show quoted value'}))
 expect(await screen.findByText('(Empty source value)')).toBeVisible()
})

it('walks forward twice and back twice through check pages without skipping a page',async()=>{
 const urls=[base+'/explanation',base+'/explanation?cursor=one',base+'/explanation?cursor=two']
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>{const n=urls.indexOf(path);return new Response(JSON.stringify(explanation([finding({compared:{shortfall:String(n+1)}})],urls[n+1]??null)))}))
 render(<MemoryRouter><Analysis org={org} caseId={id} analysisId={a} batchId={id} unauthorized={()=>{}}/></MemoryRouter>)
 await screen.findByRole('row',{name:'Quantity shortfall 1'})
 for(const n of [2,3]){await userEvent.click(screen.getByRole('button',{name:'More checks'}));expect(await screen.findByRole('row',{name:'Quantity shortfall '+n})).toBeVisible()}
 for(const n of [2,1]){await userEvent.click(screen.getByRole('button',{name:'Previous checks'}));expect(await screen.findByRole('row',{name:'Quantity shortfall '+n})).toBeVisible()}
 expect(screen.queryByRole('button',{name:'Previous checks'})).not.toBeInTheDocument()
})

it('walks forward twice and back twice through grouped source pages',async()=>{
 const refs=Array.from({length:21},(_,n)=>citation('aaaaaaaa-aaaa-4aaa-8aaa-'+String(n).padStart(12,'0'),id,{record_number:n+2}))
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>new Response(JSON.stringify(page(path.includes('/lines')?[line]:refs)))))
 render(<CaseSources {...props}/>)
 await screen.findByText('OWN-LINE');await userEvent.click(screen.getByRole('button',{name:'View cited source values'}))
 await screen.findByText('Source page 1 of 3 in this block')
 for(const n of [2,3]){await userEvent.click(screen.getByRole('button',{name:'Next source page'}));expect(screen.getByText(`Source page ${n} of 3 in this block`)).toBeVisible()}
 for(const n of [2,1]){await userEvent.click(screen.getByRole('button',{name:'Previous source page'}));expect(screen.getByText(`Source page ${n} of 3 in this block`)).toBeVisible()}
 expect(screen.getByRole('button',{name:'Previous source page'})).toBeDisabled()
})

it('keeps PO order-limit copy free of receipt shortfalls and technical headings below card titles',()=>{
 render(<MemoryRouter><CheckCard finding={finding({check_type:'po_quantity_ceiling',compared:{confirmed_demand:'60',limit:'50',shortfall:'10'}})}/></MemoryRouter>)
 const card=screen.getByRole('article',{name:'Ordered quantity check'})
 expect(card).not.toHaveTextContent(/shortfall/i)
 expect(within(card).getByRole('row',{name:'Quantity above the PO order limit 10'})).toBeVisible()
 expect(screen.getByRole('heading',{name:'Ordered quantity check',level:4})).toBeVisible()
 expect(screen.getByRole('heading',{name:'Technical details',level:5})).toBeVisible()
})

it('moves focus to the source heading at both local pagination edges',async()=>{
 const refs=Array.from({length:11},(_,n)=>citation('aaaaaaaa-aaaa-4aaa-8aaa-'+String(n).padStart(12,'0'),id,{record_number:n+2}))
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>new Response(JSON.stringify(page(path.includes('/lines')?[line]:refs)))))
 render(<CaseSources {...props}/>)
 await screen.findByText('OWN-LINE');await userEvent.click(screen.getByRole('button',{name:'View cited source values'}))
 const heading=await screen.findByRole('heading',{name:'Cited source values'})
 await userEvent.click(screen.getByRole('button',{name:'Next source page'}))
 expect(screen.getByRole('button',{name:'Next source page'})).toBeDisabled();expect(heading).toHaveFocus()
 await userEvent.click(screen.getByRole('button',{name:'Previous source page'}))
 expect(screen.getByRole('button',{name:'Previous source page'})).toBeDisabled();expect(heading).toHaveFocus()
})

it('moves focus to the source heading when the final block controls disappear',async()=>{
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>{
  if(path.includes('/lines'))return new Response(JSON.stringify(page([line])))
  const n=Number(new URL(path,'http://local').searchParams.get('cursor')??0)
  return new Response(JSON.stringify(page([citation('aaaaaaaa-aaaa-4aaa-8aaa-'+String(n).padStart(12,'0'),id,{record_number:n+2})],{next_cursor:n<11?String(n+1):null,next_url:n<11?base+'/citations?cursor='+(n+1):null})))
 }))
 render(<CaseSources {...props}/>)
 await screen.findByText('OWN-LINE');await userEvent.click(screen.getByRole('button',{name:'View cited source values'}))
 const heading=await screen.findByRole('heading',{name:'Cited source values'})
 for(const row of [7,12]){
  await userEvent.click(screen.getByRole('button',{name:'More source references'}))
  await screen.findByText(`CSV row ${row} · Column: unit_price`);expect(heading).toHaveFocus()
 }
 expect(screen.queryByRole('button',{name:'More source references'})).not.toBeInTheDocument()
 for(const row of [7,2]){
  await userEvent.click(screen.getByRole('button',{name:'Previous reference block'}))
  await screen.findByText(`CSV row ${row} · Column: unit_price`);expect(heading).toHaveFocus()
 }
 expect(screen.queryByRole('button',{name:'Previous reference block'})).not.toBeInTheDocument()
})

it('moves focus to the checks heading after forward and backward page loads',async()=>{
 const urls=[base+'/explanation',base+'/explanation?cursor=one',base+'/explanation?cursor=two']
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>{const n=urls.indexOf(path);return new Response(JSON.stringify(explanation([finding({compared:{shortfall:String(n+1)}})],urls[n+1]??null)))}))
 render(<MemoryRouter><Analysis org={org} caseId={id} analysisId={a} batchId={id} unauthorized={()=>{}}/></MemoryRouter>)
 await screen.findByRole('row',{name:'Quantity shortfall 1'})
 const heading=screen.getByRole('heading',{name:'Reconciliation checks'})
 expect(heading).not.toHaveFocus()
 for(const n of [2,3]){await userEvent.click(screen.getByRole('button',{name:'More checks'}));await screen.findByRole('row',{name:'Quantity shortfall '+n});expect(heading).toHaveFocus()}
 expect(screen.queryByRole('button',{name:'More checks'})).not.toBeInTheDocument()
 for(const n of [2,1]){await userEvent.click(screen.getByRole('button',{name:'Previous checks'}));await screen.findByRole('row',{name:'Quantity shortfall '+n});expect(heading).toHaveFocus()}
 expect(screen.queryByRole('button',{name:'Previous checks'})).not.toBeInTheDocument()
})

it('moves focus to the line heading when line-page controls disappear',async()=>{
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>{
  const n=new URL(path,'http://local').searchParams.has('cursor')?1:0
  return new Response(JSON.stringify(page([{...line,item_code:'LINE-'+n}],{next_cursor:n===0?'one':null,next_url:n===0?base+'/lines?cursor=one':null})))
 }))
 render(<CaseSources {...props}/>)
 await screen.findByText('LINE-0')
 await userEvent.click(screen.getByRole('button',{name:'More invoice lines'}))
 await screen.findByText('LINE-1');expect(screen.getByRole('heading',{name:'Current invoice lines'})).toHaveFocus()
 expect(screen.queryByRole('button',{name:'More invoice lines'})).not.toBeInTheDocument()
 await userEvent.click(screen.getByRole('button',{name:'Previous invoice lines'}))
 await screen.findByText('LINE-0');expect(screen.getByRole('heading',{name:'Current invoice lines'})).toHaveFocus()
 expect(screen.queryByRole('button',{name:'Previous invoice lines'})).not.toBeInTheDocument()
})

it.each(['checks','sources'])('does not steal focus after the reader tabs away during %s pagination',async kind=>{
 let release!:(r:Response)=>void;let hold=false
 vi.stubGlobal('fetch',vi.fn((path:string)=>{
  if(hold)return new Promise<Response>(r=>{release=r})
  const n=Number(new URL(path,'http://local').searchParams.get('cursor')??0)
  const body=path.includes('/explanation')?explanation([finding()],base+'/explanation?cursor=1'):path.includes('/lines')?page([line]):page([citation('aaaaaaaa-aaaa-4aaa-8aaa-'+String(n).padStart(12,'0'),id,{record_number:n+2})],{next_cursor:String(n+1),next_url:base+'/citations?cursor='+(n+1)})
  return Promise.resolve(new Response(JSON.stringify(body)))
 }))
 render(<MemoryRouter>{kind==='checks'?<Analysis org={org} caseId={id} analysisId={a} batchId={id} unauthorized={()=>{}}/>:<CaseSources {...props}/>}<button>Elsewhere</button></MemoryRouter>)
 if(kind==='sources'){
  await screen.findByText('OWN-LINE');await userEvent.click(screen.getByRole('button',{name:'View cited source values'}))
 }
 const control=await screen.findByRole('button',{name:kind==='checks'?'More checks':'More source references'})
 hold=true;await userEvent.click(control)
 const elsewhere=screen.getByRole('button',{name:'Elsewhere'})
 for(let n=0;n<5&&globalThis.document.activeElement!==elsewhere;n++)await userEvent.tab()
 expect(elsewhere).toHaveFocus()
 await act(async()=>release(new Response(JSON.stringify(kind==='checks'?explanation([finding()]):page([citation(b,id,{record_number:8})])))))
 await waitFor(()=>expect(screen.queryByText(kind==='checks'?'Loading reconciliation checks…':'Loading case evidence…')).not.toBeInTheDocument())
 expect(screen.getByRole('button',{name:'Elsewhere'})).toHaveFocus()
})
