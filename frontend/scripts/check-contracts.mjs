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
  const foundation = read('business-foundation.openapi.json')
  if (Object.keys(foundation.paths).length || foundation['x-contract-status'] !== 'planned') throw new Error('Planned foundation falsely advertises routes')
  const ajv = new Ajv2020({ strict: false, allErrors: true })
  addFormats(ajv)
  for (const example of read('examples/components.json')) {
    const schema = { $ref: `#/components/schemas/${example.component}`, components: foundation.components }
    if (ajv.compile(schema)(example.value) !== example.schema_valid) throw new Error(`Schema example mismatch: ${example.name}`)
  }
}

if (path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  checkRelease(release)
  console.log('PASS frontend contracts: local manifest, schema references and wire examples')
}
