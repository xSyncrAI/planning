import { StrictMode } from 'react'
import { act, fireEvent, render,screen,waitFor,within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach,beforeEach,expect,it,vi } from 'vitest'
import { App } from '../app/App'
const org='20000000-0000-4000-8000-000000000001', batch='30000000-0000-4000-8000-000000000001', good='40000000-0000-4000-8000-000000000001',bad='40000000-0000-4000-8000-000000000002'
let role='owner'; let finalized=false;let validation='succeeded';let outage=false
const doc=(id:string,failed=false)=>({id,filename:failed?'rejected.txt':'safe.eml',ordinal:failed?1:0,byte_count:4,state:failed?'failed':'validated',failure_code:failed?'malware_detected':null,validation:{state:failed?'failed':validation,detected_profile:'eml',reason:failed?'malware_detected':outage?'scanner_unavailable':null},normalization:{state:'deferred',reason:'extraction_deferred'}})
const receipt=()=>({id:good,batch_id:batch,user_id:good,state:'ready',created_at:new Date().toISOString(),included_document_ids:[good],excluded_document_ids:[bad]})
let fetcher:ReturnType<typeof vi.fn>
beforeEach(()=>{
  role='owner';finalized=false;validation='succeeded';outage=false
  fetcher=vi.fn(async(path:string,init?:RequestInit)=>{
    let value:unknown
    if(path.endsWith('/auth/me')) value={user:{id:good,display_name:'Synthetic owner',email:'owner@example.test'},expires_at:'2099-01-01T00:00:00Z',memberships:[{organization_id:org,organization_name:'Synthetic org',role}]}
    else if(path.endsWith('/csrf'))value={csrf_token:'a'.repeat(43)}
    else if(path.endsWith('/finalize')) {finalized=true;value=receipt()}
    else if(path.endsWith(`/batches/${batch}`))value={id:batch,organization_id:org,name:'Synthetic batch',state:finalized?'ready':'staging',intakes:[{id:batch,state:'admitted',documents:[doc(good),doc(bad,true)],attempts:[]}],finalization:finalized?receipt():null}
    else if(path.includes('/documents?')) value={items:[{...doc(good),organization_id:org,batch_id:batch,batch_name:'Synthetic batch',created_at:new Date().toISOString(),disposition:'unfinalized'}],next_cursor:null}
    else if(path.endsWith('/batches') && init?.method==='POST')value={id:batch,organization_id:org,name:'Synthetic batch',state:'staging'}
    else value={items:[],next_cursor:null}
    return new Response(JSON.stringify(value),{status:200})
  });vi.stubGlobal('fetch',fetcher)
})
afterEach(()=>vi.unstubAllGlobals())
function open(path:string){return render(<StrictMode><MemoryRouter initialEntries={[path]}><App/></MemoryRouter></StrictMode>)}
it('loads an empty persisted collection under StrictMode and creates a real batch',async()=>{
  const user=userEvent.setup();open('/batches')
  expect(await screen.findByText('No batches yet')).toBeVisible()
  await user.click(screen.getByRole('button',{name:'New batch'}));await user.type(screen.getByLabelText('Batch name'),'Synthetic batch')
  await user.click(screen.getByRole('button',{name:'Create batch'}))
  expect(await screen.findByRole('heading',{level:1,name:'Batch files'})).toBeVisible()
  expect(fetcher.mock.calls.filter(c=>String(c[0]).endsWith('/batches')&&c[1]?.method==='POST')).toHaveLength(1)
})
it('requires explicit failed-file exclusion, sends complete sets and shows receipt',async()=>{
  const user=userEvent.setup();open(`/batches/${batch}`)
  const finalize=await screen.findByRole('button',{name:'Finalize intake'});expect(finalize).toBeDisabled()
  await user.click(screen.getByRole('checkbox',{name:/Exclude rejected.txt/}));expect(finalize).toBeEnabled()
  await user.click(finalize);await user.click(screen.getByRole('button',{name:'Confirm finalization'}))
  expect(await screen.findByText(/Intake finalized at/)).toBeVisible()
  const write=fetcher.mock.calls.find(c=>String(c[0]).endsWith('/finalize'))!
  expect(JSON.parse(String(write[1]?.body))).toEqual({included_document_ids:[good],excluded_document_ids:[bad]})
  expect(screen.queryByRole('button',{name:'Upload files'})).not.toBeInTheDocument()
})
it('puts each next action in the same bar and starts analysis only on explicit request',async()=>{
  let submitted=false
  const original=fetcher.getMockImplementation() as (path:string,init?:RequestInit)=>Promise<Response>
  fetcher.mockImplementation(async(path:string,init?:RequestInit)=>{
    if(path.endsWith('/analysis-readiness'))return new Response(JSON.stringify({
      allowed:true,owner_eligible:true,reason_codes:[],expected_context_generation:'1',
      configuration:{business_pack_id:'procure_to_pay',pack_version:'v1',rule_set_id:good,schema_version:'v1',evaluator_version:'v1',definition_fingerprint:'a'.repeat(64)},
      submission:null,
    }))
    if(path.endsWith('/analysis')){submitted=true;return new Response(JSON.stringify({id:good,batch_id:batch,request_count:1}))}
    return original(path,init)
  })
  const user=userEvent.setup();open(`/batches/${batch}`)
  const bar=await screen.findByRole('region',{name:'Batch actions'})
  expect(within(bar).getByText('Confirm which security-rejected files to exclude.')).toBeVisible()
  await user.click(screen.getByRole('checkbox',{name:/Exclude rejected.txt/}))
  await user.click(within(bar).getByRole('button',{name:'Finalize intake'}))
  await user.click(screen.getByRole('button',{name:'Confirm finalization'}))
  expect(await within(bar).findByText('Intake finalized. Ready to start analysis.')).toBeVisible()
  const start=await within(bar).findByRole('button',{name:'Start analysis'})
  expect(bar).toHaveFocus()
  expect(within(bar).queryByRole('button',{name:'Finalize intake'})).not.toBeInTheDocument()
  expect(submitted).toBe(false)
  await user.click(start)
  const progress=await screen.findByRole('dialog',{name:'Batch processing'})
  await user.click(within(progress).getByRole('button',{name:'Continue browsing'}))
  expect(await within(bar).findByRole('link',{name:'View cases'})).toHaveAttribute('href',`/review?batch_id=${batch}`)
  expect(submitted).toBe(true)
})
it('keeps viewer browsing read-only',async()=>{
  role='viewer';open(`/batches/${batch}`)
  expect(await screen.findByText('safe.eml')).toBeVisible()
  expect(screen.queryByRole('button',{name:'Upload files'})).not.toBeInTheDocument()
  expect(screen.queryByRole('button',{name:'Finalize intake'})).not.toBeInTheDocument()
  const actions=screen.getAllByRole('button',{name:'Inspect evidence'});expect(actions[0]).toBeEnabled();expect(actions[1]).toBeDisabled()
})
it('clears rendered private metadata on session-ending response',async()=>{
  open('/evidence');expect(await screen.findByText('safe.eml')).toBeVisible()
  fetcher.mockImplementation(async()=>new Response(JSON.stringify({error:{code:'unauthenticated'}}),{status:401}))
  await userEvent.click(screen.getByRole('button',{name:'Refresh'}))
  await waitFor(()=>expect(screen.queryByText('safe.eml')).not.toBeInTheDocument())
})

it('shows scanner delay independently of deferred normalization and blocks finalization',async()=>{
  validation='pending';outage=true;open(`/batches/${batch}`)
  expect(await screen.findByText(/Scanner unavailable. Validation will retry/)).toBeVisible()
  expect(screen.getAllByText(/PDF fields are extracted during analysis/).length).toBeGreaterThan(0)
  expect(screen.getByRole('button',{name:'Finalize intake'})).toBeDisabled()
})

it('pauses pending polling while hidden and resumes only after visibility returns',async()=>{
  validation='pending';open(`/batches/${batch}`)
  await screen.findByText('safe.eml')
  const count=()=>fetcher.mock.calls.filter(c=>String(c[0]).endsWith(`/batches/${batch}`)).length
  let hidden=true
  Object.defineProperty(document,'visibilityState',{configurable:true,get:()=>hidden?'hidden':'visible'})
  document.dispatchEvent(new Event('visibilitychange'))
  const initial=count()
  // Let the real two-second poll deadline elapse while the document is hidden.
  await act(async()=>{await new Promise(r=>setTimeout(r,2150))})
  expect(count()).toBe(initial)
  hidden=false;document.dispatchEvent(new Event('visibilitychange'))
  await waitFor(()=>expect(count()).toBeGreaterThan(initial),{timeout:3500})
  delete (document as unknown as Record<string,unknown>).visibilityState
})

it('keeps keyboard focus while typing a batch filter and applies only on submit',async()=>{
  const user=userEvent.setup();open('/evidence');await screen.findByText('safe.eml')
  const field=screen.getByLabelText('Filter by batch ID')
  await user.type(field,batch)
  expect(field).toHaveFocus();expect(field).toHaveValue(batch)
  expect(fetcher.mock.calls.filter(c=>String(c[0]).includes('batch_id='))).toHaveLength(0)
  await user.click(screen.getByRole('button',{name:'Apply filter'}))
  await waitFor(()=>expect(fetcher.mock.calls.some(c=>String(c[0]).includes(`batch_id=${batch}`))).toBe(true))
})

it('uses a managed PDF preview and releases its private Blob URL on close',async()=>{
  const original=fetcher.getMockImplementation() as (path:string,init?:RequestInit)=>Promise<Response>
  const revoke=vi.fn();const create=vi.fn(()=> 'blob:synthetic-preview')
  vi.stubGlobal('URL',class extends URL {static createObjectURL=create;static revokeObjectURL=revoke})
  fetcher.mockImplementation(async(path:string,init?:RequestInit)=>{
    if(path.endsWith('/content'))return new Response('%PDF-synthetic',{headers:{'Content-Type':'application/pdf','Content-Length':'14','Content-Disposition':'inline; filename="safe.pdf"'}})
    return original(path,init)
  })
  open('/evidence');const user=userEvent.setup()
  await user.click(await screen.findByRole('button',{name:'Inspect evidence'}))
  expect(await screen.findByTitle('Original PDF evidence')).toHaveAttribute('src','blob:synthetic-preview')
  expect(screen.getByRole('link',{name:'Download original'})).toHaveAttribute('download','safe.pdf')
  await user.click(screen.getByRole('button',{name:'Close evidence'}))
  expect(revoke).toHaveBeenCalledWith('blob:synthetic-preview')
})

it('preserves selected files when returning from the native picker rechecks the same session',async()=>{
  const user=userEvent.setup();open(`/batches/${batch}`)
  await screen.findByRole('heading',{name:'Batch files',level:1})
  const file=new File(['synthetic invoice'], 'selected-invoice.csv',{type:'text/csv'})
  await user.upload(await screen.findByLabelText('Choose evidence files'),file)
  expect(screen.getByText(/selected-invoice.csv/)).toBeVisible()
  const checks=fetcher.mock.calls.filter(c=>String(c[0]).endsWith('/auth/me')).length
  act(()=>window.dispatchEvent(new Event('focus')))
  await waitFor(()=>expect(fetcher.mock.calls.filter(c=>String(c[0]).endsWith('/auth/me')).length).toBeGreaterThan(checks))
  await screen.findByRole('heading',{name:'Batch files',level:1})
  expect(await screen.findByText(/selected-invoice.csv/)).toBeVisible()
  expect(screen.getByRole('button',{name:'Upload files'})).toBeEnabled()
})


it('captures native selection delivered immediately after foreground focus',async()=>{
  open(`/batches/${batch}`)
  const input=await screen.findByLabelText('Choose evidence files')
  const file=new File(['synthetic'], 'native-order.csv',{type:'text/csv'})
  fireEvent.click(input)
  act(()=>{
    window.dispatchEvent(new Event('focus'))
    fireEvent.change(input,{target:{files:[file]}})
  })
  await waitFor(()=>expect(fetcher.mock.calls.filter(c=>String(c[0]).endsWith('/auth/me')).length).toBeGreaterThan(1))
  expect(await screen.findByText(/native-order.csv/)).toBeVisible()
  expect(screen.getByRole('button',{name:'Upload files'})).toBeEnabled()
})

it('captures multiple native files delivered after the picker input was replaced by revalidation',async()=>{
  open(`/batches/${batch}`)
  const input=await screen.findByLabelText('Choose evidence files')
  const files=[new File(['invoice'], 'late-invoices.csv',{type:'text/csv'}),new File(['receipts'], 'late-receipts.csv',{type:'text/csv'})]
  fireEvent.click(screen.getByRole('button',{name:'Choose files'}))
  act(()=>window.dispatchEvent(new Event('focus')))
  await waitFor(()=>expect(input).not.toBeInTheDocument())
  await screen.findByRole('button',{name:'Choose files'})
  // The OS picker still owns the original input; its change event can arrive
  // after the same-authority check has already mounted a new upload form.
  fireEvent.change(input,{target:{files}})
  expect(await screen.findByText(/late-invoices.csv/)).toBeVisible()
  expect(screen.getByText(/late-receipts.csv/)).toBeVisible()
  expect(screen.getByRole('button',{name:'Upload files'})).toBeEnabled()
})

it('retains native files arriving while the replacement session check is still pending',async()=>{
  open(`/batches/${batch}`)
  const input=await screen.findByLabelText('Choose evidence files')
  const original=fetcher.getMockImplementation() as (path:string,init?:RequestInit)=>Promise<Response>
  let release!:()=>void
  const held=new Promise<void>(resolve=>{release=resolve})
  fetcher.mockImplementation(async(path:string,init?:RequestInit)=>{
    if(path.endsWith('/auth/me'))await held
    return original(path,init)
  })
  fireEvent.click(screen.getByRole('button',{name:'Choose files'}))
  act(()=>window.dispatchEvent(new Event('focus')))
  await waitFor(()=>expect(input).not.toBeInTheDocument())
  fireEvent.change(input,{target:{files:[new File(['invoice'],'pending-invoice.csv',{type:'text/csv'})]}})
  expect(screen.queryByText(/pending-invoice.csv/)).not.toBeInTheDocument()
  await act(async()=>release())
  expect(await screen.findByText(/pending-invoice.csv/)).toBeVisible()
  expect(screen.getByRole('button',{name:'Upload files'})).toBeEnabled()
})
