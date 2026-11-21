// Presentation only. Accepted checks and exact decimal strings remain authoritative.
export interface Finding {
  id: string
  sentence: string
  incomplete: boolean
  sentence_url: string
  check_type: string
  result: 'pass' | 'fail' | 'unable_to_evaluate'
  compared: Record<string, string | null>
  scope?: string
  issue_category?: string | null
}

const checks: Record<string, string> = {
  duplicate_detection: 'Duplicate invoice check',
  supplier_identity: 'Supplier match',
  po_link: 'Purchase order match',
  po_line_link: 'Purchase order line match',
  unit_price_vs_po: 'Invoice price vs. PO price',
  receipt_coverage: 'Goods received check',
  po_quantity_ceiling: 'Ordered quantity check',
  invoice_total_arithmetic: 'Invoice total check',
  line_arithmetic: 'Invoice line amount check',
  required_fields: 'Required information',
  input_validation: 'Input validation',
  unit_compatibility: 'Unit of measure check',
  record_structure: 'Invoice structure check',
  currency_supported: 'Supported currency check',
}
const keys: Record<string, string> = {
  invoice_price: 'Invoice unit price', po_price: 'PO unit price',
  price_variance: 'Total price variance', stated_total: 'Invoice total',
  expected_total: 'Calculated total', stated_line_amount: 'Invoice line amount',
  expected_line_amount: 'Calculated line amount',
  confirmed_demand: 'Confirmed invoice quantity', potential_demand: 'Potential invoice quantity',
  shortfall: 'Quantity shortfall', candidate_case_ids: 'Related cases',
  eligible_receipts: 'Eligible quantity received',
}
const order = Object.keys(checks)
export function humanLabel(value: string) {
  const words = value.replaceAll('_', ' ').replace(/\bpo\b/gi, 'PO').replace(/\bid\b/gi, 'ID')
  return words.charAt(0).toUpperCase() + words.slice(1)
}
export function checkTitle(finding: Finding) {
  if (finding.check_type === 'required_fields' && finding.scope === 'line') return 'Required line information'
  return checks[finding.check_type] ?? humanLabel(finding.check_type)
}
export function comparisonLabel(check: string, key: string) {
  if (key === 'limit') return check === 'receipt_coverage' ? 'Eligible quantity received' : check === 'po_quantity_ceiling' ? 'PO quantity ordered' : 'Check limit'
  return keys[key] ?? humanLabel(key)
}
export function comparisonRows(finding: Finding) {
  const preferred = finding.check_type === 'unit_price_vs_po' ? ['invoice_price', 'po_price', 'price_variance']
    : finding.check_type === 'invoice_total_arithmetic' ? ['stated_total', 'expected_total']
    : finding.check_type === 'line_arithmetic' ? ['stated_line_amount', 'expected_line_amount']
    : ['confirmed_demand', 'potential_demand', 'limit', 'shortfall']
  return Object.entries(finding.compared)
    .filter(([key, value]) => key !== 'candidate_case_ids' && !(key === 'shortfall' && value === null && finding.result === 'pass'))
    .sort(([a], [b]) => (preferred.includes(a) ? preferred.indexOf(a) : 100) - (preferred.includes(b) ? preferred.indexOf(b) : 100) || a.localeCompare(b))
    .map(([key, value]) => ({key, label: comparisonLabel(finding.check_type, key), value: value ?? 'Not available'}))
}
export function checkSummary(finding: Finding) {
  if (finding.result === 'unable_to_evaluate') return finding.issue_category === 'unsupported'
    ? 'This check cannot be evaluated under the supported rules. Review the available evidence.'
    : 'There is not enough validated information to complete this check. Review the available evidence.'
  if (finding.result === 'pass') return 'This check passed in the accepted analysis.'
  switch (finding.check_type) {
    case 'duplicate_detection': return 'Possible duplicate invoices were identified. Review the related cases; neither invoice has been rejected by this check.'
    case 'unit_price_vs_po': return 'The invoice unit price does not match the purchase order price.'
    case 'receipt_coverage': return 'Invoice demand exceeds the eligible quantity received for this PO line.'
    case 'po_quantity_ceiling': return 'The ordered quantity check requires review for this PO line.'
    case 'invoice_total_arithmetic': return 'The invoice total does not match the calculated total.'
    case 'line_arithmetic': return 'The invoice line amount does not match the calculated amount.'
    default: return 'This check requires review. Inspect the supporting values and evidence.'
  }
}
export function sortFindings(items: Finding[]) {
  const rank = (f: Finding) => order.includes(f.check_type) ? order.indexOf(f.check_type) : order.length
  return [...items].sort((a, b) => rank(a) - rank(b) || checkTitle(a).localeCompare(checkTitle(b)) || (a.scope ?? '').localeCompare(b.scope ?? '') || a.id.localeCompare(b.id))
}
export function candidateIds(finding: Finding) {
  const raw = finding.compared.candidate_case_ids
  if (!raw) return []
  const values = raw.split(',').map(x => x.trim())
  return values.length <= 100 && values.every(x => /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(x)) ? [...new Set(values)] : []
}
