import {afterEach,expect,it,vi} from 'vitest'
import {render,screen} from '@testing-library/react'
import {MatchingAssistance} from './MatchingAssistance'
import {org,id} from './fixtures.test-support'
const analysis='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'
const source={document_id:id,source_record_id:id,location:{kind:'csv',record:1,column:'supplier_name'},excerpt:'Synthetic Supply',incomplete:false,content_url:`/api/v1/organizations/${org}/documents/${id}/content`}
const advice={relation:'supplier',source:'invoice',target_id:id,disposition:'suggestion',hypothesis:'Model hypothesis: possible supplier alias.',uncertainty:'unconfirmed',references:[source]}
const body=()=>({organization_id:org,case_id:id,analysis_id:analysis,current:true,state:'suggested',failure_code:null,requested_model:'offline-test-model',returned_model:'offline-test-model',call_count:3,items:[advice],next_cursor:null,next_url:null})
afterEach(()=>vi.unstubAllGlobals())
function open(){return render(<MatchingAssistance org={org} caseId={id} analysisId={analysis} unauthorized={vi.fn()}/>)}
it('shows unconfirmed assistance, uncertainty, actual model participation and authorized source links',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify(body()))));open()
 expect(await screen.findByText('Live matching suggestion')).toBeVisible()
 expect(screen.getByText('Supplier: Unconfirmed suggestion')).toBeVisible()
 expect(screen.getByText('Uncertainty: unconfirmed')).toBeVisible()
 expect(screen.getByText(/3 provider calls recorded/)).toBeVisible()
 expect(screen.getByRole('link',{name:'Open supporting source 1'})).toHaveAttribute('href',source.content_url)
 expect(screen.queryByRole('button',{name:/confirm|approve|resolve/i})).not.toBeInTheDocument()
})
it.each([['abstained','Live investigation abstained'],['not_needed','Exact matches — live assistance not needed'],['disabled','Deterministic analysis'],['unavailable','Live assistance unavailable'],['failed','Live investigation failed — deterministic results retained']])('shows the actual %s state',async(state,label)=>{
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify({...body(),state,items:[],failure_code:state==='failed'?'matching_provider_unavailable':null}))));open()
 expect(await screen.findByText(label)).toBeVisible()
 if(state==='failed')expect(screen.getByRole('alert')).toHaveTextContent('No successful live recommendation is claimed')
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
 expect(await screen.findByText('Live matching suggestion')).toBeVisible()
 expect(screen.getByText(new RegExp(`${call_count} provider calls recorded`))).toBeVisible()
 expect(screen.getByRole('link',{name:'Open supporting source 1'})).toHaveAttribute('href',source.content_url)
})
it('rejects a call count beyond the supported eight-call profile',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify({...body(),call_count:9}))));open()
 expect(await screen.findByRole('alert')).toHaveTextContent('could not be loaded')
 expect(screen.queryByText('Live matching suggestion')).not.toBeInTheDocument()
})
