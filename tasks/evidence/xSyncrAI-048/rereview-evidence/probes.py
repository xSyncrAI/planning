"""Independent re-review probes. Run from repository root with synthetic/.venv/bin/python.
Only temporary development generation is mutated. JSON results are printed to stdout.
No runtime, held-out, demo, or sealing imports. Existing reviewer tests remain verbatim.
"""
import copy
import csv
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from collections import Counter
from fractions import Fraction
from pathlib import Path

ROOT = Path.cwd()
PACK = ROOT / 'tasks/evidence/xSyncrAI-048'
ENV = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


v = load('review_current', PACK / 'validate_preparation.py')
m = load('review_existing_mutations', PACK / 'mutation_regressions.py')
old = load('review_baseline', PACK / 'baseline/validate_preparation.r2.py')
result = {'identity': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in [m.CURRENT, m.BASELINE, m.REVIEW, PACK / 'mutation_regressions.py']}}
assert result['identity'][str(m.BASELINE.relative_to(ROOT))] == m.BASELINE_SHA256
assert result['identity'][str(m.REVIEW.relative_to(ROOT))] == m.REVIEW_SHA256

with tempfile.TemporaryDirectory(prefix='xs048-independent-rereview-') as temp:
    work = Path(temp)
    result['appendix_baseline'] = m.run_appendix(m.BASELINE, work)
    result['appendix_current'] = m.run_appendix(m.CURRENT, work)
    base = work / 'generated'
    rendered = {}
    for key, version in [('v01', 'v0.1'), ('v02', 'v0.2')]:
        for command in ['generate', 'verify']:
            subprocess.run([sys.executable, '-m', 'synthetic', command, '--dataset', version,
                            '--out', str(base / key)], env=ENV, check=True, capture_output=True)
        rendered[key] = work / ('rendered-' + key)
        subprocess.run([sys.executable, '-m', 'synthetic.render', 'generate', '--dataset', version,
                        '--source', str(base / key), '--out', str(rendered[key])],
                       env=ENV, check=True, capture_output=True)
    domains = v.parse_domains()
    result['baseline_current_failures'] = m.failures(v, domains, base)
    result['existing_33_regressions'] = m.run_regressions(old, v, domains, base)
    result['existing_raw_context'] = m.raw_regressions(v, domains, base)
    result['existing_inventory_controls'] = m.inventory_regressions(v, domains, base, rendered)
    assert len(result['existing_33_regressions']) == 33
    assert all(not r['before'] and r['after'] and not any(x.startswith('CRASH') for x in r['after'])
               for r in result['existing_33_regressions'])

    def compare():
        return m.failures(v, domains, base)

    def mutate(name, key, relative, edit):
        path = base / key / relative
        original = path.read_bytes()
        doc = json.loads(original)
        edit(doc)
        path.write_text(json.dumps(doc))
        try:
            return {'probe': name, 'failures': compare()}
        finally:
            path.write_bytes(original)

    probes = []
    probes.append(mutate('DC35 null receipt limit: potential 0 -> 999', 'v01',
        'evaluation/batches/DB14.json', lambda j: j['po_lines']['P35/1']['receipt_coverage']
        ['compared']['potential_demand'].update(exact='999')))
    probes.append(mutate('DC35 null receipt limit: potential operand omitted', 'v01',
        'evaluation/batches/DB14.json', lambda j: j['po_lines']['P35/1']['receipt_coverage']
        ['compared'].pop('potential_demand')))

    def aliased_bad_first(j):
        # Keep original entry last: dict-by-po_line_key silently overwrites the first.
        original = j['po_lines']
        bad = copy.deepcopy(original['P76/1'])
        bad['receipt_coverage'].update(result='pass', code=None, category=None)
        bad['participants'] = []
        j['po_lines'] = {'REVIEW_ALIAS': bad, **original}
    probes.append(mutate('DB23 duplicate physical PO key; hidden pass and no participants', 'v02',
                         'evaluation/batches/DB23.json', aliased_bad_first))
    result['new_adjacent_probes'] = probes

    # Independently enumerate raw-source R1 observations. Do not use current R1_CONDITIONS,
    # r1_inventory or label check results to derive supplier/PO/line confirmation.
    # Labels supply record location and an expected comparison, never numeric/link answers.
    observations = []
    mismatches = []
    for key in ['v01', 'v02']:
        ds = v.Dataset(key, base / key)
        source_docs = {}
        for plan in ds.plan.values():
            path = ds.root / 'render' / plan['token'] / 'documents.json'
            if path.exists():
                owners = {ref: doc['render_for'] for ref, doc in plan['documents'].items()
                          if 'render_for' in doc}
                for doc in json.loads(path.read_text())['documents']:
                    if doc.get('render_ref') in owners:
                        source_docs[owners[doc['render_ref']]] = doc
        injections = json.loads((rendered[key] / 'evaluation/injected.json').read_text())
        collections = [('csv', ds.root / 'evaluation/labels')]
        collections += [(p.name, p) for p in (rendered[key] / 'evaluation/labels').iterdir()
                        if p.name != 'csv']
        for path_name, folder in collections:
            for path in sorted(folder.glob('*.json')):
                lab = json.loads(path.read_text())
                if not lab.get('checks', {}).get('invoice'):
                    continue
                case = lab['identity']['plan_id']
                batch = lab['identity']['batch']
                if path_name == 'csv':
                    # Source record locator only. Scope to the document as well as the record key.
                    provenance = next(f['provenance'][0] for fields in lab['fields']['lines'].values()
                                      for f in fields.values() if isinstance(f.get('provenance'), list)
                                      and f['provenance'])
                    allrows = ds.rows(batch, later=True)['invoices']
                    anchor = next(r for r in allrows if r['_document'] == provenance['document_key']
                                  and r['_record'] == provenance['record_number'])
                    rows = [r for r in allrows if r['_document'] == anchor['_document']
                            and r['source_invoice_record_id'] == anchor['source_invoice_record_id']]
                else:
                    source = source_docs[case]
                    rows = [{**source['header'], **line} for line in source['lines']]
                head = rows[0]
                refs = ds.rows(batch)
                supplier = head.get('supplier_id', '')
                supplier_ok = bool(supplier) and sum(r['supplier_id'] == supplier for r in refs['suppliers']) == 1
                po = head.get('po_number', '')
                # DC16 is a declared controlled misread, not a source truth change.
                if path_name == 'pdf_controlled' and case in injections:
                    result.setdefault('controlled_injections', {})[case] = injections[case]
                    if injections[case]['mode'] == 'misread':
                        assert case == 'DC16'
                        po = injections[case]['injected'][0]['injected_value']
                        po_ok = supplier_ok and any(r['po_number'] == po and r['supplier_id'] == supplier
                                                   for r in refs['purchase_orders'])
                    else:
                        po_ok = supplier_ok and any(r['po_number'] == po and r['supplier_id'] == supplier
                                                   for r in refs['purchase_orders'])
                else:
                    po_ok = supplier_ok and any(r['po_number'] == po and r['supplier_id'] == supplier
                                               for r in refs['purchase_orders'])
                counts = Counter(r['line_number'] for r in rows)
                mappings = Counter(r.get('po_line_number', '') for r in rows)
                for scope, raw, fields, confirmed in [('invoice', head, ['supplier_id', 'po_number'], supplier_ok and po_ok)] + [
                    ('L' + r['line_number'], r, ['po_line_number'],
                     po_ok and counts[r['line_number']] == 1 and mappings[r.get('po_line_number', '')] == 1
                     and any(p['po_number'] == po and p['po_line_number'] == r.get('po_line_number')
                             and p['item_code'] == r.get('item_code') for p in refs['purchase_orders'])) for r in rows]:
                    absent = any(not raw.get(f) for f in fields)
                    if not absent and confirmed:
                        continue
                    # Avoid counting repeated source line number twice: check key is line scope.
                    identity = (key, path_name, case, scope)
                    if any(o['identity'] == identity for o in observations):
                        continue
                    known_names = (['invoice_number', 'invoice_date', 'currency', 'tax', 'shipping', 'discount', 'invoice_total']
                                   if scope == 'invoice' else ['line_number', 'item_code', 'quantity', 'unit', 'unit_price', 'line_amount'])
                    unavailable = any(not raw.get(f) for f in known_names)
                    structural = scope != 'invoice' and counts[raw['line_number']] > 1
                    for field, scale in [('quantity', 3), ('unit_price', 4), ('line_amount', 2), ('tax', 2),
                                         ('shipping', 2), ('discount', 2), ('invoice_total', 2)]:
                        if field not in known_names or not raw.get(field):
                            continue
                        try:
                            value = Fraction(raw[field])
                            unavailable |= (value * 10**scale).denominator != 1
                        except ValueError:
                            unavailable = True
                    current = 'unable_to_evaluate' if unavailable or structural else 'pass'
                    scoped = lab['checks']['invoice'] if scope == 'invoice' else lab['checks']['lines'][scope[1:]]
                    expected_code = None if current == 'pass' or structural else 'missing_required_field'
                    if (scoped['required_fields']['result'], scoped['required_fields'].get('code')) != (current, expected_code):
                        mismatches.append(identity)
                    observations.append({'identity': identity, 'absent': absent, 'confirmed': confirmed,
                                         'known_value_result': current, 'known_value_code': expected_code})
    result['independent_R1'] = {'observations': observations, 'label_mismatches': mismatches}
    for name, predicate in [('presence', lambda o: o['absent']), ('confirmation', lambda o: not o['confirmed'])]:
        changes = [o for o in observations if o['known_value_result'] == 'pass' and predicate(o)]
        result['independent_R1'][name] = {'changes': len(changes), 'cases': len({o['identity'][2] for o in changes}),
                                        'paths': dict(Counter(o['identity'][1] for o in changes))}
    assert len(observations) == 39 and not mismatches
    assert result['independent_R1']['presence']['changes'] == 22
    assert result['independent_R1']['confirmation']['changes'] == 37

    # Does the implemented inventory detect a reason-code corruption on a passing disputed PDF check?
    path = rendered['v01'] / 'evaluation/labels/pdf_controlled/DC38.json'
    original = path.read_bytes()
    label = json.loads(original)
    label['checks']['invoice']['required_fields']['code'] = 'missing_required_field'
    path.write_text(json.dumps(label))
    try:
        checks = v.Checks()
        v.r1_inventory(m.fresh(v, base), rendered, checks)
        v.pending_render_checks(m.fresh(v, base), rendered, checks)
        result['R1_passing_code_probe'] = checks.failures
    finally:
        path.write_bytes(original)

    # DC88 must select its own (case, line), not DC87's potential L1 on the same PO line.
    ds = v.Dataset('v02', base / 'v02')
    rows = ds.case_rows('DC88')
    po_results = v.recompute_po_lines(ds, 'DB26', domains)
    derived = v.derive_case(ds, 'DB26', rows, domains)
    good = v.derive_outcome('DC88', derived, rows, po_results, set())
    changed = copy.deepcopy(po_results)
    for entry in changed.values():
        for person in entry['participants']:
            if person['case'] == 'DC88':
                person['demand_class'] = 'unbounded'
    blocked = v.derive_outcome('DC88', derived, rows, changed, set())
    result['DC88_case_plus_line'] = {'actual': good, 'own_participation_made_unbounded': blocked}
    assert (good, blocked) == ('auto_cleared', 'awaiting_review')
    result['raw_duplicate_identifiers'] = {
        c: {k: ds.case_rows(c)[0][k] for k in ['supplier_id', 'invoice_number']}
        for c in ['DC79', 'DC80', 'DC81', 'DC82', 'DC83', 'DC84']}
    ids = result['raw_duplicate_identifiers']
    assert ids['DC79'] == ids['DC80']
    assert ids['DC81']['invoice_number'] == ids['DC82']['invoice_number']
    assert ids['DC81']['supplier_id'] != ids['DC82']['supplier_id']
    assert ids['DC83']['invoice_number'] != ids['DC84']['invoice_number']
    assert ids['DC83']['invoice_number'].lower() == ids['DC84']['invoice_number'].lower()

    result['independent_metric_samples'] = []
    for key, case in [('v01', 'DC55'), ('v02', 'DC70'), ('v02', 'DC71'), ('v02', 'DC74')]:
        ds = v.Dataset(key, base / key)
        rows = ds.case_rows(case)
        raw = ds.rows(ds.label(case)['identity']['batch'])
        for row in rows:
            q = Fraction(row['quantity'])
            price = Fraction(row['unit_price'])
            if (q * 1000).denominator != 1:
                continue
            target = (row['po_number'], row['po_line_number'])
            po = next(p for p in raw['purchase_orders'] if (p['po_number'], p['po_line_number']) == target)
            variance = (price - Fraction(po['unit_price'])) * q
            receipts = {(r['receipt_id'], r['receipt_line_id']): r for r in raw['receipts']
                        if (r['po_number'], r['po_line_number']) == target}
            received = sum(Fraction(r['received_quantity']) for r in receipts.values())
            demand_rows = [r for r in raw['invoices'] if (r['po_number'], r['po_line_number']) == target]
            unsupported = (q - received) * price if len(demand_rows) == 1 and q > received else None
            wanted = {}
            if variance:
                wanted['price_variance'] = variance
            if unsupported is not None:
                wanted['unsupported_quantity_value'] = unsupported
            if wanted:
                wanted['invoice_value'] = q * price
            labeled = ds.label(case)['metrics'].get(row['line_number'], {})
            assert set(labeled) == set(wanted)
            assert all(Fraction(labeled[k]['exact']) == val for k, val in wanted.items())
            result['independent_metric_samples'].append(
                {'case': case, 'line': row['line_number'], 'derived': {k: str(val) for k, val in wanted.items()}})

    # Recheck numeric claim using integer coefficients, not the implementation helper.
    assert (10**15 - 1) * (10**16 - 1) == 9999999999999989000000000000001
    assert (10**15 - 1) * 9999999999950001 == 9999999999949991000000000049999
    assert (2147483647 + 2) * (10**18 - 1) == 2147483648999999997852516351
    result['integer_decimal_bounds'] = 'passed: product scale 7, half-cent vector scale 7, invoice bound scale 2'

print(json.dumps(result, indent=2))
