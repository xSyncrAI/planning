import examples from '../../contracts/releases/9.2.1/examples/summary.json'
import {org} from '../cases/fixtures.test-support'
export function summaryFixture(){
 const v=structuredClone(examples.find(e=>e.name==='empty-organization')!.value) as any
 v.scope.organization_id=org
 return v
}
export function populatedSummary(){
 const v=summaryFixture();v.batches.total=v.batches.denominator='1';v.batches.by_state.ready='1'
 v.cases.total='5'
 for(const g of ['processing','freshness','outcomes']){v.cases[g].denominator='5';for(const k of Object.keys(v.cases[g]))if(k!=='denominator')v.cases[g][k]='0'}
 Object.assign(v.cases.processing,{completed:'3',failed:'1',queued:'1'})
 Object.assign(v.cases.freshness,{current:'3',stale:'1',never_analyzed:'1'})
 Object.assign(v.cases.outcomes,{awaiting_review:'1',awaiting_information:'1',auto_cleared:'1',stale:'1',pending:'1'})
 Object.assign(v.review_required,{count:'2',denominator:'5'})
 for(const i of v.attention.items){i.denominator='2';i.count=['price','quantity'].includes(i.type)?'2':'0'}
 Object.assign(v.amount_under_review,{eligible_case_count:'2',included_case_count:'1',excluded_case_count:'1',missing_amount_count:'1',missing_currency_count:'1',currencies:[{currency:'USD',amount:'-9007199254740993.012345',included_case_count:'1'}]})
 return v
}
