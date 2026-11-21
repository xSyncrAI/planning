import {expect,it} from 'vitest'
import {newBatchIntent,consumeBatchIntent} from './creationIntent'
it('binds the transient dialog intent to current owner identity and organization',()=>{
 const intent=newBatchIntent('org','user')
 expect(consumeBatchIntent(intent,'org','user',true)).toBe(true)
 for(const state of [null,{},'new-batch',{...intent,intakeAction:'unknown'}])expect(consumeBatchIntent(state,'org','user',true)).toBe(false)
 expect(consumeBatchIntent(intent,'foreign','user',true)).toBe(false)
 expect(consumeBatchIntent(intent,'org','another',true)).toBe(false)
 expect(consumeBatchIntent(intent,'org','user',false)).toBe(false)
})
