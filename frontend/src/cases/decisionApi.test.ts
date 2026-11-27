import {afterEach,expect,it,vi} from 'vitest'
import {decisionClient,makeDecision,parseDecision,parseDecisionContext,contextMatches} from './decisionApi'
import {org,id} from './fixtures.test-support'
import {actor,other,detail,eligibility,receipt,base,response} from './decisions.test-support'
const json=(v:unknown,status=200)=>new Response(JSON.stringify(v),{status})
afterEach(()=>vi.unstubAllGlobals())
it('projects valid context and receipts and rejects wrong identities and malformed bounds',()=>{
 expect(contextMatches(parseDecisionContext(eligibility,id),detail)).toBe(true)
 expect(parseDecision(receipt,base,id)).toEqual(receipt)
 for(const patch of [{case_id:other},{case_version:'0'},{items:[...eligibility.items,...eligibility.items]},{next_cursor:''},{blocker_count:-1},{analysis_freshness:'guessed'}])expect(()=>parseDecisionContext({...eligibility,...patch},id)).toThrow()
 for(const patch of [{actor_id:'name'},{resulting_case_version:'3'},{rationale:'short'},{committed_state:{...detail.state,current_outcome:'paid'}},{scopes:[...receipt.scopes,...receipt.scopes]}])expect(()=>parseDecision({...receipt,...patch},base,id)).toThrow()
})
it('requires resolve scope and authority with Unicode-aware bounds, and enforces case-wide rejection',()=>{
 expect(()=>makeDecision(eligibility,'resolve',[],'Valid rationale text','owner')).toThrow()
 expect(()=>makeDecision({...eligibility,can_resolve:false},'resolve',eligibility.items,'Valid rationale text','owner')).toThrow()
 expect(()=>makeDecision(eligibility,'resolve',[{...eligibility.items[0],category:'input'}],'Valid rationale text','owner')).toThrow()
 expect(()=>makeDecision(eligibility,'request_more',[],'Valid rationale text',' ')).toThrow()
 expect(makeDecision(eligibility,'reject',eligibility.items,' '.repeat(2)+'😀'.repeat(12),'basis').scopes).toEqual([])
 expect(makeDecision(eligibility,'request_more',[],'😀'.repeat(4096),'basis').rationale).toHaveLength(8192)
 expect(()=>makeDecision(eligibility,'request_more',[],'😀'.repeat(4097),'basis')).toThrow()
})
it('handles legacy receipts and rejects cross-scope rationale URLs and cursor abuse without fetching',async()=>{
 const legacy={...receipt,receipt_available:false,rationale_url:base+'/values/decisions/'+other}
 expect(parseDecision(legacy,base,id)).toMatchObject({receipt_available:false})
 expect(()=>parseDecision({...legacy,rationale_url:'https://foreign.test'},base,id)).toThrow()
 vi.stubGlobal('fetch',vi.fn())
 await expect(decisionClient(org,id,new AbortController().signal,vi.fn()).receipts('')).rejects.toThrow()
 expect(fetch).not.toHaveBeenCalled()
})
it('retries identical bytes/key with fresh CSRF without rechecking advanced eligibility',async()=>{
 let lost=true
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>{if(path===base+'/decisions'&&lost){lost=false;throw new Error('lost')}return response(path)}))
 const client=decisionClient(org,id,new AbortController().signal,vi.fn()),cmd=makeDecision(eligibility,'resolve',eligibility.items,receipt.rationale,receipt.authority_basis),writer=client.writer(cmd,eligibility,actor)
 await expect(writer.send()).rejects.toMatchObject({uncertain:true})
 cmd.rationale='changed externally'
 await expect(writer.send(true)).resolves.toEqual(receipt)
 const calls=vi.mocked(fetch).mock.calls,posts=calls.filter(([p])=>p===base+'/decisions')
 expect(posts).toHaveLength(2);expect(posts[0][1]?.body).toBe(posts[1][1]?.body)
 expect(calls.filter(([p])=>p==='/api/v1/auth/csrf')).toHaveLength(2)
 expect(calls.filter(([p])=>String(p).includes('decision-context'))).toHaveLength(1)
})
it.each([401,403,409,422])('handles definite %s without treating it as a lost write',async status=>{
 const unauthorized=vi.fn(),denied=vi.fn()
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>path===base+'/decisions'?json({},status):response(path)))
 const client=decisionClient(org,id,new AbortController().signal,unauthorized,denied)
 await expect(client.writer(makeDecision(eligibility,'resolve',eligibility.items,receipt.rationale,receipt.authority_basis),eligibility,actor).send()).rejects.toMatchObject({status,uncertain:false})
 expect(unauthorized).toHaveBeenCalledTimes(status===401?1:0);expect(denied).toHaveBeenCalledTimes(status===403?1:0)
})
it('refuses drift before dispatch and treats a mismatched successful receipt as uncertain',async()=>{
 vi.stubGlobal('fetch',vi.fn(async(path:string)=>path.includes('decision-context')?json({...eligibility,case_version:'2'}):response(path)))
 const client=decisionClient(org,id,new AbortController().signal,vi.fn()),writer=client.writer(makeDecision(eligibility,'resolve',eligibility.items,receipt.rationale,receipt.authority_basis),eligibility,actor)
 await expect(writer.send()).rejects.toMatchObject({status:409});expect(vi.mocked(fetch).mock.calls.some(([p])=>p===base+'/decisions')).toBe(false)
 vi.mocked(fetch).mockImplementation(async(path)=>path===base+'/decisions'?json({...receipt,actor_id:other}):response(String(path)))
 await expect(writer.send()).rejects.toMatchObject({uncertain:true})
})
it('enforces selection/provenance bounds and rejects malformed legacy fragment continuations',async()=>{
 const tooMany=Array.from({length:101},(_,i)=>({...eligibility.items[0],issue_id:`00000000-0000-4000-8000-${String(i).padStart(12,'0')}`}))
 expect(()=>makeDecision(eligibility,'resolve',tooMany,receipt.rationale,receipt.authority_basis)).toThrow()
 expect(()=>parseDecision({...receipt,provenance_ids:Array(33).fill(other)},base,id)).toThrow()
 vi.stubGlobal('fetch',vi.fn(async()=>json({text:'a',encoding:'text',offset:0,next_offset:1,next_url:'https://foreign.invalid/'})))
 await expect(decisionClient(org,id,new AbortController().signal,vi.fn()).legacyRationale(other)).rejects.toThrow()
})
