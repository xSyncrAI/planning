import {afterEach,it,expect,vi} from 'vitest'
import {render,screen} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import {CaseRelationships} from './CaseRelationships'
import {org,id,row} from './fixtures.test-support'
import type {CaseDetail} from './api'
import {clearReviewRecovery} from './reviewRecovery'
const targetId='aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',citationId='bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb',doc='cccccccc-cccc-4ccc-8ccc-cccccccccccc',base=`/api/v1/organizations/${org}/cases/${id}`
const detail={...row(),accepted_analysis:null} as CaseDetail
const readContext={input_revision:'1',case_version:'1',accepted_result_id:null,analysis_current:false}
const context={case_id:id,input_revision:'1',case_version:'1',batch_context_generation:'1',relation:'supplier',line_id:null}
const target={id:targetId,document_id:doc,source_record_id:doc,label:'Supplier evidence',can_confirm:true,blocked_reason:null,link_id:doc,state:'candidate'}
const citation={id:citationId,document_id:doc,field_path:'supplier_id',location_kind:'csv',record_number:2,column_name:'Supplier',page:null,header_name:null,char_start:null,char_end:null,excerpt:'SUP-1',incomplete:false}
const receipt={command_id:doc,changed:true,input_revision:'2',case_version:'2',batch_context_generation:'2',correction_url:base+'/corrections/'+doc,case_url:base}
const json=(v:unknown,status=200)=>new Response(JSON.stringify(v),{status})
const props={org,detail,actorId:doc,unauthorized:vi.fn(),onRefresh:vi.fn(),onSaved:vi.fn()}
function transport(url:string){if(url===base+'/lines?limit=25')return json({context:readContext,items:[],next_cursor:null,next_url:null});if(url===base+'/link-targets?relation=supplier&limit=25')return json({context,items:[target],next_cursor:null,next_url:null});if(url===base+'/link-targets/supplier/'+targetId+'/citations?limit=25')return json({context,items:[citation],next_cursor:null,next_url:null});if(url===base+'/history?limit=1')return json({context:readContext});if(url==='/api/v1/auth/csrf')return json({csrf_token:'x'.repeat(43)});if(url===base+'/corrections')return json(receipt);return json({},404)}
afterEach(()=>{vi.unstubAllGlobals();vi.clearAllMocks();clearReviewRecovery()})
it.each([['Record candidate','candidate'],['Confirm compatible evidence','confirm'],['Reject current candidate','reject'],['Remove current relationship','remove']])('reviews and submits %s as one existing correction operation',async(label,action)=>{
 vi.stubGlobal('fetch',vi.fn(async(url:string)=>transport(url)));render(<CaseRelationships {...props}/>);expect(fetch).not.toHaveBeenCalled()
 await userEvent.click(screen.getByRole('button',{name:'Inspect relationships'}));await userEvent.click(await screen.findByRole('button',{name:'Find targets'}));await userEvent.click(await screen.findByRole('button',{name:'Inspect target evidence'}));await userEvent.click(await screen.findByRole('radio'))
 await userEvent.click(screen.getByRole('combobox',{name:'Relationship action'}));await userEvent.click(screen.getByRole('option',{name:label}));await userEvent.type(screen.getByLabelText('Reason for relationship change'),'Verified against original supplier evidence.');await userEvent.click(screen.getByRole('button',{name:'Review relationship change'}))
 expect(vi.mocked(fetch).mock.calls.filter(([u])=>u===base+'/corrections')).toHaveLength(0)
 await userEvent.click(screen.getByRole('button',{name:'Save relationship change'}));await vi.waitFor(()=>expect(props.onSaved).toHaveBeenCalledWith(receipt,expect.any(HTMLElement)))
 const call=vi.mocked(fetch).mock.calls.find(([u])=>u===base+'/corrections')!,body=JSON.parse(call[1]!.body as string);expect(body.fields).toEqual([]);expect(body.links).toEqual([{action,relation:'supplier',target_id:targetId,...(['reject','remove'].includes(action)?{link_id:doc}:{}),citation_ids:[citationId]}]);expect(body.expected_case_version).toBe('1')
})
it('blocks editing on stale discovery and focuses the safe warning',async()=>{vi.stubGlobal('fetch',vi.fn(async(url:string)=>url.includes('/link-targets?')?json({},409):transport(url)));render(<CaseRelationships {...props}/>);await userEvent.click(screen.getByRole('button',{name:'Inspect relationships'}));await userEvent.click(await screen.findByRole('button',{name:'Find targets'}));expect(await screen.findByRole('heading',{name:'Refresh required'})).toHaveFocus();expect(screen.queryByRole('button',{name:'Review relationship change'})).toBeNull()})
