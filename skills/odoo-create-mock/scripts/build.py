#!/usr/bin/env python3
"""Check mock.json, write criteria.md and build the live copy: build.py mocks/<slug>

`--check` stops after the checks and criteria.md, so it runs before anything is exported.
The customer and developer copies are made by record.py. Standard library only.
"""
import base64
import json
import os
import re
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, '..', 'assets')
CSP = ("default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval'; style-src 'unsafe-inline'; img-src data: blob:; "
       "font-src data:; connect-src 'none'; form-action 'none'")
RECORDED_CSP = CSP.replace(" 'unsafe-eval'", '')
AREAS = ('reuse', 'rule', 'triggers', 'data', 'screens', 'access', 'undo', 'company', 'volume', 'existing', 'connections', 'unchanged')
TOO_BIG = 5e6   # bytes: a customer copy above this becomes a folder, one file per step
SEARCH = 'Interactive mock of an Odoo solution: a first page with the workflow and the acceptance criteria, then recorded Odoo screens to click through.'


def read(*parts):
    with open(os.path.join(*parts), encoding='utf-8') as handle:
        return handle.read()


def write(path, content):
    with open(path, 'w', encoding='utf-8') as handle:
        handle.write(content)


def data_uri(name, mime):
    with open(os.path.join(ASSETS, name), 'rb') as handle:
        return 'data:%s;base64,%s' % (mime, base64.b64encode(handle.read()).decode())


def script(content):
    return '<script>%s</script>' % re.sub(r'</(script)', r'<\\/\1', content, flags=re.I).replace('<!--', '<\\!--')


def as_js(value):
    return json.dumps(value, ensure_ascii=False).replace('<', '\\u003c').replace('\u2028', '\\u2028').replace('\u2029', '\\u2029')


def check(mock):
    errors = ['"%s" is missing' % k for k in ('title', 'summary', 'type', 'version', 'apps', 'actions', 'steps', 'criteria') if not mock.get(k)]
    if errors:
        return errors
    if mock['type'] not in ('simple', 'standard'):
        errors.append('"type" is simple or standard')
    if mock['type'] == 'standard' and not mock.get('technical'):
        errors.append('a standard mock needs the "technical" part')
    decisions = mock.get('decisions', [])
    if mock['type'] == 'standard':
        missing = [a for a in AREAS if a not in {d.get('area') for d in decisions}]
        if missing:
            errors.append('not discussed yet: %s. Ask about them, or record a "skip" the consultant agreed to (reference/questions.md)' % ', '.join(missing))
    errors += ['decision %s: needs question and answer, skip, or open' % n for n, d in enumerate(decisions, 1)
               if not (d.get('question') and d.get('answer') or d.get('skip') or d.get('open'))]
    known, shown = [c['id'] for c in mock['criteria']], set()
    errors += ['criterion %s is there twice' % i for i in set(known) if known.count(i) > 1]
    for number, step in enumerate(mock['steps'], 1):
        shown |= set(step.get('criteria', []))
        errors += ['step %s: no action "%s"' % (number, step.get('action'))] if step.get('action') not in mock['actions'] else []
        errors += ['step %s: no criterion %s' % (number, c) for c in step.get('criteria', []) if c not in known]
        errors += ['step %s: "%s" is missing' % (number, k) for k in ('title', 'text') if not step.get(k)]
    for criterion in mock['criteria']:
        errors += ['%s: "%s" is missing' % (criterion['id'], k) for k in ('given', 'when', 'then') if not criterion.get(k)]
        if criterion['id'] not in shown and not criterion.get('no_screen'):
            errors.append('%s is not shown by any step; add it to one, or say why in "no_screen"' % criterion['id'])
        if mock['type'] == 'standard' and criterion.get('check') not in ('auto', 'flow', 'manual'):
            errors.append('%s: "check" is auto, flow or manual' % criterion['id'])
    if not mock.get('approved'):
        errors.append('"approved" is empty: the consultant has not approved the criteria yet')
    for field in mock.get('fields', []):
        if not field['name'].startswith('x_'):
            errors.append('field %s: use an x_ name here, the final name goes in technical.fields' % field['name'])
    return errors


def criteria_md(mock):
    def cell(value):
        return str(value or '').replace('|', '\\|').replace('\n', '<br>')
    steps = {c: i for i, s in enumerate(mock['steps'], 1) for c in s.get('criteria', [])}
    out = ['# Acceptance — %s (Odoo %s, %s)' % (mock['title'], mock['version'], mock.get('kind', 'customer module')),
           'Requirement: %s' % mock['summary'], 'Expected solution: %s' % mock.get('solution', 'see the mock'),
           'Out of scope: %s' % ('; '.join(mock.get('out_of_scope', [])) or 'nothing noted'),
           'Revision: %s (approved: %s)' % (mock.get('revision', 1), mock.get('approved') or 'no'), '', '## Checklist',
           '| ID | Given | When | Then | Must not | Check | Step | Status |', '|----|-------|------|------|----------|-------|------|--------|']
    out += ['| ' + ' | '.join([c['id'], cell(c['given']), cell(c['when']), cell(c['then']), cell(c.get('must_not')), c.get('check', ''),
                               str(steps.get(c['id'], c.get('no_screen', ''))), 'pending']) + ' |' for c in mock['criteria']]
    out += ['', '## Not applicable'] + ['- %s' % n for n in mock.get('not_applicable', [])]
    settled = [d for d in mock.get('decisions', []) if d.get('answer')]
    if settled:
        out += ['', '## Decisions'] + ['- %s: %s → %s' % (d['area'], d['question'], d['answer']) for d in settled]
    out += ['- %s: not applicable, %s' % (d['area'], d['skip']) for d in mock.get('decisions', []) if d.get('skip')]
    still_open = ['- %s: %s' % (d['area'], d['open']) for d in mock.get('decisions', []) if d.get('open')]
    if still_open:
        out += ['', '## Open questions: settle before building'] + still_open
    for title, items in (mock.get('technical') or {}).items():
        out += ['', '## Technical: %s' % title.replace('_', ' ')]
        out += ['- %s' % (i if isinstance(i, str) else ', '.join('%s: %s' % kv for kv in i.items())) for i in items]
    return '\n'.join(out + ['', '## Revisions', *('- %s' % r for r in mock.get('revisions', [])), '', '## Results', ''])


def additions(mock):
    names = [f['name'] for f in mock.get('fields', [])] + mock.get('highlight_fields', [])
    css = [s for n in names for s in ('.o_field_widget[name="%s"]' % n, 'th[data-name="%s"]' % n)]
    return css + ['button[name="%s"]' % b for b in mock.get('highlight_buttons', [])]


def page_data(mock, internal):
    """What the page shows. The customer copy never receives the technical parts, rather than hiding them."""
    def keep(item):
        return internal or not item.get('technical')
    criteria = [dict(c) for c in mock['criteria'] if keep(c)]
    if not internal:
        criteria = [{k: v for k, v in c.items() if k in ('id', 'given', 'when', 'then', 'must_not', 'no_screen')} for c in criteria]
    ids = {c['id'] for c in criteria}
    steps = [{'title': s['title'], 'text': s['text'], 'criteria': [c for c in s.get('criteria', []) if c in ids], 'do': s.get('do', []),
              'notes': [{'at': n['at'], 'text': n['text']} for n in s.get('notes', []) if keep(n)]} for s in mock['steps']]
    if internal:
        for step, source in zip(steps, mock['steps']):
            step.update({k: source[k] for k in ('action', 'record', 'new', 'view', 'data', 'context') if k in source})
    return {'stamp': int(time.time()), 'title': mock['title'], 'summary': mock['summary'], 'version': mock['version'], 'internal': internal, 'steps': steps,
            'criteria': criteria, 'out_of_scope': mock.get('out_of_scope', []), 'additions': additions(mock),
            'technical': mock.get('technical') if internal else None, 'decisions': mock.get('decisions') if internal else None, 'css': read(HERE, 'shell.css'),
            'icon': data_uri('odoo-icon.svg', 'image/svg+xml'), 'logo': data_uri('odoo-logo.png', 'image/png')}


def pattern(name):
    return re.compile(r'(?<![\w-])%s(?![\w-])' % re.escape(name))


def scrub(value, private, stand_in):
    if isinstance(value, str):
        for name in private:
            value = pattern(name).sub(stand_in, value)
        return value
    if isinstance(value, list):
        return [scrub(v, private, stand_in) for v in value]
    return {k: scrub(v, private, stand_in) for k, v in value.items()} if isinstance(value, dict) else value


def leaks(value, private, written=False):
    """Real names found in any text of `value`. A plain lowercase word (a login such as "light") also occurs in Odoo's own
    markup, so it only counts in what was written for the mock (`written`)."""
    content = json.dumps(value, ensure_ascii=False)
    return [n for n in private if (written or not re.fullmatch(r'[a-z]+', n)) and pattern(json.dumps(n, ensure_ascii=False)[1:-1]).search(content)]


def html(title, css, scripts, csp=CSP, internal=False, recorded=False):
    policy = '<meta http-equiv="Content-Security-Policy" content="%s">' % csp
    if recorded:   # only as a file: a published page has its own policy, and comments have to get through
        policy = '<script>if (location.protocol === "file:") { document.write(%s); }</script>' % as_js(policy)
    style = '<link rel="stylesheet" href="files/odoo.css">' if css is None else '<style>%s</style>' % re.sub(r'</(style)', r'<\\/\1', css, flags=re.I)
    return ('<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><title>%s</title><meta name="claude:search" content="%s">'
            '<meta name="generator" content="odoo-create-mock %s">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">%s'
            '%s</head><body class="o_web_client">%s</body></html>') % (
        title.replace('&', '&amp;').replace('<', '&lt;'), SEARCH, 'developer' if internal else 'customer',
        policy, style, '\n'.join(scripts))


def agreement(mock):
    """Everything a developer's agent needs, as plain text at the top of the first page."""
    out = [criteria_md(mock).split('\n## Revisions')[0], '\n## Steps shown in the mock']
    for number, step in enumerate(mock['steps'], 1):
        out.append('%s. %s: %s [%s]' % (number, step['title'], step['text'], ', '.join(step.get('criteria', []))))
        out += ['   - %s' % ' '.join(str(a[k]) for k in ('click', 'fill', 'pick', 'value', 'then') if a.get(k)) for a in step.get('do', [])]
        out += ['   - note at %s: %s' % (n['at'], n['text']) for n in step.get('notes', [])]
    out += ['\n## Revisions'] + ['- %s' % r for r in mock.get('revisions', [])]
    out += ['\n## Files', '- `files/mock.json`: the exact fields, views, sample records and rules behind the screens. Its `x_` names are placeholders; '
            'the final names are above.', '- The other files are the recorded screens and Odoo styles. They hold nothing to build from.']
    return '\n'.join(out)


def write_folder(folder, mock, page, frames, css, internal):
    """A small first page and the heavy parts beside it, one file per step. Returns the size of the first page."""
    shutil.rmtree(folder, ignore_errors=True)
    files = os.path.join(folder, 'files')
    os.makedirs(files)
    write(os.path.join(files, 'odoo.css'), css)
    write(os.path.join(files, 'page.js'), 'window.MOCK_PAGE=%s;window.MOCK_FRAMES=[];' % as_js(page))
    for number, taken in enumerate(frames, 1):
        write(os.path.join(files, 'step-%02d.js' % number), 'window.MOCK_FRAMES[%d]=%s;' % (number - 1, as_js(taken)))
    write(os.path.join(files, 'shell.js'), read(HERE, 'shell.js'))
    write(os.path.join(files, 'review.js'), read(HERE, 'review.js'))
    scripts = ['page.js'] + ['step-%02d.js' % n for n in range(1, len(frames) + 1)] + ['shell.js', 'review.js']
    text = ''
    if internal:
        write(os.path.join(files, 'mock.json'), json.dumps(mock, ensure_ascii=False, indent=1))
        text = '<script type="text/markdown" id="agreement">\n%s\n</script>\n' % agreement(mock).replace('<', '&lt;')
    csp = RECORDED_CSP.replace("script-src", "script-src 'self' file:").replace("style-src", "style-src 'self' file:")
    index = os.path.join(folder, 'index.html')
    write(index, html(mock['title'], None, [text] + ['<script src="files/%s"></script>' % s for s in scripts], csp, internal, True))
    return os.path.getsize(index)


def names(folder):
    slug = os.path.basename(os.path.abspath(folder))
    return [os.path.join(folder, '%s - %s' % (slug, kind)) for kind in ('live.html', 'customer', 'developer')]


def main(folder, only_check):
    mock = json.loads(read(folder, 'mock.json'))
    errors = check(mock)
    if errors:
        sys.exit('NOT READY\n- ' + '\n- '.join(errors))
    write(os.path.join(folder, 'criteria.md'), criteria_md(mock))
    write(os.path.join(folder, '.gitignore'), '_work/\n*.html\n*.zip\n* - customer/\n* - developer/\n')
    if only_check:
        return print('OK: criteria.md written, ready to export')
    work = os.path.join(folder, '_work')
    if not os.path.exists(os.path.join(work, 'data.json')):
        sys.exit('Nothing exported yet: run export.py in the Odoo shell first and look for MOCK-OK')
    data, private = json.loads(read(work, 'data.json')), json.loads(read(work, 'private.json'))
    if int(str(mock['version']).split('.')[0]) != data['major']:
        sys.exit('mock.json says Odoo %s but this database runs %s' % (mock['version'], data['major']))
    data['session'] = scrub(data['session'], private, 'Example')
    page = page_data(mock, True)
    found = leaks(data, private) + leaks(mock, private, written=True)
    if found:
        sys.exit('STOPPED: real names from this database would end up in the file: %s\n'
                 'Use invented names in mock.json. If one is in a view, tell the consultant.' % ', '.join(sorted(set(found))[:10]))
    out = names(folder)[0]
    write(out, html(mock['title'], read(work, 'app.css'), [
        script('window.MOCK=%s;window.MOCK_ODOO=%s;window.MOCK_PAGE=%s;' % (as_js(mock), as_js(data), as_js(page))),
        script(read(HERE, 'client.js')), script(read(work, 'app.js')), script(read(HERE, 'client_service.js')), script(read(HERE, 'shell.js'))]))
    print('OK: %s (%.1f MB). Next: record.py' % (out, os.path.getsize(out) / 1e6))


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if a != '--check']
    if len(args) != 1:
        sys.exit(__doc__)
    main(args[0], '--check' in sys.argv)
