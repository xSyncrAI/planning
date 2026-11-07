const { test } = require('node:test')
const assert = require('node:assert/strict')
const Reporter = require('./reporter.cjs')
test('failure diagnostics omit raw secret-bearing errors', () => {
  const original = process.stdout.write
  let output = ''
  process.stdout.write = chunk => { output += chunk; return true }
  try {
    new Reporter().onTestEnd({title:'lifecycle'}, {status:'failed',error:{message:'SECRET_TOKEN',stack:'Error SECRET_TOKEN\n at lifecycle.spec.ts:42:8'}})
    new Reporter().onError({message:'SECRET_PASSWORD'})
  } finally { process.stdout.write = original }
  assert(!output.includes('SECRET_'))
  assert(output.includes('lifecycle.spec.ts:42:8'))
})
