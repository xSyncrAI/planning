import { test } from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import crypto from 'node:crypto'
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

test('correction examples remain required and schema checked', () => {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'xsyncrai-corrections-'))
  try {
    const version = fs.readFileSync('contracts/CURRENT', 'utf8').trim()
    fs.cpSync(`contracts/releases/${version}`, temp, { recursive: true })
    const manifestPath = path.join(temp, 'manifest.json')
    const manifest = JSON.parse(fs.readFileSync(manifestPath))
    const name = 'examples/case-corrections.json'
    const record = manifest.artifacts[name]
    delete manifest.artifacts[name]
    fs.writeFileSync(manifestPath, JSON.stringify(manifest))
    assert.throws(() => checkRelease(temp), /Missing correction examples/)
    manifest.artifacts[name] = record
    const examples = JSON.parse(fs.readFileSync(path.join(temp, name)))
    examples.find(x => x.kind === 'receipt').value.case_version = '0'
    const data = JSON.stringify(examples)
    fs.writeFileSync(path.join(temp, name), data)
    manifest.artifacts[name].sha256 = crypto.createHash('sha256').update(data).digest('hex')
    fs.writeFileSync(manifestPath, JSON.stringify(manifest))
    assert.throws(() => checkRelease(temp), /Correction wire example mismatch/)
  } finally {
    fs.rmSync(temp, { recursive: true, force: true })
  }
})

test('summary examples remain required and schema checked', () => {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'xsyncrai-summary-'))
  try {
    const version = fs.readFileSync('contracts/CURRENT', 'utf8').trim()
    fs.cpSync(`contracts/releases/${version}`, temp, { recursive: true })
    const manifestPath = path.join(temp, 'manifest.json')
    const manifest = JSON.parse(fs.readFileSync(manifestPath))
    const name = 'examples/summary.json'
    const record = manifest.artifacts[name]
    delete manifest.artifacts[name]
    fs.writeFileSync(manifestPath, JSON.stringify(manifest))
    assert.throws(() => checkRelease(temp), /Missing summary examples/)
    manifest.artifacts[name] = record
    const examples = JSON.parse(fs.readFileSync(path.join(temp, name)))
    examples[0].value.cases.total = '-1'
    const data = JSON.stringify(examples)
    fs.writeFileSync(path.join(temp, name), data)
    manifest.artifacts[name].sha256 = crypto.createHash('sha256').update(data).digest('hex')
    fs.writeFileSync(manifestPath, JSON.stringify(manifest))
    assert.throws(() => checkRelease(temp), /Summary wire example mismatch/)
  } finally {
    fs.rmSync(temp, { recursive: true, force: true })
  }
})

test('history examples remain required and enforce closed bounded wire schemas', () => {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'xsyncrai-history-'))
  try {
    const version = fs.readFileSync('contracts/CURRENT', 'utf8').trim()
    fs.cpSync(`contracts/releases/${version}`, temp, { recursive: true })
    const manifestPath = path.join(temp, 'manifest.json')
    const manifest = JSON.parse(fs.readFileSync(manifestPath))
    const name = 'examples/history.json'
    const record = manifest.artifacts[name]
    delete manifest.artifacts[name]
    fs.writeFileSync(manifestPath, JSON.stringify(manifest))
    assert.throws(() => checkRelease(temp), /Missing history examples/)
    manifest.artifacts[name] = record
    const examples = JSON.parse(fs.readFileSync(path.join(temp, name)))
    examples.find(x => x.component === 'HistoryFragment' && x.schema_valid).value.storage_key = 'must-not-leak'
    const data = JSON.stringify(examples)
    fs.writeFileSync(path.join(temp, name), data)
    manifest.artifacts[name].sha256 = crypto.createHash('sha256').update(data).digest('hex')
    fs.writeFileSync(manifestPath, JSON.stringify(manifest))
    assert.throws(() => checkRelease(temp), /History wire example mismatch/)
  } finally {
    fs.rmSync(temp, { recursive: true, force: true })
  }
})

test('discovery examples remain required and reject unbounded extra payloads', () => {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'xsyncrai-discovery-'))
  try {
    const version = fs.readFileSync('contracts/CURRENT', 'utf8').trim()
    fs.cpSync(`contracts/releases/${version}`, temp, { recursive: true })
    const manifestPath = path.join(temp, 'manifest.json'), manifest = JSON.parse(fs.readFileSync(manifestPath))
    const name = 'examples/link-discovery.json', record = manifest.artifacts[name]
    delete manifest.artifacts[name]
    fs.writeFileSync(manifestPath, JSON.stringify(manifest))
    assert.throws(() => checkRelease(temp), /Missing relationship discovery examples/)
    manifest.artifacts[name] = record
    const examples = JSON.parse(fs.readFileSync(path.join(temp, name)))
    examples[0].value.items[0].body_raw = 'must not enter discovery'
    const data = JSON.stringify(examples)
    fs.writeFileSync(path.join(temp, name), data)
    manifest.artifacts[name].sha256 = crypto.createHash('sha256').update(data).digest('hex')
    fs.writeFileSync(manifestPath, JSON.stringify(manifest))
    assert.throws(() => checkRelease(temp), /Discovery wire example mismatch/)
  } finally {
    fs.rmSync(temp, { recursive: true, force: true })
  }
})
