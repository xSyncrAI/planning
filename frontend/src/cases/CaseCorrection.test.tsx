import {StrictMode} from 'react'
import {afterEach,expect,it,vi} from 'vitest'
import {act,render,screen,within} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {MemoryRouter} from 'react-router'
import {CaseCorrection} from './CaseCorrection'
import {App} from '../app/App'
import {createSessionRuntime} from '../session/runtime'
import type {CaseDetail} from './api'
import {org,id,row} from './fixtures.test-support'
const a='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',b='bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',c='cccccccc-cccc-4ccc-8ccc-cccccccccccc'
const base=`/api/v1/organizations/${org}/cases/${id}`
const detail=row({batch_id:c,accepted_analysis:null}) as CaseDetail
const context={input_revision:'1',case_version:'1',accepted_result_id:null,analysis_current:false}
const line={id:a,line_id:b,line_number:2,po_line_number:1,item_code:'Widget',quantity:'40.0000',unit:'EA',unit_price:'105.0000',line_amount:'4200.0000'}
const source={id:a,document_id:c,field_path:'invoice.po_number',location_kind:'csv',record_number:2,column_name:'po_number',page:null,header_name:null,char_start:null,char_end:null,method:'csv',text_url:base+'/values/citations/'+a,document_provenance_url:`/api/v1/organizations/${org}/documents/${c}/provenance`}
const receipt={command_id:c,changed:true,input_revision:'2',case_version:'2',batch_context_generation:'2',correction_url:base+'/corrections/'+c,case_url:base}
const json=(v:unknown,status=200)=>new Response(JSON.stringify(v),{status}),page=(items:unknown[],extra={})=>({items,next_cursor:null,next_url:null,context,...extra})
const props={org,detail,actorId:b,unauthorized:vi.fn(),onRefresh:vi.fn(),onSaved:vi.fn()}
function transport(path:string){
 if(path===base+'/lines')return json(page([line]))
 if(path===base+'/citations'||path===base+'/citations?limit=1')return json(page([source,{...source,id:b,document_id:null,location_kind:'derived',text_url:base+'/values/citations/'+b,document_provenance_url:null}]))
 if(path===base+'/history?limit=1')return json({context})
 if(path===base+'/values/citations/'+a)return json({text:'PO-1045',offset:0,encoding:'text',next_offset:null,next_url:null})
 if(path==='/api/v1/auth/csrf')return json({csrf_token:'x'.repeat(43)})
 if(path===base+'/corrections')return json(receipt)
 return json({},404)
}
function open(){vi.stubGlobal('fetch',vi.fn(async(path:string)=>transport(path)));return render(<StrictMode><CaseCorrection {...props}/></StrictMode>)}
async function prepare(){await userEvent.click(screen.getByRole('button',{name:'Prepare a correction'}));await screen.findByRole('radio')}
async function fill(){await prepare();await userEvent.clear(screen.getByLabelText('Replacement value (raw text)'));await userEvent.type(screen.getByLabelText('Replacement value (raw text)'),'PO-1045');await userEvent.type(screen.getByLabelText('Reason for correction'),'Verified the PO against the invoice.');await userEvent.click(screen.getByRole('radio'));await userEvent.click(screen.getByRole('button',{name:'Review correction'}))}
function writes(){return vi.mocked(fetch).mock.calls.filter(([p])=>p===base+'/corrections')}
afterEach(()=>{vi.unstubAllGlobals();vi.clearAllMocks()})
it('does not load or write on mount, requires evidence/rationale and an explicit review then save',async()=>{
 open();expect(fetch).not.toHaveBeenCalled();await prepare()
 expect(screen.getAllByRole('radio')).toHaveLength(1);expect(screen.getByText(/Source document · cccccccc/)).toBeVisible()
 await userEvent.click(screen.getByRole('button',{name:'Review correction'}));expect(screen.getByRole('alert')).toHaveTextContent('Choose a source citation');expect(writes()).toHaveLength(0)
 await userEvent.type(screen.getByLabelText('Reason for correction'),'Verified source');await userEvent.click(screen.getByRole('radio'))
 await userEvent.click(screen.getByRole('button',{name:'Review correction'}));expect(screen.getByRole('heading',{name:'Review correction'})).toHaveFocus();expect(writes()).toHaveLength(0)
 expect(screen.getByRole('status')).toHaveTextContent('including other invoices');expect(screen.getByRole('status')).toHaveTextContent('does not recalculate')
 await userEvent.click(screen.getByRole('button',{name:'Save correction'}));await vi.waitFor(()=>expect(props.onSaved).toHaveBeenCalledWith(receipt,expect.any(HTMLElement)));expect(writes()).toHaveLength(1)
})
it('cancel and back-to-edit never write or request CSRF',async()=>{
 open();await fill();await userEvent.click(screen.getByRole('button',{name:'Back to edit'}));expect(screen.getByLabelText('Replacement value (raw text)')).toHaveValue('PO-1045')
 await userEvent.click(screen.getByRole('button',{name:'Cancel correction'}));expect(screen.getByRole('button',{name:'Prepare a correction'})).toBeVisible()
 expect(writes()).toHaveLength(0);expect(vi.mocked(fetch).mock.calls.some(([p])=>p==='/api/v1/auth/csrf')).toBe(false)
 await prepare();expect(screen.getByLabelText('Replacement value (raw text)')).toHaveValue('PO-1');expect(screen.getByLabelText('Reason for correction')).toHaveValue('')
})
it('sends explicit null when clearing a value, without turning it into empty text',async()=>{
 open();await prepare();await userEvent.click(screen.getByLabelText('Clear value (record it as missing)'));await userEvent.type(screen.getByLabelText('Reason for correction'),'PO not present in the source.');await userEvent.click(screen.getByRole('radio'))
 await userEvent.click(screen.getByRole('button',{name:'Review correction'}));expect(screen.getByText('Proposed raw replacement: No value (missing)')).toBeVisible()
 await userEvent.click(screen.getByRole('button',{name:'Save correction'}));await vi.waitFor(()=>expect(writes()).toHaveLength(1));expect(JSON.parse(writes()[0][1]?.body as string).fields[0]).toEqual({field:'po_number',replacement_raw:null,citation_ids:[a]})
})
it('binds unit-price edits to the stable line ID and preserves exact raw decimals',async()=>{
 open();await prepare();await userEvent.click(screen.getByLabelText('Invoice or line'));await userEvent.click(screen.getByRole('option',{name:/Line 2/}));await userEvent.click(screen.getByLabelText('Field to correct'));await userEvent.click(screen.getByRole('option',{name:'Unit price'}))
 expect(screen.getByLabelText('Replacement value (raw text)')).toHaveValue('105.0000');await userEvent.clear(screen.getByLabelText('Replacement value (raw text)'));await userEvent.type(screen.getByLabelText('Replacement value (raw text)'),'100.5000');await userEvent.type(screen.getByLabelText('Reason for correction'),'Confirmed source value');await userEvent.click(screen.getByRole('radio'));await userEvent.click(screen.getByRole('button',{name:'Review correction'}));await userEvent.click(screen.getByRole('button',{name:'Save correction'}))
 await vi.waitFor(()=>expect(writes()).toHaveLength(1));expect(JSON.parse(writes()[0][1]?.body as string).fields[0]).toEqual({line_id:b,field:'unit_price',replacement_raw:'100.5000',citation_ids:[a]})
})
it('does not write on quote reads and renders source text as plain text',async()=>{
 open();await prepare();await userEvent.click(screen.getByRole('radio'));vi.mocked(fetch).mockImplementation(async p=>p===base+'/values/citations/'+a?json({text:'<img src=x onerror=alert(1)>',offset:0,encoding:'text',next_offset:null,next_url:null}):transport(String(p)))
 await userEvent.click(screen.getByRole('button',{name:'Show selected source value'}));expect(await screen.findByText('<img src=x onerror=alert(1)>')).toBeVisible();expect(document.querySelector('img')).toBeNull();expect(writes()).toHaveLength(0)
})
it.each([403,409])('clears drafts after a source %s rather than letting stale evidence be submitted',async status=>{
 open();await prepare();await userEvent.type(screen.getByLabelText('Reason for correction'),'PRIVATE DRAFT');await userEvent.click(screen.getByRole('radio'))
 vi.mocked(fetch).mockImplementation(async()=>json({},status));await userEvent.click(screen.getByRole('button',{name:'Show selected source value'}))
 expect(await screen.findByRole('heading',{name:'Refresh required'})).toHaveFocus();expect(screen.queryByDisplayValue('PRIVATE DRAFT')).not.toBeInTheDocument();expect(screen.queryByRole('button',{name:'Review correction'})).not.toBeInTheDocument();expect(writes()).toHaveLength(0)
})
it('locks an uncertain command, sends no automatic retry and retries the same body explicitly',async()=>{
 open();await fill();let attempts=0
 vi.mocked(fetch).mockImplementation(async p=>p===base+'/corrections'?++attempts===1?Promise.reject(Error('PRIVATE CANARY')):json(receipt):transport(String(p)))
 await userEvent.click(screen.getByRole('button',{name:'Save correction'}));expect(await screen.findByRole('heading',{name:'Correction outcome unconfirmed'})).toHaveFocus()
 expect(attempts).toBe(1);expect(screen.queryByLabelText('Replacement value (raw text)')).not.toBeInTheDocument();expect(document.body).not.toHaveTextContent('PRIVATE CANARY')
 await userEvent.click(screen.getByRole('button',{name:'Retry same correction'}));await vi.waitFor(()=>expect(props.onSaved).toHaveBeenCalledOnce());expect(writes()[0][1]?.body).toEqual(writes()[1][1]?.body)
})
it('blocks repeated save clicks while a response is pending',async()=>{
 open();await fill();let release!:(r:Response)=>void
 vi.mocked(fetch).mockImplementation(async p=>p===base+'/corrections'?new Promise<Response>(r=>{release=r}):transport(String(p)))
 const save=screen.getByRole('button',{name:'Save correction'});await userEvent.click(save);await userEvent.click(save);await vi.waitFor(()=>expect(release).toBeTypeOf('function'));expect(writes()).toHaveLength(1)
 await act(async()=>release(json(receipt)));expect(props.onSaved).toHaveBeenCalledOnce()
})
it.each([401,403,404,409])('blocks editing after a write %s and exposes only a fresh case read',async status=>{
 open();await fill();vi.mocked(fetch).mockImplementation(async p=>p===base+'/corrections'?json({private:'CANARY'},status):transport(String(p)))
 await userEvent.click(screen.getByRole('button',{name:'Save correction'}));await screen.findByRole('heading',{name:'Refresh required'});expect(screen.queryByRole('button',{name:'Save correction'})).not.toBeInTheDocument();expect(document.body).not.toHaveTextContent('CANARY');expect(props.unauthorized).toHaveBeenCalledTimes(status===401?1:0)
})
it('allows an explicit corrected command after validation rejection without reusing the old key',async()=>{
 open();await fill();let sent=0;vi.mocked(fetch).mockImplementation(async p=>p===base+'/corrections'?++sent===1?json({},422):json(receipt):transport(String(p)))
 await userEvent.click(screen.getByRole('button',{name:'Save correction'}));await screen.findByLabelText('Replacement value (raw text)');await userEvent.type(screen.getByLabelText('Replacement value (raw text)'),'X');await userEvent.click(screen.getByRole('button',{name:'Review correction'}));await userEvent.click(screen.getByRole('button',{name:'Save correction'}));await vi.waitFor(()=>expect(props.onSaved).toHaveBeenCalledOnce())
 expect(JSON.parse(writes()[0][1]?.body as string).idempotency_key).not.toBe(JSON.parse(writes()[1][1]?.body as string).idempotency_key)
})
it.each(['version','input_revision','accepted_analysis'])('discards a draft on an independent %s scope change',async field=>{
 const v=open();await prepare();await userEvent.type(screen.getByLabelText('Reason for correction'),'PRIVATE DRAFT')
 const next={...detail,[field]:field==='accepted_analysis'?{id:a,current:true}:'2'};v.rerender(<CaseCorrection {...props} detail={next}/>);expect(screen.queryByDisplayValue('PRIVATE DRAFT')).not.toBeInTheDocument();expect(screen.getByRole('button',{name:'Prepare a correction'})).toBeVisible()
})
it('ignores a late write 401 after changing cases, including its session callback',async()=>{
 const v=open();await fill();let release!:(r:Response)=>void
 vi.mocked(fetch).mockImplementation(async p=>p===base+'/corrections'?new Promise<Response>(r=>{release=r}):transport(String(p)))
 await userEvent.click(screen.getByRole('button',{name:'Save correction'}));await vi.waitFor(()=>expect(release).toBeTypeOf('function'));v.rerender(<CaseCorrection {...props} detail={{...detail,id:b}}/>);await act(async()=>release(json({},401)));expect(props.unauthorized).not.toHaveBeenCalled();expect(props.onSaved).not.toHaveBeenCalled()
})
it.each(['id','current'])('discards a draft when only accepted-analysis %s changes',async key=>{
 const d={...detail,accepted_analysis:{id:a,current:false}},ctx={...context,accepted_result_id:a}
 vi.stubGlobal('fetch',vi.fn(async p=>{const r=transport(String(p)),v=await r.json();return json({...v,...('context'in v?{context:ctx}:{})},r.status)}))
 const view=render(<CaseCorrection {...props} detail={d}/>);await prepare();await userEvent.type(screen.getByLabelText('Reason for correction'),'PRIVATE DRAFT')
 view.rerender(<CaseCorrection {...props} detail={{...d,accepted_analysis:key==='id'?{id:b,current:false}:{id:a,current:true}}}/>)
 expect(screen.queryByDisplayValue('PRIVATE DRAFT')).not.toBeInTheDocument();expect(screen.getByRole('button',{name:'Prepare a correction'})).toBeVisible()
})
it('pages sources and lines forward/back without replacing a selected correction target',async()=>{
 open();vi.mocked(fetch).mockImplementation(async p=>p===base+'/lines'?json(page([line],{next_cursor:'L',next_url:base+'/lines?cursor=L'})):p===base+'/lines?cursor=L'?json(page([{...line,id:c,line_id:c,line_number:3}])):p===base+'/citations'?json(page([source],{next_cursor:'S',next_url:base+'/citations?cursor=S'})):p===base+'/citations?cursor=S'?json(page([{...source,id:c,column_name:'quantity',record_number:3,text_url:base+'/values/citations/'+c}])):transport(String(p)))
 await prepare();await userEvent.click(screen.getByLabelText('Invoice or line'));await userEvent.click(screen.getByRole('option',{name:/Line 2/}));await userEvent.type(screen.getByLabelText('Reason for correction'),'Retain rationale');await userEvent.click(screen.getByRole('radio'))
 await userEvent.click(screen.getByRole('button',{name:'More invoice lines'}));await screen.findByRole('button',{name:'Previous invoice lines'});expect(screen.getByLabelText('Invoice or line')).toHaveTextContent('Line 2');await userEvent.click(screen.getByRole('button',{name:'Previous invoice lines'}))
 await userEvent.click(screen.getByRole('button',{name:'More source citations'}));await screen.findByRole('button',{name:'Previous source citations'});expect(screen.getByText(/Selected source:/)).toHaveTextContent('CSV row 2');await userEvent.click(screen.getByRole('button',{name:'Previous source citations'}));expect(await screen.findByRole('radio')).toBeChecked();expect(screen.getByLabelText('Reason for correction')).toHaveValue('Retain rationale')
})
it.each(['owner','reviewer','viewer'])('wires role %s through the real case route, clears stale private panels on success, and refreshes explicitly',async role=>{
 const profile={user:{id:b,display_name:'Synthetic Owner',email:'owner@example.test'},expires_at:'2099-01-01T00:00:00Z',memberships:[{organization_id:org,organization_name:'Org',role}]};let accepted=false
 vi.stubGlobal('matchMedia',vi.fn((q:string)=>({matches:q.includes('min-width'),media:q,addEventListener:vi.fn(),removeEventListener:vi.fn()})));vi.stubGlobal('scrollTo',vi.fn())
 vi.stubGlobal('fetch',vi.fn(async p=>{
  if(p==='/api/v1/auth/me')return json(profile)
  if(p===base)return json({...detail,accepted_analysis:{id:a,current:!accepted},...(accepted?{version:'2',input_revision:'2',po_number:'PO-1045'}:{})})
  if(p===base+'/corrections'){accepted=true;return json(receipt)}
  const r=transport(String(p)),v=await r.json()
  return json({...v,...('context'in v?{context:{input_revision:accepted?'2':'1',case_version:accepted?'2':'1',accepted_result_id:a,analysis_current:!accepted}}:{})},r.status)
 }))
 render(<MemoryRouter initialEntries={['/review/'+id]}><App runtime={createSessionRuntime()}/></MemoryRouter>);await screen.findByText('Purchase order: PO-1')
 if(role!=='owner'){expect(screen.queryByRole('region',{name:'Correct invoice fields'})).not.toBeInTheDocument();expect(screen.queryByRole('button',{name:'Prepare a correction'})).not.toBeInTheDocument();return}
 expect(screen.getByRole('heading',{name:'Reconciliation checks'})).toBeVisible()
 await fill();await userEvent.click(screen.getByRole('button',{name:'Save correction'}));expect(await screen.findByRole('heading',{name:'Correction recorded'})).toHaveFocus();expect(screen.queryByText('Purchase order: PO-1')).not.toBeInTheDocument();expect(screen.queryByRole('heading',{name:'Case history'})).not.toBeInTheDocument();expect(screen.queryByRole('heading',{name:'Reconciliation checks'})).not.toBeInTheDocument()
 expect(screen.getByRole('alert')).toHaveTextContent('No checks were rerun');await userEvent.click(within(screen.getByRole('alert')).getByRole('button',{name:'Refresh case'}));expect(await screen.findByText('Purchase order: PO-1045')).toBeVisible()
})
