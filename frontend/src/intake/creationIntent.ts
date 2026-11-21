import {object} from '../cases/api'
// Transient UI intent, never server authority. Binding prevents an org switch from replaying it.
export const newBatchIntent=(organization:string,user:string)=>({intakeAction:'new-batch',organization,user})
export function consumeBatchIntent(state:unknown,organization:string,user:string,owner:boolean){return owner&&object(state)&&state.intakeAction==='new-batch'&&state.organization===organization&&state.user===user}
