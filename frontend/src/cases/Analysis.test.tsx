import {afterEach,expect,it,vi} from 'vitest'
import {render,screen} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {MemoryRouter} from 'react-router'
import {Analysis} from './Analysis'
import {org,id} from './fixtures.test-support'
const other='bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb'
const analysis='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'
const base=`/api/v1/organizations/${org}/cases/${id}`
const finding={id:analysis,sentence:'Receipt coverage could not be evaluated. Required evidence is missing.',incomplete:false,sentence_url:`${base}/values/explanations/${analysis}`,check_type:'receipt_coverage',result:'unable_to_evaluate',compared:{eligible_receipts:null}}
const body=()=>({organization_id:org,case_id:id,analysis_id:analysis,current:true,items:[finding],next_url:null})
afterEach(()=>vi.unstubAllGlobals())
function open(unauthorized=vi.fn()){return render(<MemoryRouter><Analysis org={org} caseId={id} analysisId={analysis} batchId={id} unauthorized={unauthorized}/></MemoryRouter>)}
it('shows real grounded checks, unknown amounts and source navigation without reviewer mutations',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify(body()))))
 open();expect(await screen.findByText(/not enough validated information/)).toBeVisible();await userEvent.click(screen.getByRole('button',{name:'Technical details: Goods received check'}));expect(await screen.findByText(finding.sentence)).toBeVisible()
 expect(screen.getByText('Unable to evaluate')).toBeVisible();expect(screen.getByRole('row',{name:'Eligible quantity received Not available'})).toBeVisible()
 expect(screen.getByRole('link',{name:'View source evidence'})).toHaveAttribute('href',`/batches/${id}`)
 expect(screen.queryByRole('button',{name:/approve|resolve|reject/i})).not.toBeInTheDocument()
})
it('distinguishes a historical result from current clearance',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify({...body(),current:false}))))
 open();expect(await screen.findByText(/Historical analysis/)).toBeVisible()
})
it('rejects foreign or malformed pages and preserves no foreign prose',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify({...body(),organization_id:other,items:[{...finding,sentence:'Foreign evidence'}]}))))
 open();expect(await screen.findByRole('alert')).toHaveTextContent('could not be loaded')
 expect(screen.queryByText('Foreign evidence')).not.toBeInTheDocument()
})
it('uses bounded pages and can read an entire long shared explanation',async()=>{
 const user=userEvent.setup();let requestCount=0
 const fetcher=vi.fn(async(path:string)=>{
  requestCount++
  if(path.includes('/values/explanations/'))return new Response(JSON.stringify({text:'Complete shared explanation.',offset:0,next_url:null,next_offset:null}))
  return new Response(JSON.stringify({...body(),items:[{...finding,incomplete:true}]}))
 });vi.stubGlobal('fetch',fetcher)
 open();await user.click(await screen.findByRole('button',{name:'Technical details: Goods received check'}));await user.click(await screen.findByRole('button',{name:'Read full explanation'}))
 expect(await screen.findByText('Complete shared explanation.')).toBeVisible();expect(requestCount).toBe(2)
})
it('expires the session only on a real unauthorized response',async()=>{
 const end=vi.fn();vi.stubGlobal('fetch',vi.fn(async()=>new Response('{}',{status:401})))
 open(end);await screen.findByRole('alert');expect(end).toHaveBeenCalledOnce()
})
