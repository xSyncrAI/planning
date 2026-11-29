import {afterEach,it,expect,vi} from 'vitest'
import {render,screen} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import examples from '../../contracts/releases/21.1.1/examples/history.json'
import {CaseRunHistory} from './CaseRunHistory'
import {clearReviewRecovery} from './reviewRecovery'
const wire=structuredClone(examples.find(v=>v.name==='retained logical run')!.value) as any
const org=wire.context.organization_id,caseId=wire.context.case_id,run=wire.items[0],base=`/api/v1/organizations/${org}/cases/${caseId}`,path=run.detail_url
const context={...wire.context,current_accepted_result_id:org,selected_run_is_accepted:false,current_analysis_fresh:false}
const valueId='01000000-0000-0000-0000-000000000009',valueUrl=path+'/values/checks/'+valueId+'?cursor=pinned'
const props={org,caseId,unauthorized:vi.fn(),onDenied:vi.fn(),onRefresh:vi.fn()}
const json=(v:unknown,status=200)=>new Response(JSON.stringify(v),{status})
const detail={context,run:{...run,accepted:false,analysis_current:false},inputs_url:path+'/inputs',checks_url:path+'/checks',explanation_url:path+'/explanation',citations_url:path+'/citations',participations_url:path+'/participations',decisions_url:path+'/decisions',corrections_url:base+'/corrections',decision_receipts_url:base+'/decisions',versions_url:null}
afterEach(()=>{vi.unstubAllGlobals();clearReviewRecovery()})
it('pins older run findings and assembles complete Unicode JSON before structured display',async()=>{
 vi.stubGlobal('fetch',vi.fn())
 // The wire offsets count Unicode code points, including the astral symbol once.
 const prefix='{"amount":"1.2300","value":"😀';const offset=[...prefix].length
 vi.mocked(fetch).mockImplementation(async(input)=>{const url=String(input);return url===base+'/runs?limit=25'?json({...wire,context,items:[detail.run]}):url===path?json(detail):url===path+'/checks?limit=25'?json({context,items:[{id:valueId,kind:'checks',label:'Historical total',value_preview:'incomplete preview',incomplete:true,value_url:valueUrl}],next_cursor:null,next_url:null}):url===valueUrl?json({context,offset:0,text:prefix,next_offset:offset,next_url:valueUrl+'&offset='+offset,encoding:'json'}):url===valueUrl+'&offset='+offset?json({context,offset,text:'","missing":null}',next_offset:null,next_url:null,encoding:'json'}):json({},404)})
 render(<CaseRunHistory {...props}/>);expect(fetch).not.toHaveBeenCalled()
 await userEvent.click(screen.getByRole('button',{name:'Analysis runs'}));await userEvent.click(await screen.findByRole('button',{name:'Inspect run'}));expect(await screen.findByText(/This is not the currently accepted result/)).toBeVisible()
 expect(screen.getByText('Business pack version: '+run.configuration.pack_version)).toBeVisible()
 expect(screen.queryByText(/definition_fingerprint/)).not.toBeInTheDocument()
 await userEvent.click(screen.getByRole('button',{name:'Checks'}));await screen.findByText('incomplete preview');expect(screen.queryByText(/complete recorded JSON/)).toBeNull()
 await userEvent.click(screen.getByRole('button',{name:'Inspect exact value'}));await screen.findByText(/incomplete JSON fragment/);expect(screen.queryByText(/complete recorded JSON/)).toBeNull();await userEvent.click(screen.getByRole('button',{name:'Continue exact value'}));expect(await screen.findByText(/"amount": "1.2300"/)).toHaveTextContent('"missing": null')
 expect(vi.mocked(fetch).mock.calls.every(([u,init])=>String(u).includes('/runs')&&(!init||init.method===undefined))).toBe(true)
})
it('never substitutes findings when a run has not produced them',async()=>{
 vi.stubGlobal('fetch',vi.fn(async(url:string)=>url.includes('/runs?')?json({...wire,items:[{...run,processing:'pending',availability:'not_produced'}]}):json({...detail,context:{...context,availability:'not_produced'},run:{...detail.run,availability:'not_produced',processing:'pending'}})))
 render(<CaseRunHistory {...props}/>);await userEvent.click(screen.getByRole('button',{name:'Analysis runs'}));await userEvent.click(await screen.findByRole('button',{name:'Inspect run'}));expect(await screen.findByText(/No current findings are substituted/)).toBeVisible()
})
it.each([['changed scope preserves acceptance authority','Applicable'],['unknown legacy acceptance','Unknown']])('separates committed state from acceptance/current applicability: %s',async(name,acceptance)=>{
 const observations=structuredClone(examples.find(v=>v.name===name)!.value) as any;observations.context=context;const observation=observations.items[0]
 const committed={decision_id:observation.decision_id,case_id:caseId,actor_id:org,kind:'resolve',rationale:'Recorded owner review.',authority_basis:'Owner authority',scopes:[{issue_id:org,observation_id:valueId}],provenance_ids:[],created_at:'2026-11-26T00:00:00Z',expected_case_version:'3',resulting_case_version:'4',committed_state:{processing:'completed',analysis_freshness:'current',current_outcome:'human_resolved',last_accepted_outcome:'awaiting_review',can_close:true}}
 vi.stubGlobal('fetch',vi.fn(async(input)=>{const url=String(input);return url===base+'/runs?limit=25'?json({...wire,context,items:[detail.run]}):url===path?json(detail):url===path+'/decisions?limit=25'?json(observations):url===observation.receipt_url?json(committed):json({},404)}))
 render(<CaseRunHistory {...props}/>);await userEvent.click(screen.getByRole('button',{name:'Analysis runs'}));await userEvent.click(await screen.findByRole('button',{name:'Inspect run'}));await userEvent.click(await screen.findByRole('button',{name:'Decisions'}));expect(await screen.findByText(new RegExp('At acceptance: '+acceptance))).toBeVisible();expect(screen.getByText(/Currently: Not applicable/)).toBeVisible();await userEvent.click(screen.getByRole('button',{name:'Inspect committed receipt'}));expect(await screen.findByText(/Recorded commit outcome: Human resolved/)).toBeVisible();expect(screen.getByText(/Historical record; not proof of current applicability/)).toBeVisible()
})
