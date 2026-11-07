"""Read-only closure preservation/delivery checks; print JSON for retention."""
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path
sys.dont_write_bytecode = True
ROOT = Path.cwd()
PACK = ROOT / 'tasks/evidence/xSyncrAI-048'
EVIDENCE = PACK / 'closure-evidence'
before = json.loads((EVIDENCE / 'reviewed-files.json').read_text())
unchanged = {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() == h for p,h in before['sha256'].items()}
assert all(unchanged.values())
spec = importlib.util.spec_from_file_location('closure_final_validator', PACK / 'validate_preparation.py')
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)
checks = v.Checks()
links = v.check_links(checks)
assert not checks.failures
report = PACK / 'independent-closure-addendum.md'
new_links = 0
for link in re.findall(r'\]\(([^)\s]+)\)', report.read_text()):
    target, _, anchor = link.partition('#')
    p = (report.parent / target).resolve()
    assert p.exists(), link
    if anchor:
        headings = re.findall(r'^#+ (.+)$', p.read_text(), re.MULTILINE)
        assert anchor in {v.slug(h) for h in headings}, link
    new_links += 1
text_files = [report] + [p for p in EVIDENCE.iterdir() if p.suffix in ('.py','.json') and p.name != 'preservation-check.json']
whitespace = {str(p.relative_to(ROOT)): all(line == line.rstrip() for line in p.read_text().splitlines()) for p in text_files}
assert all(whitespace.values())
backlog = json.loads(v.BACKLOG.read_text())['stories']
stories = {s['id']:s for s in backlog}
assert stories['xSyncrAI-048']['status'] == 'To Do'
assert 'xSyncrAI-047' in stories['xSyncrAI-048']['depends_on']
assert stories['xSyncrAI-047']['status'] != 'Done'
commands = {}
for name, args in [('backlog', ['python3','scripts/render_backlog.py','--check']),
                   ('whitespace', ['git','diff','--check']),
                   ('staged', ['git','diff','--cached']),
                   ('tracked_names', ['git','diff','--name-only','HEAD'])]:
    run = subprocess.run(args, text=True, capture_output=True, check=True)
    commands[name] = run.stdout
assert commands['staged'] == ''
assert commands['tracked_names'] == 'tasks/README.md\n'
original = (PACK / 'independent-review.md').read_text()
appendix = re.search(r'## Appendix A.*?```python\n(.*?)```', original, re.DOTALL).group(1)
appendix_hash = hashlib.sha256(appendix.encode()).hexdigest()
assert appendix_hash == '3f9f10d06d90f3e6854cf48f83acb9957a04e6ce0810fcdbe6e4a1927215161c'
print(json.dumps({'candidate_and_original_evidence_unchanged':unchanged,
                  'original_appendix_sha256':appendix_hash,
                  'candidate_links_checked':links, 'addendum_links_checked':new_links,
                  'candidate_link_failures': checks.failures, 'new_evidence_whitespace':whitespace,
                  'commands': commands,
                  'story_status':{k:stories[k]['status'] for k in ['xSyncrAI-047','xSyncrAI-048']},
                  'evidence_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
                                     for p in [report]+sorted(EVIDENCE.iterdir()) if p.is_file() and p.name != 'preservation-check.json'}},indent=2))
