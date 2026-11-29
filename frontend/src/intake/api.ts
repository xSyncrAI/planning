export const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/
export interface Batch { id: string; organization_id: string; name: string; state: 'staging' | 'ready' | 'analyzing' | 'failed'; created_at?: string }
export interface Work { state: string; reason?: string | null; detected_profile?: string | null }
export interface Document { id: string; filename: string; state: string; byte_count: number; ordinal: number; failure_code: string | null; validation: Work | null; normalization: Work | null; preparation?: (Work & {parser_version?:string|null;line_count?:number|null}) | null; batch_id?: string; batch_name?: string; disposition?: string }
export interface Attempt { id: string; kind: string; state: string; failure_code: string | null; cleanup_state: string }
export interface Operation { id: string; state: string; documents: Document[]; attempts: Attempt[] }
export interface Receipt { id: string; batch_id: string; state: 'ready'; user_id: string; created_at: string; included_document_ids: string[]; excluded_document_ids: string[] }
export interface Inspection extends Batch { intakes: Operation[]; finalization: Receipt | null }
export interface UsageCounts { call_count:number; unconfirmed_calls:number; unknown_usage_calls:number; input_tokens:number; output_tokens:number }
export interface BatchUsage extends UsageCounts { organization_id:string; batch_id:string; total_tokens:number; stages:(UsageCounts & {stage:'extraction'|'matching'|'explanation'})[] }
export function validUsage(v:unknown):v is BatchUsage {
  const counts=(r:unknown):r is UsageCounts => object(r)&&['call_count','unconfirmed_calls','unknown_usage_calls','input_tokens','output_tokens'].every(k=>Number.isSafeInteger(r[k])&&Number(r[k])>=0)&&Number(r.unconfirmed_calls)<=Number(r.unknown_usage_calls)&&Number(r.unknown_usage_calls)<=Number(r.call_count)
  if(!object(v)||!id(v.organization_id)||!id(v.batch_id)||!counts(v)||!Number.isSafeInteger(v.total_tokens)||v.total_tokens!==v.input_tokens+v.output_tokens||!Array.isArray(v.stages)||v.stages.length!==3)return false
  if(!v.stages.every(s=>object(s)&&counts(s)&&['extraction','matching','explanation'].includes(String(s.stage)))||new Set(v.stages.map(s=>s.stage)).size!==3)return false
  const stages=v.stages as (UsageCounts & {stage:string})[]
  return (['call_count','unconfirmed_calls','unknown_usage_calls','input_tokens','output_tokens'] as const).every(k=>v[k]===stages.reduce((n,s)=>n+s[k],0))
}
export interface Page<T> { items: T[]; next_cursor: string | null }
export class IntakeError extends Error {
  status: number; code: string; correlation: string
  constructor(status = 0, code = '', correlation = '') { super(message(status, code)); this.status=status; this.code=code; this.correlation=correlation }
}
function message(status: number, code: string) {
  if (status === 401) return 'Your session ended. Sign in again.'
  if (status === 403) return 'Access or security proof changed. Recheck access, then explicitly retry the operation.'
  if (status === 404) return 'This batch or evidence is unavailable in the selected organization.'
  if (code === 'batch_closed') return 'Intake is already finalized. New files need a new batch.'
  if (code === 'batch_not_ready') return 'Intake changed or validation is unfinished. Review the refreshed files before finalizing.'
  if (code === 'idempotency_conflict') return 'The retry does not match the original operation. Refresh and inspect the retained intake history.'
  if (code === 'intake_in_progress') return 'The original transfer is still in progress. Inspect its status before retrying.'
  if (code === 'intake_failed') return 'This upload attempt failed. Start an explicit new upload attempt.'
  if (status === 409) return 'Evidence is not currently available, or intake changed. Refresh and review its status.'
  if (status === 413) return 'The upload exceeds the file or request size limit.'
  if (status === 422 || status === 415) return 'The request or selected files could not be accepted. Check the format and limits.'
  if (status === 503) return 'The intake service or one of its dependencies is unavailable. Refresh or retry explicitly.'
  return 'The operation could not be confirmed. Inspect persisted state before retrying; the server may have committed it.'
}
const object = (v: unknown): v is Record<string, unknown> => !!v && typeof v === 'object' && !Array.isArray(v)
const id = (v: unknown): v is string => typeof v === 'string' && uuid.test(v)
const str = (v: unknown): v is string => typeof v === 'string'
const date = (v: unknown): v is string => str(v) && Number.isFinite(Date.parse(v))
function checked<T>(v: unknown, test: (v: unknown) => boolean): T { if (!test(v)) throw new IntakeError(); return v as T }
export function validBatch(v: unknown): boolean { return object(v) && id(v.id) && id(v.organization_id) && str(v.name) && ['staging', 'ready', 'analyzing', 'failed'].includes(String(v.state)) }
function validWork(v: unknown, normalize = false): boolean { return v === null || (object(v) && ['pending', 'running', 'retry_wait', 'succeeded', 'failed', ...(normalize ? ['deferred'] : [])].includes(String(v.state)) && (v.reason === undefined || v.reason === null || str(v.reason)) && (v.detected_profile === undefined || v.detected_profile === null || ['pdf', 'csv', 'txt', 'eml'].includes(String(v.detected_profile)))) }
export function validDocument(v: unknown): boolean { return object(v) && id(v.id) && str(v.filename) && Number.isInteger(v.byte_count) && Number(v.byte_count) >= 0 && Number(v.byte_count) <= 10_000_000 && Number.isInteger(v.ordinal) && Number(v.ordinal) >= 0 && ['staged', 'quarantined', 'validated', 'failed', 'finalized'].includes(String(v.state)) && (v.failure_code === null || str(v.failure_code)) && validWork(v.validation) && validWork(v.normalization, true) && (v.preparation===undefined || validWork(v.preparation) && (v.preparation===null || object(v.preparation) && (v.preparation.parser_version===undefined || v.preparation.parser_version===null || typeof v.preparation.parser_version==='string'&&v.preparation.parser_version.length<=128) && (v.preparation.line_count===undefined || v.preparation.line_count===null || typeof v.preparation.line_count==='number'&&Number.isInteger(v.preparation.line_count)&&v.preparation.line_count>=1&&v.preparation.line_count<=5))) }
export function validReceipt(v: unknown): boolean { return object(v) && id(v.id) && id(v.batch_id) && id(v.user_id) && v.state === 'ready' && date(v.created_at) && Array.isArray(v.included_document_ids) && v.included_document_ids.length > 0 && v.included_document_ids.every(id) && Array.isArray(v.excluded_document_ids) && v.excluded_document_ids.every(id) && new Set([...v.included_document_ids, ...v.excluded_document_ids]).size === v.included_document_ids.length + v.excluded_document_ids.length }
export function validInspection(v: unknown): boolean { return validBatch(v) && object(v) && (v.finalization === null || validReceipt(v.finalization)) && Array.isArray(v.intakes) && v.intakes.every(o => object(o) && id(o.id) && ['receiving', 'admitted', 'failed'].includes(String(o.state)) && Array.isArray(o.documents) && o.documents.every(validDocument) && Array.isArray(o.attempts) && o.attempts.every(a => object(a) && id(a.id) && ['initial','replay'].includes(String(a.kind)) && ['receiving','admitted','failed','complete'].includes(String(a.state)) && ['pending','retained','removed','failed'].includes(String(a.cleanup_state)) && (a.failure_code === null || str(a.failure_code)))) }
function validPage(v: unknown, test: (v: unknown) => boolean) { return object(v) && Array.isArray(v.items) && v.items.length <= 100 && v.items.every(test) && (v.next_cursor === null || str(v.next_cursor) && v.next_cursor.length <= 1024) }
export function selectable(files: File[]): string {
  if (!files.length || files.length > 10) return 'Choose between 1 and 10 files.'
  if (files.some(f => !/\.(pdf|csv|txt|eml)$/i.test(f.name))) return 'Choose PDF, CSV, TXT or EML files.'
  if (files.some(f => f.size > 10_000_000) || files.reduce((n, f) => n + f.size, 0) > 50_000_000) return 'Use at most 10 MB per file and 50 MB per request (decimal bytes).'
  return ''
}
function failure(status: number, body: unknown, correlation: string) { return new IntakeError(status, object(body) && object(body.error) && str(body.error.code) ? body.error.code : '', correlation) }
export function createIntakeClient(org: string, signal: AbortSignal, unauthorized: () => void, fetcher: typeof fetch = (...args) => fetch(...args)) {
  if (!id(org)) throw new IntakeError()
  const base = `/api/v1/organizations/${org}`
  function alive() { if (signal.aborted) throw new DOMException('Superseded', 'AbortError') }
  async function request(path: string, method = 'GET', body?: unknown, headers: Record<string,string> = {}) {
    alive(); const correlation = crypto.randomUUID()
    const timeout = AbortSignal.timeout(15_000)
    try {
      const response = await fetcher(path, { method, credentials: 'same-origin', cache: 'no-store', signal: AbortSignal.any([signal, timeout]), headers: { 'X-Correlation-ID': correlation, ...(body ? {'Content-Type':'application/json'} : {}), ...headers }, ...(body ? {body:JSON.stringify(body)} : {}) })
      const value: unknown = await response.json().catch(() => null); alive()
      if (!response.ok) { if (response.status === 401) unauthorized(); throw failure(response.status,value,correlation) }
      return value
    } catch (e) { alive(); if (e instanceof IntakeError) throw e; throw new IntakeError(0,'',correlation) }
  }
  async function proof() { const v = await request('/api/v1/auth/csrf','POST'); if (!object(v) || !str(v.csrf_token) || !/^[A-Za-z0-9_-]{43}$/.test(v.csrf_token)) throw new IntakeError(); return v.csrf_token }
  function selector(v: string) { if (!id(v)) throw new IntakeError(404); return v }
  return {
    async batches(cursor?: string) { return checked<Page<Batch>>(await request(`${base}/batches${cursor ? `?cursor=${encodeURIComponent(cursor)}` : ''}`), v => validPage(v,b => validBatch(b) && object(b) && b.organization_id === org && date(b.created_at))) },
    async documents(batch?: string, cursor?: string) { const q = new URLSearchParams(); if (batch) q.set('batch_id',selector(batch)); if (cursor) q.set('cursor',cursor); return checked<Page<Document>>(await request(`${base}/documents?${q}`), v => validPage(v,d => validDocument(d) && object(d) && d.organization_id === org && id(d.batch_id) && (!batch || d.batch_id === batch) && str(d.batch_name) && date(d.created_at) && ['unfinalized','included','excluded'].includes(String(d.disposition)))) },
    async inspect(batch: string) { return checked<Inspection>(await request(`${base}/batches/${selector(batch)}`),v => validInspection(v) && object(v) && v.organization_id === org && v.id === batch) },
    async usage(batch:string) { return checked<BatchUsage>(await request(`${base}/batches/${selector(batch)}/ai-usage`),v=>validUsage(v)&&v.organization_id===org&&v.batch_id===batch) },
    async create(name: string) { return checked<Batch>(await request(`${base}/batches`,'POST',{name},{'X-CSRF-Token':await proof()}),v => validBatch(v) && object(v) && v.organization_id === org) },
    async finalize(batch: string, key: string, included: string[], excluded: string[]) { return checked<Receipt>(await request(`${base}/batches/${selector(batch)}/finalize`,'POST',{ included_document_ids: included, excluded_document_ids: excluded },{'X-CSRF-Token':await proof(),'Idempotency-Key':key}),v => validReceipt(v) && object(v) && v.batch_id === batch) },
    async upload(batch: string, key: string, files: File[], progress: (v: number | null) => void, cancel: AbortSignal) {
      const csrf = await proof(); alive()
      if (cancel.aborted) throw new DOMException('Cancelled','AbortError')
      return new Promise<void>((resolve,reject) => {
        const xhr = new XMLHttpRequest(); const correlation = crypto.randomUUID()
        const abort = () => xhr.abort()
        const clear = () => { signal.removeEventListener('abort',abort); cancel.removeEventListener('abort',abort) }
        xhr.open('POST',`${base}/batches/${selector(batch)}/documents`); xhr.timeout = 300_000; xhr.withCredentials = true
        xhr.setRequestHeader('X-CSRF-Token',csrf); xhr.setRequestHeader('Idempotency-Key',key); xhr.setRequestHeader('X-Correlation-ID',correlation)
        signal.addEventListener('abort',abort,{once:true}); cancel.addEventListener('abort',abort,{once:true})
        xhr.upload.onprogress = e => { if (!signal.aborted && !cancel.aborted) progress(e.lengthComputable ? Math.floor(e.loaded/e.total*100) : null) }
        xhr.onload = () => { clear(); try { alive(); const v: unknown = JSON.parse(xhr.responseText); if (xhr.status !== 200 && xhr.status !== 201) { if (xhr.status === 401) unauthorized(); throw failure(xhr.status,v,correlation) } checked(v,w => object(w) && id(w.occurrence_id) && Array.isArray(w.document_ids) && w.document_ids.length === files.length && w.document_ids.every(id)); resolve() } catch (e) { reject(e instanceof IntakeError || signal.aborted ? e : new IntakeError(0,'',correlation)) } }
        xhr.onerror = xhr.ontimeout = () => { clear(); reject(new IntakeError(0,'',correlation)) }
        xhr.onabort = () => { clear(); reject(signal.aborted ? new DOMException('Superseded','AbortError') : new IntakeError(0,'',correlation)) }
        const form = new FormData(); files.forEach(f => form.append('files',f,f.name)); xhr.send(form)
      })
    },
    async content(document: string) {
      alive(); const correlation = crypto.randomUUID()
      try {
        const response = await fetcher(`${base}/documents/${selector(document)}/content`,{credentials:'same-origin',cache:'no-store',signal:AbortSignal.any([signal,AbortSignal.timeout(30_000)]),headers:{'X-Correlation-ID':correlation}})
        alive()
        if (!response.ok) { if (response.status === 401) unauthorized(); throw failure(response.status,await response.json().catch(() => null),correlation) }
        const type = (response.headers.get('Content-Type') ?? '').toLowerCase().split(';')[0]
        const disposition = response.headers.get('Content-Disposition') ?? ''
        const length = Number(response.headers.get('Content-Length'))
        if (!['application/pdf','text/plain','text/csv'].includes(type) || !/^(inline|attachment);/i.test(disposition) || (type === 'text/csv' ? !disposition.startsWith('attachment;') : !disposition.startsWith('inline;')) || !Number.isInteger(length) || length < 0 || length > 10_000_000 || !response.body) throw new IntakeError()
        const reader = response.body.getReader(); const chunks: Uint8Array<ArrayBuffer>[] = []; let size = 0
        try { while (true) { const {done,value} = await reader.read(); alive(); if (done) break; size += value.length; if (size > length || size > 10_000_000) throw new IntakeError(); chunks.push(new Uint8Array(value)) } } finally { await reader.cancel() }
        if (size !== length) throw new IntakeError()
        let filename = /filename="([^"]*)"/.exec(disposition)?.[1] ?? 'evidence'
        const unicode = /filename\*=UTF-8''([^;]+)/i.exec(disposition)?.[1]
        if (unicode) { try { filename = decodeURIComponent(unicode) } catch { /* ASCII fallback */ } }
        filename = Array.from(filename).map(c => c.charCodeAt(0) < 32 || c.charCodeAt(0) === 127 || '/\\'.includes(c) ? '_' : c).join('').slice(0,180) || 'evidence'
        return { blob:new Blob(chunks,{type}), type, filename }
      } catch (e) { alive(); if (e instanceof IntakeError) throw e; throw new IntakeError(0,'',correlation) }
    },
  }
}
export type IntakeClient = ReturnType<typeof createIntakeClient>
