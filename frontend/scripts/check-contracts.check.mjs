import { test } from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { checkRelease } from './check-contracts.mjs'

test('local consumer check rejects stale artifact and incomplete manifest', () => {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'xsyncrai-consumer-'))
  try {
    const version = fs.readFileSync('contracts/CURRENT', 'utf8').trim()
    fs.cpSync(`contracts/releases/${version}`, temp, { recursive: true })
    checkRelease(temp)
    const artifact = path.join(temp, 'application.openapi.json')
    const original = fs.readFileSync(artifact)
    fs.appendFileSync(artifact, ' ')
    assert.throws(() => checkRelease(temp), /digest drift/)
    fs.writeFileSync(artifact, original)
    const manifest = JSON.parse(fs.readFileSync(path.join(temp, 'manifest.json')))
    delete manifest.artifacts['examples/components.json']
    fs.writeFileSync(path.join(temp, 'manifest.json'), JSON.stringify(manifest))
    assert.throws(() => checkRelease(temp), /Incomplete/)
  } finally {
    fs.rmSync(temp, { recursive: true, force: true })
  }
})
