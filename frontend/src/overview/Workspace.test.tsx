import {StrictMode} from 'react'
import {act,render,screen,waitFor,within} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {MemoryRouter,useLocation,useNavigate} from 'react-router'
import {afterEach,beforeEach,expect,it,vi} from 'vitest'
import {App} from '../app/App'
import {createSessionRuntime} from '../session/runtime'
import {org,id,row} from '../cases/fixtures.test-support'
import {populatedSummary,summaryFixture} from './fixtures.test-support'
const other='20000000-0000-4000-8000-000000000002'
let fetcher:ReturnType<typeof vi.fn>,summary:any,role:string,code:number,candidateCode:number,items:any[]
const profile=()=>({user:{id,display_name:'Synthetic Owner',email:'owner@example.test'},expires_at:'2099-01-01T00:00:00Z',memberships:[{organization_id:org,organization_name:'Org A',role},{organization_id:other,organization_name:'Org B',role}]})
const response=(v:unknown,status=200)=>new Response(JSON.stringify(v),{status})
beforeEach(()=>{
 summary=populatedSummary();role='owner';code=200;candidateCode=200;items=[row({status:'awaiting_review'})]
 vi.stubGlobal('matchMedia',vi.fn().mockImplementation((query:string)=>({matches:query.includes('min-width'),media:query,addEventListener:vi.fn(),removeEventListener:vi.fn()})))
 vi.stubGlobal('scrollTo',vi.fn())
 fetcher=vi.fn(async(path:string,init?:RequestInit)=>{
  if(path.endsWith('/auth/me'))return response(profile())
  if(path.endsWith('/summary')){const v=structuredClone(summary);v.scope.organization_id=path.includes(other)?other:org;return response(v,code)}
  if(path.includes('/cases?'))return response({total_count:String(items.length),items,next_cursor:null,next_url:null},candidateCode)
  if(path.endsWith('/cases/'+id))return response({...row(),accepted_analysis:null})
  if(path.endsWith('/batches')&&init?.method==='POST')return response({id,organization_id:org,name:'Synthetic batch',state:'staging'})
  if(path.endsWith('/batches/'+id))return response({id,organization_id:org,name:'Synthetic batch',state:'staging',intakes:[],finalization:null})
  return response({total_count:'5',items:[],next_cursor:null})
 });vi.stubGlobal('fetch',fetcher)
})
afterEach(()=>vi.unstubAllGlobals())
function Navigation(){const l=useLocation(),n=useNavigate();return <><output data-testid="url">{l.pathname+l.search}</output><button onClick={()=>n(-1)}>History back</button><button onClick={()=>n(1)}>History forward</button></>}
function open(runtime=createSessionRuntime()){return render(<StrictMode><MemoryRouter initialEntries={['/overview']}><App runtime={runtime}/><Navigation/></MemoryRouter></StrictMode>)}
const loaded=()=>screen.findByRole('heading',{name:'Where attention is needed'})
it('shows real counts, exact review value, coverage and separately inspectable groups',async()=>{
 open();await loaded();expect(screen.getByText('-9007199254740993.012345 USD')).toBeVisible()
 expect(screen.getByText(/1 included of 2 eligible/)).toBeVisible();expect(screen.getByText(/Missing amount: 1; missing currency: 1/)).toBeVisible()
 expect(screen.getByText(/Categories overlap/)).toBeVisible();expect(screen.getByRole('heading',{name:'Unsupported evidence'})).toBeVisible();expect(screen.getByRole('heading',{name:'Processing issues'})).toBeVisible()
 const context=screen.getByRole('region',{name:'Processing context'});await userEvent.click(within(context).getByText('Processing',{exact:true}));expect(within(context).getAllByText('Failed').some(el=>el.closest('details')?.open)).toBe(true)
 await userEvent.click(within(context).getByText('Current outcomes',{exact:true}));expect(within(context).getByRole('link',{name:'Auto-cleared'})).toHaveAttribute('href','/review?status=auto_cleared&limit=25')
 expect(screen.queryByText('Development connectivity')).not.toBeInTheDocument();expect(screen.queryByText(/P2P v1.0/)).not.toBeInTheDocument()
})
it('distinguishes no cases, wholly unknown money and mixed currencies',async()=>{
 summary=summaryFixture();const r=open();expect(await screen.findByText(/No invoice cases yet/)).toBeVisible();expect(screen.getByText('No invoice value under review')).toBeVisible();r.unmount()
 summary=populatedSummary();Object.assign(summary.amount_under_review,{included_case_count:'0',excluded_case_count:'2',missing_amount_count:'2',missing_currency_count:'1',currencies:[]});const r2=open();expect(await screen.findByText('Value unavailable')).toBeVisible();r2.unmount()
 summary=populatedSummary();Object.assign(summary.amount_under_review,{included_case_count:'2',excluded_case_count:'0',missing_amount_count:'0',missing_currency_count:'0',currencies:[{currency:'USD',amount:'1.0001',included_case_count:'1'},{currency:'EUR',amount:'2.0002',included_case_count:'1'}]});open();expect(await screen.findByText('1.0001 USD')).toBeVisible();expect(screen.getByText('2.0002 EUR')).toBeVisible()
})
it('navigates both matching status filters and candidate inspection',async()=>{
 open();await loaded()
 const link=screen.getByRole('link',{name:'Price differences: Awaiting information'});expect(link).toHaveAttribute('href','/review?status=awaiting_information&type=price&limit=25')
 expect(screen.getByRole('link',{name:'Price differences: Awaiting review'})).toHaveAttribute('href','/review?status=awaiting_review&type=price&limit=25')
 await userEvent.click(link);await screen.findByRole('heading',{name:'Review queue'});expect(screen.getByTestId('url')).toHaveTextContent('status=awaiting_information&type=price')
 await userEvent.click(screen.getByRole('button',{name:'History back'}));await loaded();await userEvent.click(await screen.findByRole('link',{name:'Inspect case'}));expect(await screen.findByRole('heading',{name:'Case inspection'})).toBeVisible()
})
it('clears failed refresh values and retains independent summary on candidate failure',async()=>{
 open();await loaded();candidateCode=503;code=503;await userEvent.click(screen.getByRole('button',{name:'Refresh'}));await screen.findByRole('button',{name:'Retry overview'});expect(screen.queryByText('-9007199254740993.012345 USD')).not.toBeInTheDocument();code=200;await userEvent.click(screen.getByRole('button',{name:'Retry overview'}));await loaded();expect(screen.getByRole('button',{name:'Retry candidate'})).toBeVisible()
 candidateCode=200;items=[];await userEvent.click(screen.getByRole('button',{name:'Retry candidate'}));expect(await screen.findByText('No current review candidate.')).toBeVisible()
})
it.each([401,403])('clears both private sections on %s',async status=>{
 open();await loaded();await screen.findByText('Synthetic supplier');code=status;await userEvent.click(screen.getByRole('button',{name:'Refresh'}));await screen.findByText(status===403?'You no longer have access to this overview.':'Welcome back.')
 expect(screen.queryByText('Synthetic supplier')).not.toBeInTheDocument();expect(screen.queryByText('-9007199254740993.012345 USD')).not.toBeInTheDocument()
})
it('fences a late old-organization response',async()=>{
 const runtime=createSessionRuntime();open(runtime);await loaded();let release!:(r:Response)=>void
 const original=fetcher.getMockImplementation()! as (path:string,init?:RequestInit)=>Promise<Response>
 fetcher.mockImplementation((path:string,init?:RequestInit)=>path===`/api/v1/organizations/${org}/summary`?new Promise(r=>{release=r}):original(path,init))
 await userEvent.click(screen.getByRole('button',{name:'Refresh'}));await waitFor(()=>expect(release).toBeDefined());summary=summaryFixture();items=[]
 await act(async()=>runtime.selectOrganization(other));await screen.findByText(/No invoice cases yet/);await act(async()=>release(response(populatedSummary())));expect(screen.queryByText('-9007199254740993.012345 USD')).not.toBeInTheDocument()
})
it('fences superseded refresh and identity/session invalidation',async()=>{
 const runtime=createSessionRuntime();open(runtime);await loaded();let release!:(r:Response)=>void;const original=fetcher.getMockImplementation()! as (path:string,init?:RequestInit)=>Promise<Response>
 fetcher.mockImplementationOnce(()=>new Promise(r=>{release=r}));await userEvent.click(screen.getByRole('button',{name:'Refresh'}));await waitFor(()=>expect(release).toBeDefined());summary=summaryFixture();await userEvent.click(screen.getByRole('button',{name:'Refresh'}));await screen.findByText(/No invoice cases yet/);await act(async()=>release(response(populatedSummary())));expect(screen.queryByText('-9007199254740993.012345 USD')).not.toBeInTheDocument()
 fetcher.mockImplementation(original);await act(async()=>runtime.endSession());await screen.findByRole('heading',{name:'Welcome back.'});expect(screen.queryByText(/No invoice cases yet/)).not.toBeInTheDocument()
})
it('opens owner creation once, cancels without mutation, and does not replay on history',async()=>{
 open();await loaded();await userEvent.click(screen.getByRole('button',{name:'New batch'}));expect(await screen.findByRole('dialog',{name:'Create an intake batch'})).toBeVisible();await userEvent.click(screen.getByRole('button',{name:'Cancel'}));await waitFor(()=>expect(screen.queryByRole('dialog')).not.toBeInTheDocument());expect(fetcher.mock.calls.filter(([,i])=>i?.method==='POST')).toHaveLength(0)
 await userEvent.click(screen.getByRole('button',{name:'History back'}));await loaded();await userEvent.click(screen.getByRole('button',{name:'History forward'}));await screen.findByRole('heading',{name:'Batches'});expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
})
it.each(['viewer','reviewer'])('keeps %s Overview read-only',async value=>{role=value;open();await loaded();expect(screen.queryByRole('button',{name:'New batch'})).not.toBeInTheDocument();expect(screen.getByRole('link',{name:'Inspect auto-cleared cases'})).toBeVisible()})

it('revalidates identity before late summary can restore the old observation',async()=>{
 const runtime=createSessionRuntime();open(runtime);await loaded();let release!:(r:Response)=>void
 const original=fetcher.getMockImplementation()! as (path:string,init?:RequestInit)=>Promise<Response>
 fetcher.mockImplementationOnce(()=>new Promise(r=>{release=r}));await userEvent.click(screen.getByRole('button',{name:'Refresh'}));await waitFor(()=>expect(release).toBeDefined())
 summary=summaryFixture();items=[]
 fetcher.mockImplementation((path:string,init?:RequestInit)=>path.endsWith('/auth/me')?Promise.resolve(response({...profile(),user:{...profile().user,id:other}})):original(path,init))
 await act(async()=>runtime.check('/overview'));await screen.findByText(/No invoice cases yet/);await act(async()=>release(response(populatedSummary())));expect(screen.queryByText('-9007199254740993.012345 USD')).not.toBeInTheDocument()
})
