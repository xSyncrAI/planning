import {expect,it} from 'vitest'
import {id,org,row} from './fixtures.test-support'
import {parseReviewContext} from './reviewContextRead'
import {parseQueueResult,resultText} from './queueResult'
const result=()=>({projection_version:'queue-result-v1',available:true,reason:null,analysis_id:id,current:true,categories:['price'],totals:{reported:'4',passed:'1',review_needed:'1',not_evaluated:'1',human_resolved:'1'}})
const context=()=>({projection_version:'review-context-v1',organization_id:org,observed_at:'2026-11-27T12:00:00Z',filters:{},selection_basis:'first_actionable_in_server_order',availability:'available',candidate:row({status:'awaiting_review',reconciliation_result:result()}),evidence:[],more_sources:false,batch:{id,name:'Scoped batch',state:'ready',basis:'suggested_review_batch',total:'5',completed:'5',failed:'0',review:'2'}})
it('retains exact counts and human resolutions without converting them to passes',()=>{
 const r=parseQueueResult(result())!;expect(r.totals.passed).toBe('1');expect(r.totals.human_resolved).toBe('1');expect(resultText(r)).toBe('Price mismatch');expect(resultText({...r,current:false})).toBe('Historical · Price mismatch')
 expect(()=>parseQueueResult({...result(),totals:{...result().totals,reported:'1'}})).toThrow()
 expect(()=>parseQueueResult({...result(),categories:['invented']})).toThrow()
 expect(resultText(null)).toBe('Result unavailable')
})
it('binds suggested and selected batch context to its actual scope',()=>{
 expect(parseReviewContext(context(),org,new URLSearchParams()).batch?.basis).toBe('suggested_review_batch')
 const v=context();v.filters={batch_id:id} as typeof v.filters;v.batch.basis='selected_batch'
 expect(parseReviewContext(v,org,new URLSearchParams({batch_id:id})).batch?.id).toBe(id)
 expect(()=>parseReviewContext(v,org,new URLSearchParams())).toThrow()
 expect(()=>parseReviewContext({...context(),batch:{...context().batch,id:org}},org,new URLSearchParams())).toThrow()
})
it('distinguishes no actionable match and rejects foreign or unbound evidence',()=>{
 const v={...context(),availability:'no_actionable_matches',candidate:null,batch:null}
 expect(parseReviewContext(v,org,new URLSearchParams()).candidate).toBeNull()
 expect(()=>parseReviewContext({...v,evidence:[{id,document_id:id,state:'source',content_url:'https://foreign.invalid',provenance_url:''}]},org,new URLSearchParams())).toThrow()
 expect(()=>parseReviewContext(context(),id,new URLSearchParams())).toThrow()
 expect(()=>parseReviewContext({...context(),candidate:row({status:'awaiting_information'})},org,new URLSearchParams())).toThrow()
})
