import {afterEach,expect,it,vi} from 'vitest'
import {render,screen,within} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {MemoryRouter} from 'react-router'
import {Analysis} from './Analysis'
import {checkTitle,comparisonRows,type Finding} from './checkPresentation'
import {org,id} from './fixtures.test-support'
const a='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',b='bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb'
const prefix=`/api/v1/organizations/${org}/cases/${id}`
const make=(overrides:Partial<Finding>={}):Finding=>({id:a,sentence:`Technical evidence for ${id}.`,sentence_url:`${prefix}/values/explanations/${a}`,incomplete:false,check_type:'unit_price_vs_po',result:'fail',scope:'line',compared:{invoice_price:'105',po_price:'100',price_variance:'200'},...overrides})
function open(items:Finding[],current=true,next_url:string|null=null){vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify({organization_id:org,case_id:id,analysis_id:a,current,items,next_url}))));return render(<MemoryRouter><Analysis org={org} caseId={id} analysisId={a} batchId={id} currency="USD" unauthorized={vi.fn()}/></MemoryRouter>)}
afterEach(()=>vi.unstubAllGlobals())
it('uses readable titles and source-specific comparison names',()=>{
 expect(checkTitle(make())).toBe('Invoice price vs. PO price')
 expect(checkTitle(make({check_type:'po_line_link'}))).toBe('Purchase order line match')
 expect(comparisonRows(make({check_type:'receipt_coverage',compared:{limit:'30'}}))[0].label).toBe('Eligible quantity received')
 expect(comparisonRows(make({check_type:'po_quantity_ceiling',compared:{limit:'60'}}))[0].label).toBe('PO quantity ordered')
})
it('puts attention first, collapses passes and retains exact decimal strings',async()=>{
 open([make({id:b,sentence_url:`${prefix}/values/explanations/${b}`,result:'pass',check_type:'supplier_identity'}),make({compared:{invoice_price:'9007199254740993.012345',po_price:'100',price_variance:'200'}})])
 expect(await screen.findByRole('heading',{name:'Needs attention'})).toBeVisible()
 expect(screen.getByRole('row',{name:'Invoice unit price 9007199254740993.012345 USD'})).toBeVisible()
 expect(screen.queryByRole('heading',{name:'Supplier match'})).not.toBeInTheDocument()
 expect(screen.queryByText(`Technical evidence for ${id}.`)).not.toBeInTheDocument()
 await userEvent.click(screen.getByRole('button',{name:'Passed checks (1 on this page)'}))
 expect(await screen.findByRole('heading',{name:'Supplier match'})).toBeVisible()
})
it('keeps raw explanation available only under explicit technical details',async()=>{
 open([make()]);await screen.findByRole('heading',{name:'Invoice price vs. PO price'})
 await userEvent.click(screen.getByRole('button',{name:'Technical details: Invoice price vs. PO price'}))
 expect(await screen.findByText(`Technical evidence for ${id}.`)).toBeVisible()
})
it('preserves unavailable quantities and never turns an omitted shortfall into zero',async()=>{
 open([make({check_type:'receipt_coverage',result:'unable_to_evaluate',compared:{limit:null,shortfall:null}})])
 const table=await screen.findByRole('table',{name:'Goods received check comparison'})
 expect(within(table).getByRole('row',{name:'Quantity shortfall Not available'})).toBeVisible()
 expect(within(table).queryByText('0')).not.toBeInTheDocument()
 expect(comparisonRows(make({result:'pass',compared:{shortfall:null}}))).toEqual([])
})
it('labels shared PO-line demand, links duplicate candidates and does not claim rejection',async()=>{
 open([make({check_type:'duplicate_detection',scope:'invoice',compared:{candidate_case_ids:b}}),make({id:b,sentence_url:`${prefix}/values/explanations/${b}`,check_type:'receipt_coverage',scope:'po_line',compared:{confirmed_demand:'60',limit:'30',shortfall:'30'}})])
 expect(await screen.findByRole('link',{name:'View possible duplicate 1'})).toHaveAttribute('href','/review/'+b)
 expect(screen.getByText(/neither invoice has been rejected/)).toBeVisible()
 expect(screen.getByText(/Count a shared quantity shortfall once/)).toBeVisible()
 expect(screen.getByRole('row',{name:'Quantity shortfall 30'})).toBeVisible()
 expect(screen.queryByText(b)).not.toBeInTheDocument()
})
it('distinguishes invoice and shared PO scope for checks with the same title',async()=>{
 open([make({check_type:'receipt_coverage'}),make({id:b,sentence_url:`${prefix}/values/explanations/${b}`,check_type:'receipt_coverage',scope:'po_line'})])
 const cards=await screen.findAllByRole('article',{name:'Goods received check'})
 expect(within(cards[0]).getByText('Invoice line',{exact:true})).toBeVisible()
 expect(within(cards[1]).getByText('Shared PO line',{exact:true})).toBeVisible()
})
it('sorts checks consistently within a page without implying later pages passed',async()=>{
 open([make({id:b,sentence_url:`${prefix}/values/explanations/${b}`,check_type:'receipt_coverage'}),make()],true,prefix+'/explanation?cursor=next&limit=25')
 await screen.findByRole('heading',{name:'Needs attention'})
 expect(screen.getAllByRole('article').map(x=>x.getAttribute('aria-label'))).toEqual(['Invoice price vs. PO price','Goods received check'])
 expect(screen.getByText(/More checks may need attention/)).toBeVisible()
})
it('does not apply current-invoice currency to a historical result',async()=>{
 open([make()],false);await screen.findByText(/Historical analysis/)
 expect(screen.getByRole('row',{name:'Invoice unit price 105'})).toBeVisible()
 expect(screen.queryByText('105 USD')).not.toBeInTheDocument()
})
it('refuses a cross-case or external continuation before it can be followed',async()=>{
 open([make()],true,`https://elsewhere.test/${id}`)
 expect(await screen.findByRole('alert')).toHaveTextContent('could not be loaded')
 expect(screen.queryByRole('button',{name:'More checks'})).not.toBeInTheDocument()
})
it('clears accepted checks when technical-fragment access is revoked',async()=>{
 const fetcher=vi.fn(async(path:string)=>new Response(JSON.stringify(path.includes('/values/')?{}:{organization_id:org,case_id:id,analysis_id:a,current:true,items:[make({incomplete:true})],next_url:null}),{status:path.includes('/values/')?403:200}));vi.stubGlobal('fetch',fetcher)
 render(<MemoryRouter><Analysis org={org} caseId={id} analysisId={a} batchId={id} unauthorized={vi.fn()}/></MemoryRouter>)
 await userEvent.click(await screen.findByRole('button',{name:'Technical details: Invoice price vs. PO price'}))
 await userEvent.click(await screen.findByRole('button',{name:'Read full explanation'}))
 expect(await screen.findByRole('alert')).toHaveTextContent('could not be loaded')
 expect(screen.queryByRole('article')).not.toBeInTheDocument()
})
it('rejects malformed presentation metadata instead of crashing a check card',async()=>{
 open([make({scope:{unexpected:'object'} as unknown as string})])
 expect(await screen.findByRole('alert')).toHaveTextContent('could not be loaded')
 expect(screen.queryByRole('article')).not.toBeInTheDocument()
})
