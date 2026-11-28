import examples from '../../contracts/releases/24.0.0/examples/evaluation.json'
import type { Report } from './api'
// Consumer-owned copy keeps frontend builds independent of the backend checkout.
export const source = structuredClone(examples.find(e => e.component === 'Published')!.value.report) as Report
