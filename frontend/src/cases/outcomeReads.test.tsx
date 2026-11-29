import {afterEach,expect,it,vi} from 'vitest'
import {act,render,screen,within} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {MemoryRouter} from 'react-router'
import {Analysis} from './Analysis'
import {parseOutcomes} from './outcomeReads'
import {outcomes,org,id,row} from './fixtures.test-support'
import type {CaseDetail} from './api'
import type {Finding} from './checkPresentation'
const a='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',b='bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb'
const base=`/api/v1/organizations/${org}/cases/${id}`
const f:Finding={id:a,check_type:'unit_price_vs_po',result:'fail',scope:'line',sentence:'Grounded comparison.',sentence_url:`${base}/values/explanations/${a}`,incomplete:false,compared:{invoice_price:'105.000001'}}
const parse=(v:unknown)=>parseOutcomes(v,org,id,a)
afterEach(()=>vi.unstubAllGlobals())
it.each([
 {projection_version:'unknown'}, {organization_id:b}, {analysis_id:b}, {input_revision:'0'}, {resolution_observation:'bad'},
 {coverage_available:false}, {totals:{reported:'0'}}, {next_url:'https://foreign.invalid',next_cursor:'x'},
 {items:[{...outcomes([f]).items[0],display_state:'passed'}]},
 {items:[{...outcomes([f]).items[0],display_state:'human_resolved',issue_category:'business',decision_id:b,receipt_url:'https://foreign.invalid'}]},
 {items:[{...outcomes([f]).items[0],sentence_url:base+'/values/explanations/'+b}]},
])('rejects malformed or mismatched public metadata %#',extra=>expect(()=>parse({...outcomes([f]),...extra})).toThrow())
it('keeps human resolutions distinct from deterministic passes and links the exact receipt',async()=>{
 const resolved={...f,display_state:'human_resolved' as const,issue_category:'business',decision_id:b,receipt_url:base+'/decisions/'+b}
 const data=outcomes([resolved,{...f,id:b,sentence_url:base+'/values/explanations/'+b,result:'pass'}])
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify(data))))
 render(<MemoryRouter><Analysis org={org} caseId={id} analysisId={a} batchId={id} unauthorized={()=>{}}/></MemoryRouter>)
 expect(await screen.findByText('1 of 2 reported checks passed')).toBeVisible()
 expect(screen.getByText('Human-resolved')).toBeVisible()
 expect(screen.getByText(/Recorded result: failed/)).toBeVisible()
 expect(screen.getByRole('link',{name:'View resolution receipt'})).toHaveAttribute('href',base+'/decisions/'+b)
 expect(screen.getAllByRole('article').map(x=>within(x).getByRole('heading',{level:4}).textContent)).toHaveLength(2)
})
it('retains an explicit unavailable denominator and execution limitation without inventing explanation',async()=>{
 const data=outcomes([{...f,result:null,execution_state:'processing_failed'}],{coverage_available:false,coverage_reason:'identity_unavailable',totals:Object.fromEntries(['reported','applicable','passed','review_needed','not_evaluated','human_resolved','not_applicable'].map(k=>[k,null]))})
 data.items[0].sentence=null as unknown as string;data.items[0].sentence_url=null as unknown as string
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify(data))))
 render(<MemoryRouter><Analysis org={org} caseId={id} analysisId={a} batchId={id} unauthorized={()=>{}}/></MemoryRouter>)
 expect(await screen.findByText('Reported-check totals unavailable')).toBeVisible()
 expect(screen.getByText(/Not evaluated: processing failed/)).toBeVisible()
 expect(screen.getByText('Explanation unavailable for this reported check.')).toBeVisible()
 expect(screen.queryByText('Passed',{exact:true})).not.toBeInTheDocument()
})
it('shows current price and receipt issues before checks, then drops the fixed price issue after rerun',async()=>{
 const price={...f,line_id:id,compared:{invoice_price:'105',po_price:'100',price_variance:'300'}}
 const receipt:Finding={...f,id:b,sentence_url:base+'/values/explanations/'+b,check_type:'receipt_coverage',scope:'po_line',compared:{confirmed_demand:'60',limit:'50',shortfall:'10'}}
 let result=outcomes([price,receipt])
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify(result))))
 const view=(analysisId:string)=><MemoryRouter><Analysis key={analysisId} org={org} caseId={id} analysisId={analysisId} batchId={id} currency="USD" canCorrect invoice={{...row(),accepted_analysis:{id:analysisId,current:true}} as CaseDetail} unauthorized={()=>{}}/></MemoryRouter>
 const {rerender}=render(view(a))
 const next=within(screen.getByRole('region',{name:'Review next'}))
 expect(await next.findByText('2 checks need attention')).toBeVisible()
 expect(next.getByText('Total price variance: 300 USD')).toBeVisible()
 expect(next.getByText('Quantity shortfall: 10')).toBeVisible()
 expect(next.getAllByRole('button',{name:'Review correction options'})).toHaveLength(1)
 const checks=screen.getByRole('button',{name:'Reconciliation checks'})
 expect(checks).toHaveAttribute('aria-expanded','false')
 await userEvent.click(next.getByRole('button',{name:'Inspect Invoice price vs. PO price'}))
 expect(checks).toHaveAttribute('aria-expanded','true')
 expect(await screen.findByRole('article',{name:'Invoice price vs. PO price'})).toHaveFocus()
 result=outcomes([receipt,{...price,result:'pass'}],{analysis_id:b})
 rerender(view(b))
 const current=within(screen.getByRole('region',{name:'Review next'}))
 expect(await current.findByText('1 check needs attention')).toBeVisible()
 expect(current.queryByText('Total price variance: 300 USD')).not.toBeInTheDocument()
 expect(current.getByText('Quantity shortfall: 10')).toBeVisible()
 expect(current.queryByRole('button',{name:'Review correction options'})).not.toBeInTheDocument()
})
it.each([
 ['an editable header field', 'input_validation', 'field', 'po_number', false, true],
 ['an editable line quantity', 'input_validation', 'field', 'quantity', true, true],
 ['an editable line unit price', 'input_validation', 'field', 'unit_price', true, true],
 ['an unsupported line field', 'input_validation', 'field', 'source_invoice_record_id', true, false],
 ['an unrecognized subject', 'input_validation', 'field', null, false, false],
 ['a reference validation issue', 'input_validation', 'reference', 'po_number', false, false],
 ['a generic required-fields issue', 'required_fields', 'invoice', null, false, false],
] as const)('offers correction options only for a supported target: %s',async(_name,checkType,scope,field,hasSourceRecord,offers)=>{
 // The persisted field outcome has no line ID, even when its subject names a source record.
 const subject=hasSourceRecord ? `${id}:records.${b}` : id
 const check:Finding={...f,check_type:checkType,scope,line_id:null,sentence:field?`Input validation failed for ${subject}.${field}. Findings: required_field_blocked.`:''}
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify(outcomes([check])))))
 const invoice={...row(),accepted_analysis:{id:a,current:true}} as CaseDetail
 render(<MemoryRouter><Analysis org={org} caseId={id} analysisId={a} batchId={id} invoice={invoice} canCorrect unauthorized={()=>{}}/></MemoryRouter>)
 const next=within(screen.getByRole('region',{name:'Review next'}))
 await next.findByText('1 check needs attention')
 expect(!!next.queryByRole('button',{name:'Review correction options'})).toBe(offers)
})
it.each([403,409,503])('discards the entire observation after continuation failure %i',async status=>{
 const first=outcomes([f],{next_url:base+'/check-outcomes?limit=25&cursor=next'})
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>new Response(JSON.stringify(path.includes('?')?{}:first),{status:path.includes('?')?status:200})))
 render(<MemoryRouter><Analysis org={org} caseId={id} analysisId={a} batchId={id} unauthorized={()=>{}}/></MemoryRouter>)
 await userEvent.click(await screen.findByRole('button',{name:'More checks'}))
 expect(await screen.findByRole('alert')).toHaveTextContent('could not be loaded')
 expect(screen.queryByRole('article')).not.toBeInTheDocument()
 expect(screen.queryByText('0 of 1 reported checks passed')).not.toBeInTheDocument()
})
it('excludes not-applicable checks without converting them to passes',async()=>{
 const data=outcomes([{...f,result:'not_applicable'}])
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify(data))))
 render(<MemoryRouter><Analysis org={org} caseId={id} analysisId={a} batchId={id} unauthorized={()=>{}}/></MemoryRouter>)
 expect(await screen.findByText('No applicable reported checks')).toBeVisible()
 expect(screen.getByText('Not applicable',{exact:true})).toBeVisible()
 expect(screen.queryByText('Passed',{exact:true})).not.toBeInTheDocument()
})
it('does not restore a late response after changing the case scope',async()=>{
 let release!:(r:Response)=>void
 const nextBase=`/api/v1/organizations/${org}/cases/${b}`
 const next=outcomes([{...f,compared:{invoice_price:'200.00'},sentence_url:nextBase+'/values/explanations/'+a}],{case_id:b})
 next.items[0].citations_url=nextBase+'/citations'
 vi.stubGlobal('fetch',vi.fn((path:string)=>path.startsWith(base+'/check-outcomes')?new Promise<Response>(r=>{release=r}):Promise.resolve(new Response(JSON.stringify(next)))))
 const ui=render(<MemoryRouter><Analysis key={id} org={org} caseId={id} analysisId={a} batchId={id} unauthorized={()=>{}}/></MemoryRouter>)
 ui.rerender(<MemoryRouter><Analysis key={b} org={org} caseId={b} analysisId={a} batchId={id} unauthorized={()=>{}}/></MemoryRouter>)
 expect(await screen.findByText('200.00')).toBeVisible()
 await act(async()=>{release(new Response(JSON.stringify(outcomes([{...f,compared:{invoice_price:'999.00'}}]))));await new Promise(resolve=>setTimeout(resolve,0))})
 await vi.waitFor(()=>expect(screen.queryByText('999.00')).not.toBeInTheDocument())
 expect(screen.getByText('200.00')).toBeVisible()
})
