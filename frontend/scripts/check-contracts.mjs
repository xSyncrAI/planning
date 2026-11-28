// Independent frontend release consumption. No application/server imports.
import fs from 'node:fs'
import path from 'node:path'
import crypto from 'node:crypto'
import { fileURLToPath } from 'node:url'
import Ajv2020 from 'ajv/dist/2020.js'
import addFormats from 'ajv-formats'

const service = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const version = fs.readFileSync(path.join(service, 'contracts/CURRENT'), 'utf8').trim()
const release = path.join(service, 'contracts/releases', version)
export function checkRelease(release) {
  const read = name => JSON.parse(fs.readFileSync(path.join(release, name), 'utf8'))
  const manifest = read('manifest.json')
  const required = ['application.openapi.json', 'business-foundation.openapi.json', 'examples/components.json', 'examples/retries.json']
  if (required.some(name => !Object.hasOwn(manifest.artifacts, name))) throw new Error('Incomplete frontend manifest')
  for (const [name, record] of Object.entries(manifest.artifacts)) {
    if (path.isAbsolute(name) || name.split('/').includes('..')) throw new Error('Invalid artifact path')
    const digest = crypto.createHash('sha256').update(fs.readFileSync(path.join(release, name))).digest('hex')
    if (digest !== record.sha256) throw new Error(`Consumer digest drift: ${name}`)
  }
  const [major, minor] = manifest.version.split('.').map(Number)
  if (major > 2 || (major === 2 && minor >= 3)) {
    const application = read('application.openapi.json')
    const bootstrap = application.paths['/api/v1/auth/csrf']?.post
    if (!bootstrap || bootstrap.requestBody || !bootstrap.parameters.some(p => p.name === 'Origin' && p.required) || bootstrap.parameters.some(p => p.name === 'X-CSRF-Token')) throw new Error('Missing referer-free bootstrap contract')
    const validator = new Ajv2020({ strict: false })
    const schema = { ...bootstrap.responses['200'].content['application/json'].schema, components: application.components }
    const validate = validator.compile(schema)
    if (!validate({ csrf_token: 'a'.repeat(43) }) || validate({ csrf_token: 'short' })) throw new Error('Invalid bootstrap wire proof schema')
  }
  if (major > 21 || (major === 21 && minor >= 1)) {
    if (!Object.hasOwn(manifest.artifacts, 'examples/link-discovery.json')) throw new Error('Missing relationship discovery examples')
    const application = read('application.openapi.json'), validator = new Ajv2020({ strict: false })
    addFormats(validator)
    for (const example of read('examples/link-discovery.json')) {
      const schema = { $ref: `#/components/schemas/${example.component}`, components: application.components }
      if (validator.compile(schema)(example.value) !== example.schema_valid) throw new Error(`Discovery wire example mismatch: ${example.name}`)
    }
  }
  if (manifest.artifacts['examples/review-projection.json']) {
    const application=read('application.openapi.json'), validator=new Ajv2020({strict:false});addFormats(validator)
    for(const example of read('examples/review-projection.json'))if(validator.compile({$ref:`#/components/schemas/${example.component}`,components:application.components})(example.value)!==example.schema_valid)throw new Error(`Review projection wire mismatch: ${example.name}`)
  }
  const foundation = read('business-foundation.openapi.json')
  if (Object.keys(foundation.paths).length || foundation['x-contract-status'] !== 'planned') throw new Error('Planned foundation falsely advertises routes')
  const ajv = new Ajv2020({ strict: false, allErrors: true })
  addFormats(ajv)
  for (const example of read('examples/components.json')) {
    const schema = { $ref: `#/components/schemas/${example.component}`, components: foundation.components }
    if (ajv.compile(schema)(example.value) !== example.schema_valid) throw new Error(`Schema example mismatch: ${example.name}`)
  }
  if (major > 7 || (major === 7 && minor >= 4)) {
    if (!Object.hasOwn(manifest.artifacts, 'examples/case-corrections.json')) throw new Error('Missing correction examples')
    const application = read('application.openapi.json')
    const command = application.paths['/api/v1/organizations/{organization_id}/cases/{case_id}/corrections'].post.requestBody.content['application/json'].schema
    const schemas = { request: command, receipt: { $ref: '#/components/schemas/CorrectionReceipt' }, error: { $ref: '#/components/schemas/CorrectionErrorEnvelope' } }
    for (const example of read('examples/case-corrections.json')) {
      const schema = { ...schemas[example.kind], components: application.components }
      if (ajv.compile(schema)(example.value) !== example.schema_valid) throw new Error(`Correction wire example mismatch: ${example.name}`)
    }
  }
  if (major > 9 || (major === 9 && minor >= 2)) {
    if (!Object.hasOwn(manifest.artifacts, 'examples/summary.json')) throw new Error('Missing summary examples')
    const application = read('application.openapi.json')
    for (const example of read('examples/summary.json')) {
      const schema = { $ref: `#/components/schemas/${example.component}`, components: application.components }
      if (ajv.compile(schema)(example.value) !== example.schema_valid) throw new Error(`Summary wire example mismatch: ${example.name}`)
    }
  }

  if (major >= 10) {
    if (!Object.hasOwn(manifest.artifacts, 'examples/matching.json')) throw new Error('Missing matching examples')
    const application = read('application.openapi.json')
    for (const example of read('examples/matching.json').filter(e => e.document === 'application.openapi.json')) {
      const schema = { $ref: `#/components/schemas/${example.component}`, components: application.components }
      if (ajv.compile(schema)(example.value) !== example.schema_valid) throw new Error(`Matching inspection example mismatch: ${example.name}`)
    }
  }
  if (major > 18 || (major === 18 && minor >= 2)) {
    if (!Object.hasOwn(manifest.artifacts, 'examples/history.json')) throw new Error('Missing history examples')
    const application = read('application.openapi.json')
    for (const example of read('examples/history.json')) {
      const schema = { $ref: `#/components/schemas/${example.component}`, components: application.components }
      if (ajv.compile(schema)(example.value) !== example.schema_valid) throw new Error(`History wire example mismatch: ${example.name}`)
    }
  }

  if (Object.hasOwn(manifest.artifacts, 'examples/evaluation.json')) {
    const application = read('application.openapi.json')
    for (const example of read('examples/evaluation.json')) {
      const schema = { $ref: `#/components/schemas/${example.component}`, components: application.components }
      if (!ajv.compile(schema)(example.value)) throw new Error(`Evaluation wire example mismatch: ${example.name}`)
    }
  }

}

if (path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  checkRelease(release)
  console.log('PASS frontend contracts: local manifest, schema references and wire examples')
}
