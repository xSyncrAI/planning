"""Render backlog story data from JSON; preserve manually authored milestone guidance.

Run from any directory: python3 scripts/render_backlog.py [--check]
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKLOG = ROOT / 'docs/delivery/xSyncrAI-MVP1-Backlog.md'


def table(headers, rows):
    def row(values):
        return '| ' + ' | '.join(str(v).replace('|', '\\|').replace('\n', ' ') for v in values) + ' |'
    return '\n'.join([row(headers), row(['---'] * len(headers))] + [row(values) for values in rows])


def render():
    data = json.loads((BACKLOG.with_suffix('.json')).read_text())
    stories = data['stories']
    ids = [s['id'] for s in stories]
    if len(ids) != len(set(ids)):
        raise ValueError('Duplicate story IDs')
    for story in stories:
        if any(dep not in ids for dep in story['depends_on']):
            raise ValueError('Unknown dependency: ' + story['id'])
    text = BACKLOG.read_text()
    start = text.index('Current progress:')
    end = text.index('\n## Tracking conventions', start)
    done = [s['id'] for s in stories if s['status'] == 'Done']
    progress = 'Current progress: **' + str(len(done)) + ' of ' + str(len(stories)) + ' stories Done**. See the [task index](../../tasks/README.md) for completion evidence. The task-tracking PowerPoint is an earlier planning snapshot; regenerate it separately when needed.\n'
    text = text[:start] + progress + text[end:]
    reference = data['experience_reference']
    reference_section = (
        '## Expected product experience\n\n'
        f"Use the [interactive mock]({reference['mock_path']}) and its "
        f"[walkthrough]({reference['walkthrough_path']}) when planning and reviewing delivery.\n\n"
        + '\n\n'.join(reference[key] for key in (
            'authority', 'story_grooming', 'conflict_resolution', 'implementation_boundary'
        )) + '\n\n'
    )
    reference_start = text.find('## Expected product experience')
    reference_end = text.index('## Scope totals')
    if reference_start == -1:
        reference_start = reference_end
    text = text[:reference_start] + reference_section + text[reference_end:]
    start = text.index('## Scope totals')
    end = text.index('## Phase 1 —', start)
    groups = [(phase, [s for s in stories if s['phase'] == phase]) for phase in ['Phase 1', 'Phase 2', 'Phase 3', 'After core']]
    groups += [('Total core', [s for s in stories if s['scope'] == 'Core']), ('Total including stretch', stories)]
    text = text[:start] + '## Scope totals\n\n' + table(['Delivery group', 'Items', 'Done'], [(label, len(items), sum(s['status'] == 'Done' for s in items)) for label, items in groups]) + '\n\n' + text[end:]
    start = text.index('## Story index')
    end = text.index('## Common definition of done', start)
    index = table(['ID', 'Summary', 'Epic', 'Phase', 'Type', 'Priority', 'Demo focus', 'Labels', 'Scope', 'Status'], [[s[k] for k in ['id', 'summary', 'epic', 'phase', 'type', 'priority']] + [f"{s['demo_focus']} #{s['demo_order']}" if s.get('demo_focus') else '—'] + [', '.join(s.get('labels', [])) or '—'] + [s['scope'], s['status']] for s in stories])
    details = []
    for s in stories:
        demo_note = f"\n\n**Demo focus:** {s['demo_focus']} · suggested order #{s['demo_order']}." if s.get('demo_focus') else ''
        label_note = '\n\n**Labels:** ' + ', '.join(s['labels']) + '.' if s.get('labels') else ''
        details.append('### {id} — {summary}\n\n{type} · {phase} · {scope} · {priority} · {status}\n\n**Acceptance:** {acceptance_criteria}\n\n**Depends on:** {dependencies}\n\n**Owner:** {assignee}. **Estimate:** {estimate}.'.format(**s, dependencies=', '.join(s['depends_on']) or 'None') + demo_note + label_note)
    return text[:start] + '## Story index\n\n' + index + '\n\n## Story acceptance and dependencies\n\n' + '\n\n'.join(details) + '\n\n' + text[end:]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Fail when Markdown differs from JSON')
    args = parser.parse_args()
    result = render()
    if args.check:
        if result != BACKLOG.read_text():
            raise SystemExit('Backlog Markdown is stale; run python3 scripts/render_backlog.py')
        print('Backlog Markdown matches JSON.')
    else:
        BACKLOG.write_text(result)
        print('Rendered backlog Markdown from JSON.')
