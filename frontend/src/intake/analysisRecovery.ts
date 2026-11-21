const prefix='xsyncrai.analysis-command.v1:'
export interface Attempt { key:string;command:Record<string,string> }
export const recoveryKey=(user:string,org:string,batch:string,caseId?:string)=>`${prefix}${user}:${org}:${batch}${caseId?':case:'+caseId:''}`
export function retain(key:string,value:Attempt) {try{sessionStorage.setItem(key,JSON.stringify(value));return true}catch{return false}}
export function forget(key:string) {try{sessionStorage.removeItem(key)}catch{/* Use server receipt recovery. */}}
export function restore(key:string,caseRerun=false):Attempt|null {
  try {
    const raw=sessionStorage.getItem(key);if(!raw||raw.length>32768)return null
    const v=JSON.parse(raw) as Attempt
    const allowed=['business_pack_id','pack_version','rule_set_id','schema_version','evaluator_version','definition_fingerprint','expected_context_generation']
    if(caseRerun)allowed.push('expected_case_version')
    if(!v||Object.keys(v).length!==2||typeof v.key!=='string'||!(/^[0-9a-f-]{36}$/).test(v.key)||!v.command||typeof v.command!=='object'||Array.isArray(v.command))return null
    const entries=Object.entries(v.command)
    return entries.length===allowed.length&&entries.every(([k,x])=>allowed.includes(k)&&typeof x==='string'&&x.length<=256)
      &&(!caseRerun||/^[1-9][0-9]{0,18}$/.test(v.command.expected_case_version))?v:null
  }catch{return null}
}
export function clearAnalysisRecovery() {try{for(let i=sessionStorage.length-1;i>=0;i--){const k=sessionStorage.key(i);if(k?.startsWith(prefix))sessionStorage.removeItem(k)}}catch{/* Storage may be disabled. */}}
// Keys are `${prefix}${user}:${organization}:${batch}[:case:${case}]`. Keep only commands the
// verified user could still submit as an owner; another account or organization never sees them.
export function pruneAnalysisRecovery(user:string,ownedOrganizations:string[]) {try{for(let i=sessionStorage.length-1;i>=0;i--){const k=sessionStorage.key(i);if(!k?.startsWith(prefix))continue;const [owner,org]=k.slice(prefix.length).split(':');if(owner!==user||!ownedOrganizations.includes(org))sessionStorage.removeItem(k)}}catch{/* Storage may be disabled. */}}
