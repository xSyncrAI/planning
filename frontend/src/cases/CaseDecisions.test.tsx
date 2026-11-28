import {StrictMode} from 'react'
import {afterEach,expect,it,vi} from 'vitest'
import {act,render,screen,within} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {CaseDecisions} from './CaseDecisions'
import {org} from './fixtures.test-support'
import {clearReviewRecovery,saveReviewDraft,verifyReviewAuthority} from './reviewRecovery'
import {actor,other,detail,eligibility,receipt,base,response,issue} from './decisions.test-support'
const json=(v:unknown,status=200)=>new Response(JSON.stringify(v),{status})
const props={org,detail,actorId:actor,owner:true,queueQuery:'cohort=review_required&limit=25',unauthorized:vi.fn(),onCommitted:vi.fn(),onCurrent:vi.fn(),onDenied:vi.fn(),onNext:vi.fn(),onQueue:vi.fn()}
function mount(extra={}){return render(<StrictMode><CaseDecisions {...props} {...extra}/></StrictMode>)}
async function open(){await userEvent.click(screen.getByRole('button',{name:'Prepare a decision'}));await screen.findByLabelText('Decision rationale')}
async function fill(){await open();await userEvent.click(screen.getByRole('checkbox'));await userEvent.type(screen.getByLabelText('Decision rationale'),receipt.rationale);await userEvent.type(screen.getByLabelText('Authority basis'),receipt.authority_basis);await userEvent.click(screen.getByRole('button',{name:'Review decision'}));await screen.findByRole('dialog')}
function writes(){return vi.mocked(fetch).mock.calls.filter(([p])=>p===base+'/decisions')}
afterEach(()=>{clearReviewRecovery();vi.unstubAllGlobals();vi.clearAllMocks()})
function transport(){vi.stubGlobal('fetch',vi.fn(async(p:string)=>response(p)))}
it('requires explicit preparation, scope, rationale and basis; shows independent blockers and dialog without writing',async()=>{
 transport();mount();expect(fetch).not.toHaveBeenCalled();await open()
 expect(screen.getByText(/Whole-analysis blockers: 2/)).toBeVisible()
 await userEvent.click(screen.getByRole('button',{name:'Review decision'}));expect(screen.getByRole('alert')).toHaveTextContent('Select eligible issues')
 await userEvent.type(screen.getByLabelText('Decision rationale'),receipt.rationale);await userEvent.type(screen.getByLabelText('Authority basis'),receipt.authority_basis)
 await userEvent.click(screen.getByRole('checkbox'));await userEvent.click(screen.getByRole('button',{name:'Review decision'}))
 const dialog=await screen.findByRole('dialog');expect(within(dialog).getByText(/Only selected issues/)).toBeVisible();expect(writes()).toHaveLength(0)
 await userEvent.click(within(dialog).getByRole('button',{name:'Back to edit decision'}));await vi.waitFor(()=>expect(screen.getByRole('button',{name:'Review decision'})).toHaveFocus())
 await userEvent.click(screen.getByRole('button',{name:'Cancel decision'}));expect(screen.getByRole('heading',{name:'Case decisions'})).toHaveFocus();expect(writes()).toHaveLength(0)
})
it('retains scope across bounded pages and clears it on context drift',async()=>{
 transport();vi.mocked(fetch).mockImplementation(async p=>String(p).includes('cursor=two')?json({...eligibility,items:[{...eligibility.items[0],issue_id:other,observation_id:issue}]}):String(p).includes('decision-context')?json({...eligibility,next_cursor:'two'}):response(String(p)))
 mount();await open();await userEvent.click(screen.getByRole('checkbox'));await userEvent.click(screen.getByRole('button',{name:'More decision observations'}));await screen.findByText('Issue '+other+' · Observation '+issue)
 expect(screen.getByText(/selected 1/)).toBeVisible();await userEvent.click(screen.getByRole('checkbox'));expect(screen.getByText(/selected 2/)).toBeVisible()
 expect(screen.getAllByRole('button',{name:/Remove Unit price/})).toHaveLength(2)
})
it('invalidates selected observations and private drafts if eligibility changes while paging',async()=>{
 transport();vi.mocked(fetch).mockImplementation(async p=>String(p).includes('cursor=two')?json({...eligibility,case_version:'2'}):String(p).includes('decision-context')?json({...eligibility,next_cursor:'two'}):response(String(p)))
 mount();await open();await userEvent.click(screen.getByRole('checkbox'));await userEvent.type(screen.getByLabelText('Decision rationale'),'PRIVATE REASON')
 await userEvent.click(screen.getByRole('button',{name:'More decision observations'}));await screen.findByRole('heading',{name:'Refresh decision eligibility required'})
 expect(screen.queryByDisplayValue('PRIVATE REASON')).toBeNull();expect(writes()).toHaveLength(0)
})
it('allows read-only roles to inspect receipts without fetching owner eligibility',async()=>{
 transport();mount({owner:false});expect(screen.queryByRole('button',{name:'Prepare a decision'})).toBeNull()
 await userEvent.click(screen.getByRole('button',{name:'Inspect recorded decisions'}));expect(await screen.findByText('Rationale: '+receipt.rationale)).toBeVisible()
 expect(screen.getByText(/Actor ID: bbbbbbbb/)).toBeVisible();expect(screen.getByText(/Historical record/)).toBeVisible()
 expect(vi.mocked(fetch).mock.calls.some(([p])=>String(p).includes('decision-context'))).toBe(false)
})
it('preserves a successful receipt when refresh fails and never submits another command',async()=>{
 let saved=false;transport();vi.mocked(fetch).mockImplementation(async p=>{if(p===base+'/decisions'){saved=true;return json(receipt)}if(p===base&&saved)return json({},503);return response(String(p))})
 mount();await fill();await userEvent.click(screen.getByRole('button',{name:'Save decision'}));expect(await screen.findByText(/Current state unavailable; receipt success/)).toBeVisible()
 expect(props.onCommitted).toHaveBeenCalledTimes(1);expect(props.onNext).not.toHaveBeenCalled();expect(writes()).toHaveLength(1)
 await userEvent.click(await screen.findByRole('button',{name:'Refresh current state'}));expect(writes()).toHaveLength(1);expect(screen.getByText('Rationale: '+receipt.rationale)).toBeVisible()
})
it('locks uncertain command and retries identical bytes without automatic replay',async()=>{
 let lost=true;transport();vi.mocked(fetch).mockImplementation(async p=>{if(p===base+'/decisions'&&lost){lost=false;throw new Error('response lost')}return response(String(p))})
 mount();await fill();await userEvent.click(screen.getByRole('button',{name:'Save decision'}));await screen.findByRole('heading',{name:'Decision outcome unconfirmed'})
 expect(writes()).toHaveLength(1);expect(screen.queryByLabelText('Decision rationale')).toBeNull();expect(screen.getByText(/Leaving or reloading discards/)).toBeVisible()
 await userEvent.click(screen.getByRole('button',{name:'Retry same decision'}));await screen.findByRole('heading',{name:'Decision recorded'})
 expect(writes()).toHaveLength(2);expect(writes()[0][1]?.body).toBe(writes()[1][1]?.body)
})
it.each(['input','unsupported'])('blocks %s resolution but permits local case-wide request when server allows it',async category=>{
 transport();vi.mocked(fetch).mockImplementation(async p=>String(p).includes('decision-context')?json({...eligibility,can_resolve:false,items:[{...eligibility.items[0],eligible:false,category,blocked_reason:'required_evidence_or_scope'}]}):response(String(p)))
 mount();await open();expect(screen.getByLabelText('Decision kind')).toHaveTextContent('Request information')
 await userEvent.type(screen.getByLabelText('Decision rationale'),receipt.rationale);await userEvent.type(screen.getByLabelText('Authority basis'),receipt.authority_basis);await userEvent.click(screen.getByRole('button',{name:'Review decision'}))
 expect(within(screen.getByRole('dialog')).getByText('Scope: Entire case')).toBeVisible();expect(screen.getByText(/no email is sent/)).toBeVisible()
})
it('fences late responses when case scope is unmounted',async()=>{
 let resolve!:(v:Response)=>void;vi.stubGlobal('fetch',vi.fn(p=>String(p).includes('decision-context')?new Promise<Response>(r=>{resolve=r}):Promise.resolve(response(String(p)))))
 const view=mount();await userEvent.click(screen.getByRole('button',{name:'Prepare a decision'}));view.unmount();await act(async()=>resolve(json(eligibility)))
 expect(props.onCurrent).not.toHaveBeenCalled();expect(writes()).toHaveLength(0)
})
it('pages immutable and legacy receipts with back navigation and a safe focus destination on error',async()=>{
 transport();const legacy={...receipt,receipt_available:false,rationale_url:base+'/values/decisions/'+receipt.decision_id}
 vi.mocked(fetch).mockImplementation(async p=>String(p).includes('/decisions?')?json({items:[String(p).includes('cursor=two')?legacy:receipt],next_cursor:String(p).includes('cursor=two')?null:'two'}):response(String(p)))
 mount({owner:false});await userEvent.click(screen.getByRole('button',{name:'Inspect recorded decisions'}));await userEvent.click(await screen.findByRole('button',{name:'More decisions'}))
 expect(await screen.findByText(/Recorded commit receipt unavailable/)).toBeVisible();await userEvent.click(screen.getByRole('button',{name:'Previous decisions'}));await screen.findByText('Rationale: '+receipt.rationale)
 vi.mocked(fetch).mockImplementation(async()=>json({},409));await userEvent.click(screen.getByRole('button',{name:'More decisions'}));await vi.waitFor(()=>expect(screen.getByRole('heading',{name:'Recorded decisions'})).toHaveFocus());expect(screen.queryByText('Rationale: '+receipt.rationale)).toBeNull()
})
it('saves a targeted local information request and refreshes the waiting state without dispatching analysis',async()=>{
 transport();let saved=false
 vi.mocked(fetch).mockImplementation(async p=>{
  if(p===base+'/decisions'){saved=true;const cmd=JSON.parse(writes().at(-1)![1]?.body as string);return json({...receipt,...cmd,kind:'request_more'})}
  if(p===base&&saved)return json({...detail,version:'2',status:'awaiting_information'})
  return response(String(p))
 })
 mount();await open();await userEvent.click(screen.getByLabelText('Decision kind'));await userEvent.click(screen.getByRole('option',{name:'Request information'}));await userEvent.click(screen.getByRole('checkbox'))
 await userEvent.type(screen.getByLabelText('Decision rationale'),receipt.rationale);await userEvent.type(screen.getByLabelText('Authority basis'),receipt.authority_basis);await userEvent.click(screen.getByRole('button',{name:'Review decision'}));await userEvent.click(screen.getByRole('button',{name:'Save decision'}))
 expect(await screen.findByText(/Current case: Awaiting information/)).toBeVisible();expect(JSON.parse(writes()[0][1]?.body as string).scopes).toEqual(receipt.scopes)
 expect(vi.mocked(fetch).mock.calls.some(([p])=>String(p).includes('/analysis'))).toBe(false)
})
it('rejects case-wide and preserves the rejection consequences on review',async()=>{
 transport();vi.mocked(fetch).mockImplementation(async p=>p===base+'/decisions'?json({...receipt,kind:'reject',scopes:[],committed_state:{...detail.state,current_outcome:'rejected'}}):response(String(p)))
 mount();await open();await userEvent.click(screen.getByLabelText('Decision kind'));await userEvent.click(screen.getByRole('option',{name:'Reject invoice'}))
 await userEvent.type(screen.getByLabelText('Decision rationale'),receipt.rationale);await userEvent.type(screen.getByLabelText('Authority basis'),receipt.authority_basis);await userEvent.click(screen.getByRole('button',{name:'Review decision'}))
 expect(screen.getByText(/makes other non-rejected batch analyses stale/)).toBeVisible();await userEvent.click(screen.getByRole('button',{name:'Save decision'}));await screen.findByRole('heading',{name:'Decision recorded'})
 expect(JSON.parse(writes()[0][1]?.body as string).scopes).toEqual([])
})
it('does not display stale scope or restore a late write after revoked access',async()=>{
 transport();vi.mocked(fetch).mockImplementation(async p=>p===base+'/decisions'?json({},403):response(String(p)))
 mount();await fill();await userEvent.click(screen.getByRole('button',{name:'Save decision'}));await screen.findByRole('heading',{name:'Refresh decision eligibility required'})
 expect(props.onDenied).toHaveBeenCalled();expect(screen.queryByText('Rationale: '+receipt.rationale)).toBeNull();expect(props.onNext).not.toHaveBeenCalled()
})
it('Save & next requires a receipt and fresh detail then reads the preserved queue; read retries cannot repeat save',async()=>{
 transport();let nextFail=true
 vi.mocked(fetch).mockImplementation(async p=>String(p).startsWith(`/api/v1/organizations/${org}/cases?`)?nextFail?json({},503):json({items:[],total_count:'0',next_cursor:null,next_url:null}):response(String(p)))
 mount();await fill();await userEvent.click(screen.getByRole('button',{name:'Save & next'}));await screen.findByText('Next-case search did not finish.')
 expect(writes()).toHaveLength(1);expect(props.onQueue).not.toHaveBeenCalled();nextFail=false
 await userEvent.click(await screen.findByRole('button',{name:'Retry next-case search'}));await vi.waitFor(()=>expect(props.onQueue).toHaveBeenCalledTimes(1));expect(writes()).toHaveLength(1)
})
it('reads legacy rationale in explicit bounded fragments, preserving Unicode text without inventing receipt state',async()=>{
 const legacy={...receipt,receipt_available:false,rationale_url:base+'/values/decisions/'+receipt.decision_id}
 transport();vi.mocked(fetch).mockImplementation(async p=>String(p).includes('/decisions?')?json({items:[legacy],next_cursor:null}):String(p).includes('/values/decisions/')?String(p).includes('offset=2')?json({encoding:'text',text:'remaining',offset:2,next_offset:null,next_url:null}):json({encoding:'text',text:'😀a',offset:0,next_offset:2,next_url:legacy.rationale_url+'?offset=2'}):response(String(p)))
 mount({owner:false});await userEvent.click(screen.getByRole('button',{name:'Inspect recorded decisions'}));await userEvent.click(await screen.findByRole('button',{name:'Inspect legacy rationale'}));expect(await screen.findByText('😀a')).toBeVisible()
 await userEvent.click(screen.getByRole('button',{name:'Next rationale fragment'}));expect(await screen.findByText('remaining')).toBeVisible();expect(screen.getByRole('heading',{name:'Legacy rationale fragment'})).toHaveFocus();expect(screen.queryByText(/Recorded commit outcome/)).toBeNull()
})
it('clears drafts on owner-role loss and does not let the old context reappear',async()=>{
 transport();const view=mount();await open();await userEvent.type(screen.getByLabelText('Decision rationale'),'PRIVATE DRAFT')
 view.rerender(<StrictMode><CaseDecisions {...props} owner={false}/></StrictMode>);expect(screen.queryByDisplayValue('PRIVATE DRAFT')).toBeNull();expect(screen.queryByRole('button',{name:'Review decision'})).toBeNull();expect(screen.queryByRole('button',{name:'Prepare a decision'})).toBeNull()
})
it('retains focus on a surviving control when the reader moves while receipt pagination is pending',async()=>{
 transport();let finish!:(r:Response)=>void
 vi.mocked(fetch).mockImplementation(async p=>String(p).includes('cursor=two')?new Promise<Response>(r=>{finish=r}):String(p).includes('/decisions?')?json({items:[receipt],next_cursor:'two'}):response(String(p)))
 mount({owner:false});await userEvent.click(screen.getByRole('button',{name:'Inspect recorded decisions'}));await userEvent.click(await screen.findByRole('button',{name:'More decisions'}))
 const surviving=screen.getByRole('button',{name:'Inspect recorded decisions'});surviving.focus()
 await act(async()=>finish(json({items:[],next_cursor:null})));expect(surviving).toHaveFocus()
})
it('invalidates a prepared draft when the workspace refreshes to another case version',async()=>{
 transport();const view=mount();await open();await userEvent.type(screen.getByLabelText('Decision rationale'),'PRIVATE OLD VERSION')
 view.rerender(<StrictMode><CaseDecisions {...props} detail={{...detail,version:'2'}}/></StrictMode>);await screen.findByRole('heading',{name:'Refresh decision eligibility required'});expect(screen.queryByDisplayValue('PRIVATE OLD VERSION')).toBeNull();expect(writes()).toHaveLength(0)
})
it('requires explicit abandonment after uncertainty, warns about possible commit and never resubmits on abandonment or inspection',async()=>{
 transport();vi.mocked(fetch).mockImplementation(async p=>p===base+'/decisions'?Promise.reject(new Error('response lost')):response(String(p)))
 const confirm=vi.fn().mockReturnValueOnce(false).mockReturnValueOnce(true);vi.stubGlobal('confirm',confirm)
 mount();await fill();await userEvent.click(screen.getByRole('button',{name:'Save decision'}));await screen.findByRole('heading',{name:'Decision outcome unconfirmed'})
 await userEvent.click(await screen.findByRole('button',{name:'Abandon local retry'}));expect(screen.getByRole('button',{name:'Retry same decision'})).toBeVisible()
 await userEvent.click(screen.getByRole('button',{name:'Abandon local retry'}));await screen.findByRole('heading',{name:'Refresh decision eligibility required'});expect(screen.getByText(/Retry abandoned; a decision may already be saved/)).toBeVisible()
 expect(confirm).toHaveBeenCalledWith(expect.stringContaining('does not undo it'))
 await userEvent.click(screen.getByRole('button',{name:'Inspect recorded decisions'}));await screen.findByText('Rationale: '+receipt.rationale);expect(writes()).toHaveLength(1)
})

it('restores recovered uncertainty, gates replacement, and allows fresh preparation only after confirmed abandonment',async()=>{
 const command={kind:'resolve',expected_case_version:'1',idempotency_key:other,rationale:receipt.rationale,authority_basis:receipt.authority_basis,scopes:receipt.scopes,provenance_ids:[]}
 verifyReviewAuthority({user:{id:actor,email:'synthetic@example.test',display_name:'Synthetic'},expires_at:'2099-01-01T00:00:00Z',memberships:[{organization_id:org,organization_name:'Synthetic',role:'owner'}]},org,'/review/'+detail.id)
 saveReviewDraft({caseId:detail.id,caseVersion:'1',inputRevision:'1',kind:'decision',values:{kind:'resolve',rationale:receipt.rationale,basis:receipt.authority_basis,issues:[issue+':'+other],uncertain:true},command:JSON.stringify(command),context:JSON.stringify({...eligibility,items:[],next_cursor:null})},'decision',detail.id)
 transport();mount();expect(screen.queryByRole('button',{name:'Prepare a decision'})).toBeNull();expect(fetch).not.toHaveBeenCalled()
 await userEvent.click(screen.getByRole('button',{name:'Restore decision draft'}));await screen.findByRole('heading',{name:'Decision outcome unconfirmed'});expect(writes()).toHaveLength(0)
 vi.spyOn(window,'confirm').mockReturnValue(true);await userEvent.click(screen.getByRole('button',{name:'Abandon local retry'}));await userEvent.click(await screen.findByRole('button',{name:'Refresh decision eligibility'}));await screen.findByLabelText('Decision rationale');expect(writes()).toHaveLength(0);vi.restoreAllMocks()
})
it.each(['Resolve exception','Request information','Reject'])('opens %s with fresh eligibility without submitting a decision',async(label)=>{
 transport();mount()
 await userEvent.click(screen.getByRole('button',{name:label}))
 await screen.findByLabelText('Decision rationale')
 expect(writes()).toHaveLength(0)
 expect(screen.getByLabelText('Decision kind')).toHaveTextContent(label==='Resolve exception'?'Resolve selected issues':label==='Reject'?'Reject invoice':'Request information')
 expect(vi.mocked(fetch).mock.calls.some(([p])=>String(p).includes('decision-context'))).toBe(true)
})
it('requires scope and rationale after the initial Save & next action',async()=>{
 transport();mount();await userEvent.click(screen.getByRole('button',{name:'Save & next'}))
 expect(await screen.findByText(/Nothing is saved until confirmation/)).toBeVisible()
 expect(writes()).toHaveLength(0)
 await userEvent.click(screen.getByRole('button',{name:'Review decision'}))
 expect(screen.getByRole('alert')).toHaveTextContent('Select eligible issues')
 expect(writes()).toHaveLength(0)
})
