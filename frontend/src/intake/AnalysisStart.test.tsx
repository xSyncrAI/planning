import { act,render,screen,waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { beforeEach,afterEach,expect,it,vi } from 'vitest'
import { App } from '../app/App'
import { createSessionRuntime } from '../session/runtime'
import { createAppStore,workspaceActions,sessionActions } from '../session/store'
import { clearAnalysisRecovery,recoveryKey,restore,retain } from './analysisRecovery'

const org='20000000-0000-4000-8000-000000000001',batch='30000000-0000-4000-8000-000000000001',id='40000000-0000-4000-8000-000000000001'
const cfg={business_pack_id:'procure_to_pay',pack_version:'fixture-v0.1',rule_set_id:id,schema_version:'application-analysis-v1',evaluator_version:'fixture-v0.1-zero-v1',definition_fingerprint:'a'.repeat(64)}
let role='owner',reasons:string[]=[],committed=false,lose=false
let execution={total:1,pending:1,running:0,failed:0,completed:0,superseded:0,outcome_pending:0,sync_available:true,reason_codes:[] as string[]}
let requests:RequestInit[]=[]
const receipt={id,batch_id:batch,case_id:null,context_generation:'1',request_count:1,created_at:'2026-11-19T00:00:00Z',requests_url:'/requests'}
beforeEach(()=>{
  execution={total:1,pending:1,running:0,failed:0,completed:0,superseded:0,outcome_pending:0,sync_available:true,reason_codes:[]};clearAnalysisRecovery();role='owner';reasons=[];committed=false;lose=false;requests=[]
  vi.stubGlobal('fetch',vi.fn(async(path:string,init?:RequestInit)=>{
    let value:unknown
    if(path.endsWith('/auth/me'))value={user:{id,display_name:'Owner',email:'owner@example.test'},expires_at:'2099-01-01T00:00:00Z',memberships:[{organization_id:org,organization_name:'Synthetic org',role}]}
    else if(path.endsWith('/csrf'))value={csrf_token:'a'.repeat(43)}
    else if(path.endsWith('/analysis-readiness'))value={allowed:role==='owner'&&!reasons.length&&!committed,owner_eligible:role==='owner',reason_codes:reasons,expected_context_generation:'1',configuration:cfg,submission:committed?receipt:null}
    else if(path.endsWith('/execution'))value=execution
    else if(path.endsWith('/analysis')){requests.push(init!);committed=true;if(lose)throw new TypeError('Lost response');value=receipt}
    else if(path.endsWith(`/batches/${batch}`))value={id:batch,organization_id:org,name:'Synthetic batch',state:'ready',intakes:[],finalization:{id,batch_id:batch,user_id:id,state:'ready',created_at:'2026-11-19T00:00:00Z',included_document_ids:[id],excluded_document_ids:[]}}
    else value={items:[],next_cursor:null}
    return new Response(JSON.stringify(value),{status:200})
  }))
})
afterEach(()=>{vi.unstubAllGlobals();clearAnalysisRecovery()})
const open=()=>render(<MemoryRouter initialEntries={[`/batches/${batch}`]}><App/></MemoryRouter>)
it('starts from server configuration with CSRF, then links persisted cases',async()=>{
  const user=userEvent.setup();open()
  const start=await screen.findByRole('button',{name:'Start analysis'});await waitFor(()=>expect(start).toBeEnabled());await user.click(start)
  expect(await screen.findByText(/Queued for analysis/)).toBeVisible()
  expect(screen.getByRole('link',{name:'View cases'})).toHaveAttribute('href',`/review?batch_id=${batch}`)
  expect(JSON.parse(String(requests[0].body))).toEqual({...cfg,expected_context_generation:'1'})
  expect((requests[0].headers as Record<string,string>)['X-CSRF-Token']).toBe('a'.repeat(43))
  expect(restore(recoveryKey(id,org,batch))).toBeNull()
})
it('recovers a committed receipt after response loss without another start',async()=>{
  lose=true;const user=userEvent.setup();const page=open()
  const start=await screen.findByRole('button',{name:'Start analysis'});await waitFor(()=>expect(start).toBeEnabled());await user.click(start)
  expect(await screen.findByText(/Queued for analysis/)).toBeVisible();page.unmount();open()
  expect(await screen.findByText(/Queued for analysis/)).toBeVisible();expect(requests).toHaveLength(1)
})
it('shows interpretation blockers and offers no enabled start',async()=>{
  reasons=['interpretation_not_ready'];open()
  expect(await screen.findByText(/supported normalization or PDF preparation/)).toBeVisible()
  expect(screen.getByRole('button',{name:'Start analysis'})).toBeDisabled();expect(requests).toHaveLength(0)
})
it('restores the exact bounded command and isolates recovery namespaces',()=>{
  const key=recoveryKey(id,org,batch),value={key:crypto.randomUUID(),command:{...cfg,expected_context_generation:'1'}}
  expect(retain(key,value)).toBe(true);expect(restore(key)).toEqual(value)
  expect(restore(recoveryKey(id,org,id))).toBeNull()
  clearAnalysisRecovery();expect(restore(key)).toBeNull()
})

it('keeps an uncertain command unchanged across remount and retries explicitly',async()=>{
  const user=userEvent.setup();let posts=0;const baseFetch=globalThis.fetch
  vi.stubGlobal('fetch',vi.fn(async(path:string,init?:RequestInit)=>{
    if(path.endsWith('/analysis')&&++posts===1){requests.push(init!);throw new TypeError('Request not confirmed')}
    return baseFetch(path,init)
  }))
  const page=open();const start=await screen.findByRole('button',{name:'Start analysis'});await waitFor(()=>expect(start).toBeEnabled());await user.click(start)
  expect(await screen.findByRole('button',{name:'Retry identical analysis request'})).toBeEnabled()
  const original=restore(recoveryKey(id,org,batch));expect(original).not.toBeNull();page.unmount();open()
  await user.click(await screen.findByRole('button',{name:'Retry identical analysis request'}))
  expect(await screen.findByText(/Queued for analysis/)).toBeVisible()
  expect(requests).toHaveLength(2);expect(requests[0].body).toBe(requests[1].body)
  expect((requests[0].headers as Record<string,string>)['Idempotency-Key']).toBe((requests[1].headers as Record<string,string>)['Idempotency-Key'])
})
it.each([['never reached the server',false],['committed before its response was lost',true]])('after a same-tab reload, a start that %s is recovered without automatic submission',async(_name,commit)=>{
  const user=userEvent.setup();let posts=0;const baseFetch=globalThis.fetch
  vi.stubGlobal('fetch',vi.fn(async(path:string,init?:RequestInit)=>{
    if(path.endsWith('/analysis')&&++posts===1){requests.push(init!);if(commit)committed=true;throw new TypeError('Response lost')}
    return baseFetch(path,init)
  }))
  const csrfCalls=()=>vi.mocked(fetch).mock.calls.filter(([path])=>String(path).endsWith('/csrf')).length
  const page=open();const start=await screen.findByRole('button',{name:'Start analysis'});await waitFor(()=>expect(start).toBeEnabled());await user.click(start)
  if(commit){
    // Readiness reports the committed submission, so the server receipt replaces the local retry.
    await user.click(await screen.findByText('Execution details'))
    expect(await screen.findByText(new RegExp(`Submission ${id}`))).toBeVisible()
    act(()=>{window.dispatchEvent(new Event('pagehide'))});page.unmount();open()
    await user.click(await screen.findByText('Execution details'))
    expect(await screen.findByText(new RegExp(`Submission ${id}`))).toBeVisible()
    expect(screen.queryByRole('button',{name:'Retry identical analysis request'})).not.toBeInTheDocument()
    expect(requests).toHaveLength(1);expect(restore(recoveryKey(id,org,batch))).toBeNull()
    return
  }
  expect(await screen.findByRole('button',{name:'Retry identical analysis request'})).toBeEnabled()
  // A reload fires pagehide on the old document, then a fresh app verifies the session again.
  act(()=>{window.dispatchEvent(new Event('pagehide'))});page.unmount()
  expect(restore(recoveryKey(id,org,batch))).not.toBeNull()
  open()
  const retry=await screen.findByRole('button',{name:'Retry identical analysis request'})
  expect(requests).toHaveLength(1)
  const proofs=csrfCalls();await user.click(retry)
  expect(await screen.findByText(/Queued for analysis/)).toBeVisible()
  expect(requests).toHaveLength(2);expect(csrfCalls()).toBe(proofs+1)
  expect(requests[1].body).toBe(requests[0].body)
  expect((requests[1].headers as Record<string,string>)['Idempotency-Key']).toBe((requests[0].headers as Record<string,string>)['Idempotency-Key'])
  expect(restore(recoveryKey(id,org,batch))).toBeNull()
})
it('clears retained commands on organization change and sign-out',()=>{
  const store=createAppStore();createSessionRuntime(store)
  store.dispatch(workspaceActions.select(org))
  const key=recoveryKey(id,org,batch),value={key:crypto.randomUUID(),command:{...cfg,expected_context_generation:'1'}}
  retain(key,value);store.dispatch(workspaceActions.select(batch));expect(restore(key)).toBeNull()
  retain(key,value);store.dispatch(sessionActions.signingOut());expect(restore(key)).toBeNull()
})
it('fails storage recovery safely and rejects extra retained members',()=>{
  const key=recoveryKey(id,org,batch),value={key:crypto.randomUUID(),command:{...cfg,expected_context_generation:'1'}}
  sessionStorage.setItem(key,JSON.stringify({...value,credentials:'must not be retained'}));expect(restore(key)).toBeNull()
  const blocked=vi.spyOn(Storage.prototype,'setItem').mockImplementation(()=>{throw new Error('Storage disabled')})
  try{expect(retain(key,value)).toBe(false)}finally{blocked.mockRestore()}
})

it('displays actual running counts without claiming completion',async()=>{
  committed=true;execution={...execution,pending:0,running:1};open()
  expect(await screen.findByText(/Analysis running/)).toBeVisible()
  await userEvent.click(screen.getByText('Execution details'))
  expect(await screen.findByText(/0 pending · 1 running · 0 failed · 0 completed/)).toBeVisible()
  expect(requests).toHaveLength(0)
})
it('shows unavailable business capability and retains case navigation',async()=>{
  committed=true;execution={...execution,pending:0,failed:1,reason_codes:['business_pipeline_unavailable']};open()
  expect(await screen.findByText(/Analysis is unavailable for this batch/)).toBeVisible()
  expect(screen.getByRole('link',{name:'View cases'})).toHaveAttribute('href',`/review?batch_id=${batch}`)
  expect(requests).toHaveLength(0)
})

it('distinguishes a pending retry from terminal failure',async()=>{
  committed=true;execution={...execution,reason_codes:['workflow_unavailable']};open()
  expect(await screen.findByText(/Analysis is waiting to retry/)).toBeVisible()
  expect(screen.queryByText(/Analysis could not finish for every case/)).not.toBeInTheDocument()
})
it('distinguishes stored completion from an accepted business outcome',async()=>{
  committed=true;execution={...execution,pending:0,completed:1,outcome_pending:1};open()
  expect(await screen.findByText(/Execution completed/)).toBeVisible()
  await userEvent.click(screen.getByText('Execution details'))
  expect(await screen.findByText(/1 completed result\(s\) await an accepted business outcome/)).toBeVisible()
})

it('shows a finished batch without inserting the workspace banner until progress is opened',async()=>{
  committed=true;execution={...execution,pending:0,completed:1};open()
  expect(await screen.findByText(/Execution completed/)).toBeVisible()
  await act(async()=>{await new Promise(resolve=>setTimeout(resolve,50))})
  expect(screen.queryByRole('region',{name:'Batch processing'})).not.toBeInTheDocument()
  await userEvent.click(screen.getByRole('button',{name:'View progress'}))
  expect(await screen.findByRole('dialog',{name:'Batch processing'})).toBeVisible()
  expect(screen.getByRole('region',{name:'Batch processing',hidden:true})).toBeInTheDocument()
  expect(requests).toHaveLength(0)
})

it('explains the active invoice capacity and disables oversized starts',async()=>{
  const original=globalThis.fetch
  vi.stubGlobal('fetch',vi.fn(async(path:string,init?:RequestInit)=>{
    if(path.endsWith('/analysis-readiness'))return new Response(JSON.stringify({allowed:false,owner_eligible:true,reason_codes:['analysis_capacity_exceeded'],invoice_count:100,invoice_limit:3,expected_context_generation:'1',configuration:cfg,submission:null}),{status:200,headers:{'content-type':'application/json'}})
    return original(path,init)
  }))
  open()
  expect(await screen.findByText('This batch has 100 invoices. Current analysis supports up to 3 invoices per batch. Your files are retained.')).toBeVisible()
  expect(screen.getByRole('button',{name:'Start analysis'})).toBeDisabled()
  expect(requests).toHaveLength(0)
})

it('explains line capacity without suggesting the invoice count is the problem',async()=>{
  const original=globalThis.fetch
  vi.stubGlobal('fetch',vi.fn(async(path:string,init?:RequestInit)=>{
    if(path.endsWith('/analysis-readiness'))return new Response(JSON.stringify({allowed:false,owner_eligible:true,reason_codes:['analysis_capacity_exceeded'],invoice_count:1,invoice_limit:100,line_count:1001,line_limit:1000,expected_context_generation:'1',configuration:cfg,submission:null}),{status:200})
    return original(path,init)
  }))
  open()
  expect(await screen.findByText('This batch has 1001 invoice lines. Current analysis supports up to 1000 lines per batch. Your files are retained.')).toBeVisible()
  expect(screen.getByRole('button',{name:'Start analysis'})).toBeDisabled()
})

it('explains unavailable large batch processing and preserves the upload',async()=>{
  reasons=['csv_worker_unavailable'];open()
  expect(await screen.findByText(/Large CSV analysis is temporarily unavailable/)).toBeVisible()
  expect(screen.getByRole('button',{name:'Start analysis'})).toBeDisabled()
  expect(requests).toHaveLength(0)
})

it.each([
 ['csv_reference_capacity_exceeded','CSV analysis supports up to 10 suppliers, 100 purchase order lines and 100 receipt lines. Reduce the reference rows; your files are retained.'],
 ['csv_byte_capacity_exceeded','CSV analysis supports up to 10 MB of original file data in total. Reduce the data size; your files are retained.'],
])('explains %s without blaming an in-capacity invoice count',async(code,message)=>{
 const original=globalThis.fetch
 vi.stubGlobal('fetch',vi.fn(async(path:string,init?:RequestInit)=>{
  if(path.endsWith('/analysis-readiness'))return new Response(JSON.stringify({allowed:false,owner_eligible:true,reason_codes:[code,'analysis_capacity_exceeded'],invoice_count:1,invoice_limit:100,expected_context_generation:'1',configuration:cfg,submission:null}),{status:200})
  return original(path,init)
 }))
 open()
 expect(await screen.findByText(message)).toBeVisible()
 expect(screen.queryByText(/This batch has 1 invoices/)).not.toBeInTheDocument()
 expect(screen.getByRole('button',{name:'Start analysis'})).toBeDisabled()
})
