import type {Profile} from '../api/session'
import {object,uuid} from './api'
// One tab-local, bounded snapshot. No Redux, browser storage, URL, telemetry,
// loaded evidence, credentials or File objects enter this store.
export interface ReviewDraft {caseId:string;caseVersion:string;inputRevision:string;kind:'field'|'link'|'decision';values:Record<string,string|boolean|string[]>;command:string|null;context:string|null}
export interface ReviewIntent {caseId:string;view:'runs'|'revisions'|null;selected:string|null;section:string|null;page:string|null;trail?:string[];sectionPage?:string|null;sectionTrail?:string[];revisionNumber?:string;revisionPage?:string|null;revisionTrail?:string[];revisionKind?:'lines'|'evidence'}
export interface SourceIntent{lineUrl:string;lineTrail:string[];blockUrl:string;blockTrail:string[];sourcePage:number;document:string;query:string;derived:boolean;showCitations:boolean;quoteId:string|null}
export interface ActivityIntent{mode:'activity'|'corrections'|null;url:string;trail:string[];commandId:string|null;operationUrl:string;operationTrail:string[]}
export interface CheckIntent{analysisId:string;url:string;trail:string[];expanded:boolean}
type Snapshot={authority:string;path:string;deadline:number;drafts:ReviewDraft[];intent:ReviewIntent|null;reading:{caseId:string;sources?:SourceIntent;checks?:CheckIntent;activity?:ActivityIntent}|null;scroll:number;focus:string|null;disclosures:string[]}
const maxBytes=262144
let current:Snapshot|null=null,allowed=false,lifecycle=0
let expiryTimer:ReturnType<typeof setTimeout>|undefined
function armExpiry(){clearTimeout(expiryTimer);if(current)expiryTimer=setTimeout(()=>{if(current&&current.deadline<=Date.now())clearReviewRecovery();else armExpiry()},Math.max(0,Math.min(2147483647,current.deadline-Date.now())))}
const captures=new Set<()=>void>()
const canonicalId=(v:string)=>uuid.test(v)
function live(){if(!current||current.deadline<=Date.now()){clearReviewRecovery();return false}return allowed}
export function clearReviewRecovery(){lifecycle++;clearTimeout(expiryTimer);expiryTimer=undefined;current=null;allowed=false}
export function verifyReviewAuthority(profile:Profile,org:string|null,path:string,deadline=Date.parse(profile.expires_at)){
 const membership=profile.memberships.find(m=>m.organization_id===org)
 if(!membership||deadline<=Date.now()){clearReviewRecovery();return}
 const authority=JSON.stringify([profile.user.id,profile.expires_at,org,membership.role])
 if(current?.authority!==authority||current.path!==path){lifecycle++;current={authority,path,deadline,drafts:[],intent:null,reading:null,scroll:0,focus:null,disclosures:[]}}
 current.deadline=Math.min(current.deadline,deadline);allowed=true;armExpiry()
}
export function captureReviewRecovery(){
 if(!live())return
 lifecycle++
 for(const capture of captures)capture()
 if(current){current.scroll=Math.max(0,Math.min(1000000,window.scrollY));const node=document.activeElement;current.focus=node instanceof HTMLElement&&node.id?node.id.slice(0,200):node instanceof HTMLElement&&node.tagName==='SUMMARY'&&node.parentElement?.id?node.parentElement.id.slice(0,180)+'::summary':null;current.disclosures=[...document.querySelectorAll('details[id][open]')].slice(0,100).map(n=>n.id.slice(0,200))}
 allowed=false
}
export function registerReviewCapture(capture:()=>void){captures.add(capture);return()=>{captures.delete(capture)}}
function bounded(next:Snapshot){if(new TextEncoder().encode(JSON.stringify(next)).length>maxBytes){return false}current=structuredClone(next);return true}
export function saveReviewDraft(draft:ReviewDraft|null,kind:ReviewDraft['kind'],caseId:string){
 if(!live()||!current)return
 if(!canonicalId(caseId)||draft&&(draft.caseId!==caseId||draft.kind!==kind||!/^\d{1,19}$/.test(draft.caseVersion)||!/^\d{1,19}$/.test(draft.inputRevision)))return
 if(draft&&(Object.values(draft.values).some(v=>typeof v==='string'?v.length>16384:typeof v==='boolean'?false:!Array.isArray(v)||v.length>100||v.some(s=>typeof s!=='string'||s.length>4096))||draft.command!==null&&draft.command.length>131072||draft.context!==null&&draft.context.length>32768))return
 bounded({...current,drafts:[...current.drafts.filter(v=>v.kind!==kind||v.caseId!==caseId),...(draft?[draft]:[])]})
}
export function savedReviewDraft(kind:ReviewDraft['kind'],caseId:string):ReviewDraft|null{return live()?structuredClone(current?.drafts.find(v=>v.kind===kind&&v.caseId===caseId)??null):null}
export function saveReviewIntent(intent:ReviewIntent){if(live()&&current&&canonicalId(intent.caseId)&&(!intent.selected||canonicalId(intent.selected))&&[intent.section,intent.page,intent.sectionPage??null,...intent.trail??[],...intent.sectionTrail??[]].every(v=>v===null||v.length<=4096)&&(!intent.trail||intent.trail.length<=100)&&(!intent.sectionTrail||intent.sectionTrail.length<=100))bounded({...current,intent})}
export function savedReviewIntent(caseId:string){return live()&&current?.intent?.caseId===caseId?structuredClone(current.intent):null}
export function restoreReviewPosition(){if(!live()||!current)return;const s=current,serial=lifecycle;requestAnimationFrame(()=>{if(!live()||lifecycle!==serial)return;const summary=s.focus?.endsWith('::summary'),element=s.focus?document.getElementById(summary?s.focus.slice(0,-9):s.focus):null,desired=summary?element?.querySelector<HTMLElement>('summary'):element,active=document.activeElement;if(active instanceof HTMLElement&&active!==document.body&&active.tagName!=='H1'&&active!==desired)return;for(const id of s.disclosures){const el=document.getElementById(id);if(el instanceof HTMLDetailsElement)el.open=true}if(s.focus){const summary=s.focus.endsWith('::summary'),id=summary?s.focus.slice(0,-9):s.focus,el=document.getElementById(id);(summary?el?.querySelector<HTMLElement>('summary'):el)?.focus({preventScroll:true})}if(s.scroll)window.scrollTo({top:s.scroll,behavior:'instant'})})}
// Parsing recovered command JSON never confers permission to send. Callers
// rebuild the original writer after verified account/current-case reads.
export function recoveredObject(raw:string|null):Record<string,unknown>|null{try{const v=raw?JSON.parse(raw):null;return object(v)?v:null}catch{return null}}

export function saveSourceIntent(caseId:string,sources:SourceIntent){if(live()&&current&&canonicalId(caseId))bounded({...current,reading:{...(current.reading?.caseId===caseId?current.reading:{}),caseId,sources}})}
export function saveCheckIntent(caseId:string,checks:CheckIntent){if(live()&&current&&canonicalId(caseId))bounded({...current,reading:{...(current.reading?.caseId===caseId?current.reading:{}),caseId,checks}})}
export function savedReadingIntent(caseId:string){return live()&&current?.reading?.caseId===caseId?structuredClone(current.reading):null}

export function saveActivityIntent(caseId:string,activity:ActivityIntent){if(live()&&current&&canonicalId(caseId))bounded({...current,reading:{...(current.reading?.caseId===caseId?current.reading:{}),caseId,activity}})}
