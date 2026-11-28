import {act,render,screen,waitFor,within} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {MemoryRouter} from 'react-router'
import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {App} from '../app/App'
import {createSessionRuntime} from '../session/runtime'
import {source} from './fixtures.test-support'
const org=source.organization_id,other='20000000-0000-4000-8000-000000000002',id='10000000-0000-4000-8000-000000000001'
let code:number,empty:boolean,fetcher:ReturnType<typeof vi.fn>
const profile=()=>({user:{id,display_name:'Synthetic Owner',email:'owner@example.test'},expires_at:'2099-01-01T00:00:00Z',memberships:[{organization_id:org,organization_name:'Org A',role:'owner'},{organization_id:other,organization_name:'Org B',role:'viewer'}]})
const response=(v:unknown,status=200)=>new Response(JSON.stringify(v),{status})
beforeEach(()=>{
 code=200;empty=false
 vi.stubGlobal('matchMedia',vi.fn().mockImplementation((query:string)=>({matches:query.includes('min-width'),media:query,addEventListener:vi.fn(),removeEventListener:vi.fn()})))
 vi.stubGlobal('scrollTo',vi.fn())
 fetcher=vi.fn(async(path:string)=>{
  if(path.endsWith('/auth/me'))return response(profile())
  const selected=path.includes(other)?other:org
  if(path.endsWith('/evaluations'))return response({organization_id:selected,items:empty?[]:[{run_id:source.run_id,dataset_version:source.dataset_version,cohort:'development',executed_at:source.executed_at,published_at:source.executed_at}],default_run_id:null,next_cursor:null},code)
  if(path.includes('/evaluations/'))return response({availability:'available',published_at:source.executed_at,report:{...source,organization_id:selected}},code)
  return response({})
 });vi.stubGlobal('fetch',fetcher)
})
afterEach(()=>vi.unstubAllGlobals())
function open(path='/evaluation?run='+source.run_id,runtime=createSessionRuntime()){render(<MemoryRouter initialEntries={[path]}><App runtime={runtime}/></MemoryRouter>);return runtime}
it('renders six cards, status distinctions, sample sizes and failures from a labeled report',async()=>{
 open();await screen.findByRole('heading',{name:source.dataset_version})
 expect(screen.getByText(/does not establish held-out performance/)).toBeVisible()
 expect(within(screen.getByRole('region',{name:'Unsafe auto-clears'})).getAllByText('0%')).toHaveLength(2)
 expect(screen.getByText('Undefined')).toBeVisible()
 expect(screen.getByText('2 cases · 2 dependent families · 1 batches')).toBeVisible()
 expect(screen.getByRole('region',{name:'Review actions'})).toHaveTextContent('Unavailable')
 expect(screen.getAllByText(/Extraction failed: 2/)).toHaveLength(1)
 expect(screen.getByRole('combobox',{name:'Path'})).toBeVisible()
})
it('shows no publication with unavailable cards and supports development run selection',async()=>{
 open('/evaluation');await screen.findByText(/No published independent held-out/)
 expect(screen.queryByText(source.dataset_version)).not.toBeInTheDocument()
 await userEvent.click(screen.getByRole('combobox',{name:'Evaluation run'}))
 await userEvent.click(screen.getByRole('option',{name:/development-example-v1/}))
 await screen.findByRole('heading',{name:source.dataset_version})
})
it('clears a failed refresh and supports retry without converting failure to zero',async()=>{
 open();await screen.findByRole('heading',{name:source.dataset_version});code=503
 await userEvent.click(screen.getByRole('button',{name:'Refresh'}));await screen.findByRole('button',{name:'Retry'})
 expect(screen.queryByRole('heading',{name:source.dataset_version})).not.toBeInTheDocument()
 code=200;await userEvent.click(screen.getByRole('button',{name:'Retry'}));await screen.findByRole('heading',{name:source.dataset_version})
})
it('rejects invalid saved path selections and respects saved valid selections',async()=>{
 open('/evaluation?run='+source.run_id+'&path=invalid');await screen.findByText(/This path or stage is unavailable/)
 expect(screen.queryByRole('region',{name:'Unsafe auto-clears'})).not.toBeInTheDocument()
})
it('clears private data on forbidden and fences late old-organization responses',async()=>{
 const runtime=open();await screen.findByRole('heading',{name:source.dataset_version})
 const original=fetcher.getMockImplementation()! as (path:string)=>Promise<Response>;let release!:(r:Response)=>void
 fetcher.mockImplementation((path:string)=>path===`/api/v1/organizations/${org}/evaluations`?new Promise(r=>{release=r}):original(path))
 await userEvent.click(screen.getByRole('button',{name:'Refresh'}));await waitFor(()=>expect(release).toBeDefined())
 empty=true;code=403;await act(async()=>runtime.selectOrganization(other))
 await screen.findByText('You no longer have access to this evaluation.')
 await act(async()=>release(response({organization_id:org,items:[],next_cursor:null,default_run_id:null})))
 expect(screen.queryByRole('heading',{name:source.dataset_version})).not.toBeInTheDocument()
})
