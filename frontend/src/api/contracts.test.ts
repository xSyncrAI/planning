import Ajv2020 from 'ajv/dist/2020'
import addFormats from 'ajv-formats'
import { afterEach, expect, it, vi } from 'vitest'
import { runDemo, validateResult } from './demo'

import schema from '../../contracts/releases/1.0.1/application.openapi.json'
const ajv = new Ajv2020({ strict: false })
addFormats(ajv)
const validateRequest = ajv.compile({ $ref: '#/components/schemas/DemoRequest', components: schema.components })
const validateResponse = ajv.compile({ $ref: '#/components/schemas/DemoResult', components: schema.components })

afterEach(() => vi.unstubAllGlobals())

it('serializes a released request and consumes a released result with separate trace identity', async () => {
  const payload = { schema_version: '1.0' as const, request_id: crypto.randomUUID(), message: '  Hello   xSyncrAI  ' }
  const result = { ...payload, normalized_message: 'Hello xSyncrAI', workflow_version: 'demo-v1', status: 'completed', demo: true, steps: ['normalize_message', 'build_result'] }
  const { message: _message, ...wireResult } = result
  expect(validateResponse(wireResult)).toBe(true)
  vi.stubGlobal('fetch', vi.fn((_url, init) => {
    expect(validateRequest(JSON.parse(init.body))).toBe(true)
    expect(init.headers['X-Correlation-ID']).toMatch(/^[0-9a-f-]{36}$/)
    expect(init.headers['X-Correlation-ID']).not.toBe(payload.request_id)
    return Promise.resolve(new Response(JSON.stringify(wireResult)))
  }))
  await expect(runDemo(payload, new AbortController().signal)).resolves.toEqual(wireResult)
  const changed = { ...wireResult, unexpected_field: true }
  expect(validateResponse(changed)).toBe(false)
  expect(() => validateResult(changed, payload)).toThrow()
})
