export type DemoRequest = {
  schema_version: '1.0'
  request_id: string
  message: string
}

export type DemoResult = {
  schema_version: '1.0'
  request_id: string
  workflow_version: 'demo-v1'
  status: 'completed'
  demo: true
  normalized_message: string
  steps: ['normalize_message', 'build_result']
}

const messages: Record<string, string> = {
  workflow_unavailable: 'The workflow service is unavailable. Start it and try again.',
  workflow_timeout: 'The workflow service timed out. You can try again.',
  workflow_failed: 'The workflow service could not complete the demo.',
  workflow_invalid_response: 'The workflow service returned an invalid diagnostic result.',
}

// Match Python str.split() whitespace rather than assuming JavaScript \s is identical.
export function normalizeMessage(message: string): string {
  // eslint-disable-next-line no-control-regex -- Python whitespace includes these control separators.
  return message.split(/[\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+/u).filter(Boolean).join(' ')
}

export function validMessage(message: string): boolean {
  return Array.from(message).length >= 1 && Array.from(message).length <= 1000 && normalizeMessage(message).length > 0
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

export function validateResult(value: unknown, payload: DemoRequest): DemoResult {
  const keys = ['schema_version', 'request_id', 'workflow_version', 'status', 'demo', 'normalized_message', 'steps']
  if (!isRecord(value) || Object.keys(value).length !== keys.length || !keys.every(key => key in value)
    || value.schema_version !== '1.0' || value.request_id !== payload.request_id
    || value.workflow_version !== 'demo-v1' || value.status !== 'completed' || value.demo !== true
    || value.normalized_message !== normalizeMessage(payload.message)
    || !Array.isArray(value.steps) || value.steps.length !== 2
    || value.steps[0] !== 'normalize_message' || value.steps[1] !== 'build_result') {
    throw new Error('The application returned an invalid or mismatched diagnostic result.')
  }
  return value as DemoResult
}

export async function runDemo(payload: DemoRequest, signal: AbortSignal): Promise<DemoResult> {
  let response: Response
  try {
    response = await fetch('/api/v1/demo-runs', {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Correlation-ID': crypto.randomUUID() },
      body: JSON.stringify(payload), signal,
    })
  } catch {
    if (signal.aborted) throw new Error('The application request timed out. You can try again.')
    throw new Error('The application API is unavailable. Start it and try again.')
  }
  let body: unknown
  try { body = await response.json() } catch {
    throw new Error('The application API returned an unreadable response. Check that it is running.')
  }
  if (!response.ok) {
    if (isRecord(body) && isRecord(body.error) && body.error.request_id === payload.request_id
      && typeof body.error.code === 'string' && Object.hasOwn(messages, body.error.code)) {
      throw new Error(messages[body.error.code])
    }
    throw new Error('The application API could not complete the diagnostic request.')
  }
  return validateResult(body, payload)
}
