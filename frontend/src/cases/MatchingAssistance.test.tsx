import {afterEach,expect,it,vi} from 'vitest'
import {render,screen,within} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {MatchingAssistance} from './MatchingAssistance'
import {org,id} from './fixtures.test-support'
const analysis='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'
const source={document_id:id,source_record_id:id,location:{kind:'csv',record:2,column:'supplier_name'},excerpt:'Synthetic Supply',incomplete:false,content_url:`/api/v1/organizations/${org}/documents/${id}/content`}
const advice={relation:'supplier',source:'invoice',target_id:id,disposition:'suggestion',hypothesis:'Model hypothesis: possible supplier alias.',uncertainty:'unconfirmed',references:[source]}
const body=()=>({organization_id:org,case_id:id,analysis_id:analysis,current:true,state:'suggested',failure_code:null,requested_model:'offline-test-model',returned_model:'offline-test-model',call_count:3,items:[advice],next_cursor:null,next_url:null})
afterEach(()=>vi.unstubAllGlobals())
function open(){return render(<MatchingAssistance org={org} caseId={id} batchId={id} analysisId={analysis} unauthorized={vi.fn()}/>)}
it('previews the cited CSV row in the case and offers a separate download',async()=>{
 const document={id,organization_id:org,batch_id:id,batch_name:'Batch',filename:'suppliers.csv',created_at:'2026-11-19T00:00:00Z',state:'finalized',byte_count:100,ordinal:0,failure_code:null,validation:null,normalization:null,disposition:'included'}
 const csv='supplier_name,notes\r\n"Other,\r\nSupplier",Before\r\nSynthetic Supply,"Office ""A"", Boston"'
 const cited={...source,location:{...source.location,record:3}}
 const otherCitation={...cited,location:{...cited.location,column:'notes'},excerpt:'Office "A", Boston'}
 const fetcher=vi.fn(async(path:string)=>path===source.content_url
  ?new Response(csv,{headers:{'Content-Type':'text/csv','Content-Disposition':'attachment; filename="suppliers.csv"','Content-Length':String(new TextEncoder().encode(csv).length)}})
  :new Response(JSON.stringify(path.includes('/documents?')?{items:[document],next_cursor:null}:{...body(),items:[
   {...advice,references:[cited]},
   {...advice,relation:'po',references:[cited,otherCitation]},
  ]})))
 vi.stubGlobal('Blob',(await new Response().blob()).constructor);vi.stubGlobal('fetch',fetcher);open()
 const card=within(await screen.findByRole('article',{name:'Supplier'}))
 expect(card.getByText('Unconfirmed')).toBeVisible()
 expect(card.getByText('Possible match: Synthetic Supply')).toBeVisible()
 const evidence=within(screen.getByRole('table',{name:'Cited values by source'}))
 expect(await evidence.findByText('suppliers.csv')).toBeVisible()
 expect(evidence.getByRole('link',{name:'Download CSV'})).toHaveAttribute('href',source.content_url)
 expect(evidence.getAllByRole('columnheader')).toHaveLength(2)
 expect(evidence.getAllByText('Synthetic Supply')).toHaveLength(1)
 expect(evidence.getByText('Office "A", Boston')).toBeVisible()
 expect(fetcher.mock.calls.map(([path])=>path)).not.toContain(source.content_url)
 const quickLook=evidence.getByRole('button',{name:'Quick look: suppliers.csv, row 3'})
 await userEvent.click(quickLook)
 const dialog=within(await screen.findByRole('dialog',{name:'suppliers.csv'}))
 expect(dialog.getByText('CSV row 3')).toBeVisible()
 const row=within(await dialog.findByRole('table',{name:'All fields in CSV row 3'}))
 expect(row.getAllByText('Cited field')).toHaveLength(2)
 expect(row.getByText('Synthetic Supply')).toBeVisible()
 expect(row.getByText('Office "A", Boston')).toBeVisible()
 expect(row.queryByText('Before')).not.toBeInTheDocument()
 await userEvent.click(dialog.getByRole('button',{name:'Close'}))
 expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
 expect(quickLook).toHaveFocus()
 expect(screen.getByText(/3 provider calls recorded/)).not.toBeVisible()
 await userEvent.click(screen.getByText('AI usage details'))
 expect(screen.getByText(/3 provider calls recorded/)).toBeVisible()
 expect(screen.getByText('Returned model: offline-test-model')).toBeVisible()
 expect(screen.queryByRole('button',{name:/confirm|approve|resolve/i})).not.toBeInTheDocument()
})
it.each([['abstained','No match suggested. The available evidence was insufficient.'],['not_needed','Exact matches found. AI matching was not needed.'],['disabled','AI matching was off for this analysis.'],['unavailable','AI matching was unavailable.'],['failed','AI matching failed. The rule-based results are still available.']])('shows the actual %s state',async(state,label)=>{
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify({...body(),state,items:[],failure_code:state==='failed'?'matching_provider_unavailable':null}))));open()
 expect(await screen.findByText(label)).toBeVisible()
 if(state==='failed'){
  await userEvent.click(screen.getByText('AI usage details'))
  expect(screen.getByText('Failure: Matching provider unavailable')).toBeVisible()
 }
})
it('does not turn different cited PO numbers into a single suggested value',async()=>{
 const references=['PO-1','PO-2'].map((excerpt,i)=>({...source,location:{...source.location,record:i+2,column:'po_number'},excerpt}))
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify({...body(),items:[{...advice,relation:'po',references}]}))));open()
 const card=within(await screen.findByRole('article',{name:'Purchase order'}))
 expect(card.getByText('Possible purchase order reference.')).toBeVisible()
 expect(card.queryByText(/Possible match:/)).not.toBeInTheDocument()
 const evidence=within(screen.getByRole('table',{name:'Cited values by source'}))
 const comparison=evidence.getByRole('row',{name:'PO number PO-1 PO-2'})
 expect(comparison).toBeVisible()
 expect(evidence.getAllByRole('columnheader')).toHaveLength(3)
 expect(evidence.getAllByRole('link',{name:'Download CSV'})[0]).toHaveAttribute('href',source.content_url)
})
it('keeps the cited excerpt visible when the original cannot be previewed',async()=>{
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>path===source.content_url?new Response(null,{status:403}):new Response(JSON.stringify(body()))));open()
 await userEvent.click(await screen.findByRole('button',{name:/Quick look/}))
 const dialog=within(await screen.findByRole('dialog'))
 expect(await dialog.findByRole('alert')).toHaveTextContent('could not be previewed')
 expect(dialog.getByText('Supplier name: Synthetic Supply')).toBeVisible()
 expect(dialog.queryByRole('table')).not.toBeInTheDocument()
})
it('labels stale advice as historical',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify({...body(),current:false}))));open()
 expect(await screen.findByRole('alert')).toHaveTextContent('Historical suggestion')
})
it.each(['foreign','source_link','state','continuation'])('rejects unsafe %s responses',async(kind)=>{
 const value=body()
 if(kind==='foreign')value.organization_id=id
 if(kind==='source_link')value.items=[{...advice,references:[{...source,content_url:'https://foreign.example/evidence'}]}]
 if(kind==='state')value.state='approved'
 const changed=kind==='continuation'?{...value,next_cursor:'x',next_url:'https://foreign.example/cases?cursor=x'}:value
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify(changed))));open()
 expect(await screen.findByRole('alert')).toHaveTextContent('could not be loaded')
 expect(screen.queryByText('Synthetic Supply')).not.toBeInTheDocument()
})

it.each([7,8])('renders an accepted expanded-profile result with %s calls',async(call_count)=>{
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify({...body(),call_count}))));open()
 expect(await screen.findByText('Unconfirmed')).toBeVisible()
 await userEvent.click(screen.getByText('AI usage details'))
 expect(screen.getByText(new RegExp(`${call_count} provider calls recorded`))).toBeVisible()
})
it('rejects a call count beyond the supported eight-call profile',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify({...body(),call_count:9}))));open()
 expect(await screen.findByRole('alert')).toHaveTextContent('could not be loaded')
 expect(screen.queryByText('Unconfirmed')).not.toBeInTheDocument()
})
