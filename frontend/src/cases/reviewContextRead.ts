import {object,uuid,parseCaseRow,type CaseRow} from './api'
type Batch={id:string;name:string;state:string;basis:'selected_batch'|'suggested_review_batch';total:string;completed:string;failed:string;review:string}
type Evidence={record_kind?:string|null;id:string;document_id:string;state:string;content_url:string;provenance_url:string}
export type ReviewContextData={candidate:CaseRow|null;availability:string;observed_at:string;evidence:Evidence[];more_sources:boolean;batch:Batch|null}
export function parseReviewContext(v:unknown,org:string,query:URLSearchParams):ReviewContextData {
 if(!object(v)||v.projection_version!=='review-context-v1'||v.organization_id!==org||v.selection_basis!=='first_actionable_in_server_order'||!['available','no_actionable_matches'].includes(v.availability as string)||typeof v.observed_at!=='string'||!Number.isFinite(Date.parse(v.observed_at))||!object(v.filters)||!Array.isArray(v.evidence)||v.evidence.length>4||typeof v.more_sources!=='boolean')throw new Error('Invalid review context')
 const expected=new URLSearchParams(query);expected.delete('limit');expected.delete('cursor');expected.sort()
 const received=new URLSearchParams(v.filters as Record<string,string>);received.sort();if(received.toString()!==expected.toString())throw new Error('Wrong scope')
 const candidate=v.candidate===null?null:parseCaseRow(v.candidate,org)
 if((candidate!==null)!==(v.availability==='available')||candidate&&candidate.status!=='awaiting_review')throw new Error('Invalid candidate')
 for(const e of v.evidence)if(!object(e)||!(e.record_kind===undefined||e.record_kind===null||['invoice','po','receipt','email','supplier'].includes(e.record_kind as string))||typeof e.id!=='string'||!uuid.test(e.id)||typeof e.document_id!=='string'||!uuid.test(e.document_id)||!['source','candidate','confirmed','rejected'].includes(e.state as string)||e.content_url!==`/api/v1/organizations/${org}/documents/${e.document_id}/content`||e.provenance_url!==`/api/v1/organizations/${org}/documents/${e.document_id}/provenance`)throw new Error('Invalid evidence')
 const b=v.batch
 if(b!==null){if(!object(b)||typeof b.id!=='string'||!uuid.test(b.id)||typeof b.name!=='string'||b.name.length>4096||typeof b.state!=='string'||b.state.length>4096||!['selected_batch','suggested_review_batch'].includes(b.basis as string)||!['total','completed','failed','review'].every(k=>typeof b[k]==='string'&&/^(0|[1-9][0-9]{0,19})$/.test(b[k] as string)))throw new Error('Invalid batch')
  if(query.has('batch_id')?b.id!==query.get('batch_id')||b.basis!=='selected_batch':!candidate||b.id!==candidate.batch_id||b.basis!=='suggested_review_batch')throw new Error('Wrong batch scope')
 }
 if(!candidate&&(v.evidence.length||v.more_sources))throw new Error('Unbound evidence')
 return {candidate,availability:v.availability as string,observed_at:v.observed_at,evidence:v.evidence as Evidence[],more_sources:v.more_sources,batch:b as Batch|null}
}
