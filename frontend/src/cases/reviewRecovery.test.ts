import {afterEach,beforeEach,describe,it,expect,vi} from 'vitest'
import {captureReviewRecovery,clearReviewRecovery,registerReviewCapture,savedReviewDraft,savedReviewIntent,saveReviewDraft,saveReviewIntent,verifyReviewAuthority,restoreReviewPosition,saveSourceIntent,type ReviewDraft} from './reviewRecovery'
import type {Profile} from '../api/session'
const org='01000000-0000-0000-0000-000000000001',caseId='01000000-0000-0000-0000-000000000002'
const profile:Profile={user:{id:caseId,email:'fixture@example.test',display_name:'Fixture'},expires_at:'2099-01-01T00:00:00Z',memberships:[{organization_id:org,organization_name:'Fixture',role:'owner'}]}
const draft:ReviewDraft={caseId,caseVersion:'4',inputRevision:'2',kind:'field',values:{field:'po_number',raw:'PO literal',rationale:'reviewed',missing:false},command:null,context:null}
beforeEach(()=>{clearReviewRecovery();verifyReviewAuthority(profile,org,'/review/'+caseId)})
afterEach(()=>{clearReviewRecovery();vi.restoreAllMocks()})
describe('bounded private tab recovery',()=>{
 it('captures before gating and exposes nothing until same authority is verified',()=>{const release=registerReviewCapture(()=>saveReviewDraft(draft,'field',caseId));captureReviewRecovery();expect(savedReviewDraft('field',caseId)).toBeNull();verifyReviewAuthority(profile,org,'/review/'+caseId);expect(savedReviewDraft('field',caseId)).toEqual(draft);release()})
 it.each(['role','identity','session','organization','path','expiry'])('discards on %s change',change=>{saveReviewDraft(draft,'field',caseId);captureReviewRecovery();const p=structuredClone(profile);if(change==='role')p.memberships[0].role='viewer';if(change==='identity')p.user.id=org;if(change==='session')p.expires_at='2098-01-01T00:00:00Z';if(change==='expiry')p.expires_at='2000-01-01T00:00:00Z';verifyReviewAuthority(p,change==='organization'?caseId:org,change==='path'?'/overview':'/review/'+caseId);expect(savedReviewDraft('field',caseId)).toBeNull()})
 it('does not use persisted storage and returns independent copies',()=>{const local=vi.spyOn(Storage.prototype,'setItem');saveReviewDraft(draft,'field',caseId);const restored=savedReviewDraft('field',caseId)!;restored.values.raw='changed';expect(savedReviewDraft('field',caseId)?.values.raw).toBe('PO literal');expect(local).not.toHaveBeenCalled()})
 it('rejects oversized values and clears an aggregate over 256KiB',()=>{saveReviewDraft({...draft,values:{raw:'x'.repeat(16385)}},'field',caseId);expect(savedReviewDraft('field',caseId)).toBeNull();saveReviewDraft({...draft,values:Object.fromEntries(Array.from({length:20},(_,i)=>[String(i),'x'.repeat(16384)]))},'field',caseId);expect(savedReviewDraft('field',caseId)).toBeNull()})
 it('retains only explicit intent and drops it at teardown',()=>{saveReviewIntent({caseId,view:'runs',selected:org,section:'checks',page:null});expect(savedReviewIntent(caseId)?.selected).toBe(org);clearReviewRecovery();expect(savedReviewIntent(caseId)).toBeNull()})
})

it('keeps an independent effective-deadline purge timer while a snapshot is sealed during an account outage',()=>{vi.useFakeTimers();try{clearReviewRecovery();verifyReviewAuthority(profile,org,'/review/'+caseId,Date.now()+1000);saveReviewDraft(draft,'field',caseId);captureReviewRecovery();expect(vi.getTimerCount()).toBe(1);vi.advanceTimersByTime(1001);expect(vi.getTimerCount()).toBe(0);verifyReviewAuthority(profile,org,'/review/'+caseId,Date.now()+10000);expect(savedReviewDraft('field',caseId)).toBeNull()}finally{clearReviewRecovery();vi.useRealTimers()}})

it('restores summary focus/disclosure across delayed RAF and metadata cloning, but cancels genuine authority replacement',()=>{
 let queued:FrameRequestCallback|undefined;vi.stubGlobal('requestAnimationFrame',(fn:FrameRequestCallback)=>{queued=fn;return 1})
 const make=()=>{document.body.innerHTML='<details id="source-reference-test"><summary tabindex="0">Reference details</summary></details>';return {details:document.querySelector('details')!,summary:document.querySelector('summary')!}}
 const source={lineUrl:'',lineTrail:[],blockUrl:'',blockTrail:[],sourcePage:0,document:'',query:'',derived:false,showCitations:true,quoteId:null}
 try{
  let dom=make();dom.details.open=true;dom.summary.focus();saveSourceIntent(caseId,source);captureReviewRecovery();dom=make();verifyReviewAuthority(profile,org,'/review/'+caseId);restoreReviewPosition();saveSourceIntent(caseId,{...source,sourcePage:1});queued!(0);expect(dom.details.open).toBe(true);expect(dom.summary).toHaveFocus()
  restoreReviewPosition();dom.details.open=false;const surviving=document.createElement('button');surviving.textContent='New reading intent';document.body.append(surviving);surviving.focus();queued!(0);expect(surviving).toHaveFocus();expect(dom.details.open).toBe(false);surviving.remove()
  restoreReviewPosition();dom.details.open=false;dom.summary.blur();verifyReviewAuthority({...profile,user:{...profile.user,id:org}},org,'/review/'+caseId);queued!(0);expect(dom.details.open).toBe(false);expect(dom.summary).not.toHaveFocus()
 }finally{document.body.textContent='';vi.unstubAllGlobals()}
})
