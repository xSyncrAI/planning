"""Narrow independent closure probes. Run from repository root; only temp inputs mutate.
Reuses unchanged F1/F2 and DC38 blocks from the original independent probe source.
Does not rerun its unrelated 33-case, R1 enumeration, metric or Decimal suites.
"""
import copy
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

ROOT = Path.cwd()
PACK = ROOT / 'tasks/evidence/xSyncrAI-048'
ENV = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}
sys.dont_write_bytecode = True

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

m = load('closure_mutations', PACK / 'mutation_regressions.py')
v = load('closure_current', m.CURRENT)
r3 = load('closure_r3', m.REVIEWED)
for relative, digest in v.PRESERVED.items():
    assert hashlib.sha256((PACK / relative).read_bytes()).hexdigest() == digest, relative
source = m.PROBES.read_text()
assert hashlib.sha256(source.encode()).hexdigest() == m.PROBES_SHA256
# Exact source slices, unchanged statements; dedent only to execute at module scope.
adjacent = source[source.index('    def compare():'):source.index('    # Independently enumerate')]
pdf = source[source.index('    # Does the implemented inventory'):source.index('    # DC88 must')]
result = {'source_blocks': {name: hashlib.sha256(code.encode()).hexdigest()
                            for name, code in [('adjacent', adjacent), ('DC38', pdf)]}}
with tempfile.TemporaryDirectory(prefix='xs048-closure-') as temp:
    work = Path(temp)
    result['appendix_r2'] = m.run_appendix(m.BASELINE, work)
    result['appendix_current'] = m.run_appendix(m.CURRENT, work)
    for name, detected in m.APPENDIX_RESULTS:
        assert bool(result['appendix_current'][name]) == detected
        assert bool(result['appendix_r2'][name]) == m.PREVIOUS_APPENDIX.get(name, False)
    base = work / 'generated'
    rendered = {}
    for key, version in [('v01', 'v0.1'), ('v02', 'v0.2')]:
        for cmd in ['generate', 'verify']:
            subprocess.run([sys.executable, '-m', 'synthetic', cmd, '--dataset', version,
                            '--out', str(base / key)], env=ENV, check=True, capture_output=True)
        rendered[key] = work / ('rendered-' + key)
        subprocess.run([sys.executable, '-m', 'synthetic.render', 'generate', '--dataset', version,
                        '--source', str(base / key), '--out', str(rendered[key])],
                       env=ENV, check=True, capture_output=True)
    domains = v.parse_domains()
    result['clean_selected'] = m.failures(v, domains, base)
    assert not result['clean_selected']
    for name, module in [('r3', r3), ('current', v)]:
        namespace = dict(globals(), v=module, result={})
        exec(compile(textwrap.dedent(adjacent), str(m.PROBES) + ':unchanged-adjacent-block', 'exec'), namespace)
        result['original_probes_' + name] = namespace['result']['new_adjacent_probes']
    assert all(not p['failures'] for p in result['original_probes_r3'])
    assert all(p['failures'] and not any('CRASH' in f for f in p['failures']) for p in result['original_probes_current'])
    rows, controls = m.run_closure(r3, v, domains, base)
    result['closure_regressions'] = rows
    result['closure_controls'] = controls
    assert len(rows) == 11 and len(controls) == 6
    assert all(not r['before'] and r['after'] and not any('CRASH' in f for f in r['after']) for r in rows)
    assert all(bool(r['before']) == r['expected'] == bool(r['after']) for r in controls)
    assert not any('CRASH' in f for r in controls for f in r['after'] + r['before'])
    # Additional independent unknown-operand controls, beyond implementation's 11.
    path = base / 'v01/evaluation/batches/DB14.json'
    original = path.read_bytes()
    result['extra_unknown_operands'] = []
    for operand in ['confirmed_demand', 'potential_demand', 'limit']:
        for change in ['omitted', 'wrong']:
            j = json.loads(original)
            compared = j['po_lines']['P35/1']['receipt_coverage']['compared']
            if change == 'omitted':
                compared.pop(operand)
            else:
                compared[operand] = {'exact': '999', 'display': '999'}
            path.write_text(json.dumps(j))
            try:
                failures = m.failures(v, domains, base)
                assert failures and not any('CRASH' in f for f in failures)
                result['extra_unknown_operands'].append({'operand': operand, 'change': change, 'failures': failures})
            finally:
                path.write_bytes(original)
    # Directly inspect raw-PO conflict derivation in either order, without label answers.
    result['raw_PO_orders'] = []
    for field, replacement in [('ordered_quantity', '999'), ('unit_price', '999')]:
        for first in [True, False]:
            def edit(records):
                added = {**records[0], field: replacement}
                return [added, *records] if first else [*records, added]
            path, original = m.rewrite_po_rows(base, v, edit)
            try:
                data = v.Dataset('v02', base / 'v02')
                raw = data.rows('DB23')['purchase_orders'][0]
                key = (raw['po_number'], raw['po_line_number'])
                got = v.recompute_po_lines(data, 'DB23', domains)[key]
                assert got['ordered'] is None and got['ceiling'] == v.UNABLE
                assert any(f[1] == 'reference_key_conflict' for f in got['findings'])
                result['raw_PO_orders'].append({'field': field, 'first': first, 'ordered': got['ordered'],
                    'ceiling': got['ceiling'], 'findings': got['findings']})
            finally:
                path.write_bytes(original)
    namespace = dict(globals(), result={})
    exec(compile(textwrap.dedent(pdf), str(m.PROBES) + ':unchanged-DC38-block', 'exec'), namespace)
    result['DC38_passing_code'] = namespace['result']['R1_passing_code_probe']
    assert result['DC38_passing_code'] == []
    # Check that the known unfiltered lookup returns precisely the anchor-document rows
    # for every selected case, including later occurrences in its search space.
    result['selected_anchor_documents'] = []
    datasets = m.fresh(v, base)
    for case in v.SELECTED:
        ds = v.dataset_of(datasets, case)
        label = ds.label(case)
        provenance = next(f['provenance'][0] for fields in label['fields']['lines'].values()
                          for f in fields.values() if isinstance(f.get('provenance'), list) and f['provenance'])
        all_rows = ds.rows(label['identity']['batch'], later=True)['invoices']
        anchor = next(r for r in all_rows if r['_document'] == provenance['document_key']
                      and r['_record'] == provenance['record_number'])
        wanted = [r for r in all_rows if r['_document'] == anchor['_document']
                  and r['source_invoice_record_id'] == anchor['source_invoice_record_id']]
        assert ds.case_rows(case) == wanted
        result['selected_anchor_documents'].append({'case': case, 'document': anchor['_document'], 'rows': len(wanted)})
    result['structural_labels'] = {}
    for case in ['DC60', 'DC61']:
        ds = v.dataset_of(datasets, case)
        label = ds.label(case)
        result['structural_labels'][case] = {'checks': label['checks'], 'issues': label['issues'],
                                            'raw': ds.case_rows(case)}
print(json.dumps(result, indent=2))
