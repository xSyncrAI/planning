import { useEffect, useRef, useState } from 'react'
import { Alert, Button, Paper, Stack, Typography } from '@mui/material'
import { forget, recoveryKey, restore, retain, type Attempt } from '../intake/analysisRecovery'
import { object, uuid, type CaseDetail } from './api'
import { usePaginationFocus } from './paginationFocus'

const configurationKeys = ['business_pack_id', 'pack_version', 'rule_set_id', 'schema_version', 'evaluator_version', 'definition_fingerprint']
const revision = /^[1-9][0-9]{0,18}$/
const definiteRejections = [401, 403, 404, 409, 413, 415, 422]
const blockerLabels: Record<string, string> = {
  analysis_configuration_unavailable: 'The analysis policy is unavailable.',
  intake_not_finalized: 'Finalize the batch before rerunning checks.',
  unsupported_origin: 'The batch does not have supported owner-upload evidence.',
  evidence_not_ready: 'Included files need current security and preparation checks.',
  interpretation_not_ready: 'Some included files could not be prepared for analysis.',
  unmapped_source_rows: 'Some source rows could not be grouped for analysis.',
  pdf_extraction_unavailable: 'PDF analysis is unavailable. Your file and request are retained.',
  analysis_capacity_exceeded: 'The evidence exceeds the current analysis capacity.',
  no_supported_invoices: 'There are no supported invoices in the batch.',
  case_not_editable: 'This invoice can no longer be rerun.',
}

class RerunFailure extends Error {
  readonly status: number

  constructor(status: number) {
    super('Rerun request failed')
    this.status = status
  }
}

function readCommand(value: unknown, caseVersion: string) {
  if (!object(value) || typeof value.expected_case_version !== 'string') throw new RerunFailure(0)
  if (value.expected_case_version !== caseVersion) throw new RerunFailure(409)
  if (!Array.isArray(value.reason_codes) || value.reason_codes.length > 16 ||
      !value.reason_codes.every(code => typeof code === 'string' && code.length <= 128) ||
      typeof value.owner_eligible !== 'boolean' || typeof value.allowed !== 'boolean' ||
      typeof value.expected_context_generation !== 'string' || !revision.test(value.expected_context_generation)) {
    throw new RerunFailure(0)
  }
  // The readiness endpoint also returns the original batch submission. Only a
  // receipt from the case-specific POST confirms this rerun.
  if (!value.allowed || !value.owner_eligible || value.reason_codes.length) {
    return (value.reason_codes as string[]).map(code => Object.hasOwn(blockerLabels, code)
      ? blockerLabels[code] : 'This case is unavailable for analysis.')
  }
  const config = value.configuration
  if (!object(config) || !configurationKeys.every(key => typeof config[key] === 'string' &&
      config[key].length > 0 && config[key].length <= 256) ||
      typeof config.rule_set_id !== 'string' || !uuid.test(config.rule_set_id) ||
      typeof config.definition_fingerprint !== 'string' || !/^[0-9a-f]{64}$/.test(config.definition_fingerprint)) {
    throw new RerunFailure(0)
  }
  return {
    ...Object.fromEntries(configurationKeys.map(key => [key, config[key] as string])),
    expected_case_version: caseVersion,
    expected_context_generation: value.expected_context_generation,
  }
}

interface Props {
  org: string
  detail: CaseDetail
  actorId: string
  unauthorized: () => void
  onRefresh: () => void
  onQueued: (trigger: HTMLElement) => void
}

export function CaseRerun({ org, detail, actorId, unauthorized, onRefresh, onQueued }: Props) {
  const { id: caseId, batch_id: batchId, version } = detail
  const orgPath = `/api/v1/organizations/${org}`
  const base = `${orgPath}/cases/${caseId}`
  const key = recoveryKey(actorId, org, batchId, caseId)
  const [pending, setPending] = useState<Attempt | null>(() => restore(key, true))
  const [command, setCommand] = useState<Record<string, string> | null>(null)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [refreshRequired, setRefreshRequired] = useState(false)
  const active = useRef<AbortController | null>(null)
  const lock = useRef(false)
  const { target, start: focusAfter, complete: moveFocus, cancel: cancelFocus } = usePaginationFocus()
  const running = ['queued', 'running'].includes(detail.state.processing)
  // A finished CSV case that still needs review may request an unchanged rerun (for example to retry
  // matching assistance). Server readiness remains the gate before any write is offered.
  const csvReview = !detail.extraction_url && detail.accepted_analysis?.graph_version === 'csv-batch-pipeline-v1' &&
    detail.state.processing === 'completed' && detail.state.current_outcome === 'awaiting_review'
  const available = !running && (detail.state.analysis_freshness === 'stale' || detail.state.processing === 'failed' ||
    (Boolean(detail.extraction_url) && detail.state.processing === 'completed') || csvReview)

  useEffect(() => {
    const controller = new AbortController()
    active.current = controller
    return () => controller.abort()
  }, [])

  async function request(signal: AbortSignal, path: string, init: RequestInit = {}) {
    const response = await fetch(path, {
      ...init,
      credentials: 'same-origin',
      cache: 'no-store',
      redirect: 'error',
      signal: AbortSignal.any([signal, AbortSignal.timeout(15_000)]),
      headers: { 'X-Correlation-ID': crypto.randomUUID(), ...init.headers },
    })
    signal.throwIfAborted()
    if (response.status === 401) unauthorized()
    if (!response.ok) throw new RerunFailure(response.status)
    return response
  }

  async function prepare(trigger: HTMLElement) {
    const signal = active.current?.signal
    if (!signal || signal.aborted || lock.current || !available || pending || refreshRequired) return
    lock.current = true
    setBusy(true)
    setCommand(null)
    setMessage('')
    focusAfter(trigger)
    try {
      const response = await request(signal, base + '/analysis-readiness')
      const value = readCommand(await response.json(), version)
      signal.throwIfAborted()
      if (Array.isArray(value)) setMessage([...new Set(value)].join(' ') || 'This case is unavailable for analysis.')
      else setCommand(value)
    } catch (error) {
      if (!signal.aborted) {
        const changed = error instanceof RerunFailure && [401, 403, 404, 409].includes(error.status)
        setRefreshRequired(changed)
        setMessage(changed ? 'Case access or inputs changed. Refresh before rerunning.' : 'Could not check whether this case is ready. Try again.')
      }
    } finally {
      lock.current = false
      if (!signal.aborted) {
        setBusy(false)
        moveFocus()
      }
    }
  }

  async function submit(trigger: HTMLElement) {
    const signal = active.current?.signal
    if (!signal || signal.aborted || lock.current || refreshRequired || (!pending && (!command || !available))) return
    const attempt = pending ?? { key: crypto.randomUUID(), command: command! }
    let dispatched = false
    let retained = true
    lock.current = true
    setBusy(true)
    setMessage('')
    focusAfter(trigger)
    try {
      const csrf = await request(signal, '/api/v1/auth/csrf', { method: 'POST' })
      const proof: unknown = await csrf.json()
      signal.throwIfAborted()
      if (!object(proof) || typeof proof.csrf_token !== 'string' || !/^[A-Za-z0-9_-]{43}$/.test(proof.csrf_token)) {
        throw new RerunFailure(0)
      }
      retained = retain(key, attempt)
      dispatched = true
      const response = await request(signal, base + '/analysis', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': proof.csrf_token, 'Idempotency-Key': attempt.key },
        body: JSON.stringify(attempt.command),
      })
      const receipt: unknown = await response.json()
      signal.throwIfAborted()
      if (response.status !== 202 || !object(receipt) || typeof receipt.id !== 'string' || !uuid.test(receipt.id) ||
          receipt.batch_id !== batchId || receipt.case_id !== caseId || receipt.request_count !== 1 ||
          receipt.context_generation !== attempt.command.expected_context_generation ||
          receipt.requests_url !== `${orgPath}/batches/${batchId}/analysis-submissions/${receipt.id}/requests`) {
        throw new RerunFailure(0)
      }
      forget(key)
      setPending(null)
      setCommand(null)
      cancelFocus()
      onQueued(trigger)
    } catch (error) {
      if (!signal.aborted) {
        const status = error instanceof RerunFailure ? error.status : 0
        if ((dispatched && definiteRejections.includes(status)) || [401, 403, 404].includes(status)) {
          forget(key)
          setPending(null)
          setCommand(null)
          setRefreshRequired(true)
          setMessage('The rerun was not accepted. Refresh the case before trying again.')
        } else if (pending || dispatched) {
          setPending(attempt)
          setCommand(null)
          setMessage('The rerun could not be confirmed. Retrying sends the same request and cannot queue it twice.' +
            (retained ? '' : ' Keep this page open to retain the retry.'))
        } else {
          setMessage('Could not prepare to submit. No rerun request was sent.')
        }
        moveFocus()
      }
    } finally {
      lock.current = false
      if (!signal.aborted) setBusy(false)
    }
  }

  if (!pending && !available) return null

  return <Paper component="section" aria-label="Rerun reconciliation checks" variant="outlined" sx={{ p: { xs: 2, sm: 3 }, my: 2 }}>
    <Stack spacing={2}>
      <Typography component="h2" variant="h2" tabIndex={-1} ref={target}>
        {pending ? 'Rerun outcome unconfirmed' : 'Rerun reconciliation checks'}
      </Typography>
      <Typography variant="body2">
        {pending ? 'Retrying uses the original request and checks whether it already queued.'
          : 'Rerunning queues checks for this invoice only, using the current batch context. It may use the configured AI service.'}
      </Typography>
      {message && <Alert severity="warning">{message}</Alert>}
      {busy && <Typography role="status">{pending || command ? 'Submitting rerun…' : 'Checking readiness…'}</Typography>}
      {command && <Typography>This invoice is ready to queue. Existing results remain in history.</Typography>}
      <Stack direction={{ xs: 'column', sm: 'row' }} sx={{ gap: 1, alignItems: { sm: 'flex-start' } }}>
        {refreshRequired ? <Button onClick={onRefresh}>Refresh case</Button>
          : pending || command ? <Button variant="contained" aria-disabled={busy} onClick={event => void submit(event.currentTarget)}>
            {pending ? 'Retry same rerun' : 'Rerun checks'}
          </Button> : <Button aria-disabled={busy} onClick={event => void prepare(event.currentTarget)}>Check rerun readiness</Button>}
        {command && <Button aria-disabled={busy} onClick={() => { if (!lock.current) { setCommand(null); setMessage('') } }}>Cancel rerun</Button>}
      </Stack>
    </Stack>
  </Paper>
}
