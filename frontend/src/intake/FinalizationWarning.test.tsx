import { StrictMode } from 'react'
import { render,screen,waitFor,within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach,beforeEach,expect,it,vi } from 'vitest'
import { App } from '../app/App'

const org='20000000-0000-4000-8000-000000000001',batch='30000000-0000-4000-8000-000000000001'
const ids=[1,2,3,4].map(n=>`40000000-0000-4000-8000-00000000000${n}`)
const title='Some files cannot be used for analysis.'
let role:string,normalization:string,securityFailed:boolean,filename:string,finalized:boolean
let fetcher:ReturnType<typeof vi.fn>
function documents(){return ids.map((id,i)=>({id,filename:i===0?'invoices.csv':i===1?'suppliers.csv':i===2?filename:'receipts.csv',ordinal:i,byte_count:100,
  state:securityFailed&&i>=2?'failed':'validated',failure_code:securityFailed&&i>=2?'malware_detected':null,
  validation:{state:securityFailed&&i>=2?'failed':'succeeded',detected_profile:'csv',reason:securityFailed&&i>=2?'malware_detected':null},
  normalization:{state:i>=2?normalization:'succeeded',reason:i>=2&&normalization==='failed'?'invalid_mapping':null}}))}
function receipt(){return{id:ids[0],batch_id:batch,user_id:ids[0],state:'ready',created_at:'2026-11-20T00:00:00Z',included_document_ids:ids,excluded_document_ids:[]}}
beforeEach(()=>{
  role='owner';normalization='failed';securityFailed=false;filename='purchase_orders.csv';finalized=false
  fetcher=vi.fn(async(path:string,init?:RequestInit)=>{
    let value:unknown
    if(path.endsWith('/auth/me'))value={user:{id:ids[0],display_name:'Synthetic owner',email:'owner@example.test'},expires_at:'2099-01-01T00:00:00Z',memberships:[{organization_id:org,organization_name:'Synthetic org',role}]}
    else if(path.endsWith('/csrf'))value={csrf_token:'a'.repeat(43)}
    else if(path.endsWith('/finalize')&&init?.method==='POST'){finalized=true;value=receipt()}
    else if(path.endsWith(`/batches/${batch}`))value={id:batch,organization_id:org,name:'Missing PO',state:finalized?'ready':'staging',intakes:[{id:batch,state:'admitted',documents:documents(),attempts:[]}],finalization:finalized?receipt():null}
    else value={items:[],next_cursor:null}
    return new Response(JSON.stringify(value),{status:200})
  })
  vi.stubGlobal('fetch',fetcher)
})
afterEach(()=>vi.unstubAllGlobals())
function open(){return render(<StrictMode><MemoryRouter initialEntries={[`/batches/${batch}`]}><App/></MemoryRouter></StrictMode>)}
const writes=()=>fetcher.mock.calls.filter(c=>String(c[0]).endsWith('/finalize')&&c[1]?.method==='POST')

it.each(['owner','reviewer'])('warns a %s before finalization and in confirmation without changing the disposition',async writer=>{
  role=writer;const user=userEvent.setup();open()
  expect(await screen.findByText(title)).toBeVisible()
  const warning=screen.getByRole('alert')
  expect(within(warning).getByText('purchase_orders.csv')).toBeVisible()
  expect(within(warning).getByText('receipts.csv')).toBeVisible()
  expect(within(warning).queryByText('invoices.csv')).not.toBeInTheDocument()
  expect(within(warning).getByText(/create a new batch without/)).toBeVisible()
  expect(writes()).toHaveLength(0)
  await user.click(screen.getByRole('button',{name:'Finalize intake'}))
  const dialog=screen.getByRole('dialog',{name:'Finalize intake?'})
  expect(within(dialog).getByText(title)).toBeVisible()
  expect(within(dialog).getByText(/Analysis cannot start/)).toBeVisible()
  expect(writes()).toHaveLength(0)
  await user.click(within(dialog).getByRole('button',{name:'Confirm finalization'}))
  await waitFor(()=>expect(writes()).toHaveLength(1))
  expect(JSON.parse(String(writes()[0][1]?.body))).toEqual({included_document_ids:ids,excluded_document_ids:[]})
})

it('lets the owner cancel without closing the batch or losing selected files',async()=>{
  const user=userEvent.setup();open();await screen.findByText(title)
  await user.upload(screen.getByLabelText('Choose evidence files'),new File(['synthetic'],'next-invoice.csv',{type:'text/csv'}))
  await user.click(screen.getByRole('button',{name:'Finalize intake'}))
  await user.click(within(screen.getByRole('dialog')).getByRole('button',{name:'Cancel'}))
  await waitFor(()=>expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  expect(screen.getByText(/next-invoice.csv/)).toBeVisible()
  expect(screen.getByRole('button',{name:'Upload files'})).toBeEnabled()
  expect(writes()).toHaveLength(0)
})

it.each(['succeeded','pending','running','retry_wait','deferred'])('does not claim a permanent preparation failure for %s normalization',async state=>{
  normalization=state;open();await screen.findByRole('heading',{name:'Batch files',level:1})
  await screen.findByText('purchase_orders.csv')
  expect(screen.queryByText(title)).not.toBeInTheDocument()
})

it('keeps security-failed exclusion separate from the analysis warning',async()=>{
  securityFailed=true;open();const finalize=await screen.findByRole('button',{name:'Finalize intake'})
  expect(screen.queryByText(title)).not.toBeInTheDocument()
  expect(finalize).toBeDisabled()
  const user=userEvent.setup()
  await user.click(screen.getByRole('checkbox',{name:/Exclude purchase_orders.csv/}))
  expect(finalize).toBeDisabled()
  await user.click(screen.getByRole('checkbox',{name:/Exclude receipts.csv/}))
  expect(finalize).toBeEnabled()
  expect(writes()).toHaveLength(0)
})

it('does not offer a viewer a finalization warning or mutation control',async()=>{
  role='viewer';open();await screen.findByText('purchase_orders.csv')
  expect(screen.queryByText(title)).not.toBeInTheDocument()
  expect(screen.queryByRole('button',{name:'Finalize intake'})).not.toBeInTheDocument()
  expect(writes()).toHaveLength(0)
})

it('removes the warning when a fresh inspection no longer reports failed normalization',async()=>{
  const user=userEvent.setup();open();await screen.findByText(title)
  normalization='succeeded';await user.click(screen.getByRole('button',{name:'Refresh status'}))
  await waitFor(()=>expect(screen.queryByText(title)).not.toBeInTheDocument())
  expect(writes()).toHaveLength(0)
})

it('renders the reported filename as inert text',async()=>{
  filename='<img src=x onerror="alert(1)">.csv';open();await screen.findByText(title)
  const warning=screen.getByRole('alert')
  expect(within(warning).getByText(filename)).toBeVisible()
  expect(warning.querySelector('img')).toBeNull()
})
