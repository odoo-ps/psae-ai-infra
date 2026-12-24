#!/usr/bin/env python3
"""Check mock.json, write criteria.md and build the page that record.py plays: build.py mocks/<slug>

`--check` stops after the checks and criteria.md, so it runs before anything is exported.
The customer and developer copies are made by record.py. Standard library only.
"""
import base64
import hashlib
import html as markup
import json
import os
import re
import shutil
import sys
import time
import xml.etree.ElementTree as ElementTree

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, '..', 'assets')
# SCRIPTS becomes the fingerprint of each script we put in the page: a script or handler that came from elsewhere does not run
CSP = ("default-src 'none'; script-src SCRIPTS 'unsafe-eval'; style-src 'unsafe-inline'; img-src data: blob:; "
       "font-src data:; connect-src 'none'; form-action 'none'; base-uri 'none'")   # Odoo compiles its own templates: unsafe-eval, only in the page that record.py plays
RECORDED_CSP = CSP.replace(" 'unsafe-eval'", '')
# what each department may make in Studio
STUDIO = {'QS': ('approval', 'automation', 'field', 'view', 'model', 'report'), 'MMC': ('approval', 'automation')}
# what an automation rule can run: the first and the last version that has it, by its name in Odoo. "Execute Code" has this name in all of them
ACTIONS = {
    'Update Record': (17, 20), 'Create Record': (17, 20), 'Duplicate Record': (19, 20), 'Execute Code': (17, 20), 'Send Webhook Notification': (17, 20),
    'Create Activity': (17, 20), 'Send Email': (17, 19), 'Send Message': (20, 20), 'Log Note': (20, 20), 'Add Followers': (17, 20), 'Remove Followers': (17, 20), 'Send SMS': (17, 20),
    'Send WhatsApp': (18, 20), 'AI': (19, 20), 'New Journal Entry': (19, 20), 'Request Signature': (20, 20)}
COMBINED = ('execute existing actions', 'multi actions')   # up to 18, from 19
AREAS = ('reuse', 'rule', 'triggers', 'data', 'screens', 'access', 'undo', 'company', 'volume', 'existing', 'connections', 'unchanged')
GUIDE = ('case', 'ending', 'who', 'about', 'why')   # of a step: only in the panel beside the screen, never on it
TOO_BIG = 5e6   # bytes: a customer copy above this becomes a folder, one file per step
SEARCH = 'Interactive mock of an Odoo solution: a first page with the business need, the solution, the workflow and the acceptance criteria, then recorded Odoo screens to click through.'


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
    content = content.replace('\r\n', '\n').replace('\r', '\n')   # as the browser reads it, for the fingerprint
    return '<script>%s</script>' % re.sub(r'</(script)', r'<\\/\1', content, flags=re.I).replace('<!--', '<\\!--')


def as_js(value):
    return json.dumps(value, ensure_ascii=False).replace('<', '\\u003c').replace('\u2028', '\\u2028').replace('\u2029', '\\u2029')


# Odoo turns a view into JavaScript, so what a mock brings in is held to a list of what is known to be safe; anything else is refused
VIEW_TAGS = {'script', 'iframe', 'frame', 'object', 'embed', 'link', 'style', 'meta', 'base', 'animate', 'set', 'foreignobject'}
TEXT = {'string', 'help', 'placeholder', 'title', 'confirm', 'confirm-title', 'confirm-label', 'cancel-label', 'aria-label', 'alt', 'sum', 'avg', 'data-tooltip', 'href', 'text', 'bg_color'}
PYTHON = {'invisible', 'readonly', 'required', 'column_invisible', 'domain', 'filter_domain', 'context', 'options', 'digits', 'colors', 'attrs', 'states', 'expr', 'default_order'}
PLAIN = re.compile(r'[\w\s.,:;/%#@-]*')   # every other attribute: no quotes, brackets, = or +
TEMPLATE = {'t-if', 't-elif', 't-else', 't-esc', 't-out', 't-value', 't-foreach', 't-key'}
TEMPLATE_NAMES = {'t-name', 't-as', 't-set', 't-call'}
NOT_PLAIN = re.compile(r'[`\[\]\\;]|=>|(?<![=!<>])=(?!=)|\+\+|--|__|\)\s*\(|\?\.\s*\(|\b(constructor|prototype|window|document|globalThis|self|top|parent|location|function|new|eval|'
                       r'import|Function|Object|Array|RegExp|Reflect|Promise|console|debugger|return|void|apply|bind|call|ownerDocument|defaultView)\b')
CALLS = {'includes', 'indexOf', 'startsWith', 'endsWith', 'toFixed', 'toString', 'toLowerCase', 'toUpperCase', 'trim', 'slice', 'round', 'floor', 'ceil', 'abs', 'min', 'max',
         'and', 'or', 'not', 'in', 'if', 'else', 'kanban_image', 'kanban_color', 'kanban_getcolor'}
VIEW_ANSWER = re.compile(r'^(get_views?|load_views|fields_view_get|render.*|.*arch.*)$', re.I)   # a fixed answer may not bring in a view of its own


def breaks_out(node):
    """Odoo pastes parts of a view into the JavaScript it makes: these characters would end the text there."""
    found = [(k, v) for k, v in node.items() if re.search(r'[`\\]|\$\{', k + v)
             or k in ('class', 'widget', 'name', 'id') and re.search(r'[\'"]', v) and not re.search(r'#\{|\{\{', v)]
    return found + [('text', t) for t in (node.text, node.tail) if t and re.search(r'[`\\]|\$\{', t)]


def one_line(value):
    """Text of a mock may come from somebody else: on one line it cannot pass for output of these scripts."""
    return re.sub(r'[\x00-\x1f\x7f-\x9f\u200b-\u200f\u2028-\u202e]+', ' ', str(value))[:400]


def plain_expression(value):
    return not NOT_PLAIN.search(value) and all(word in CALLS for word in re.findall(r'([\w$]+)\s*\(', value))


def safe_value(name, value):
    """Can this attribute hold this value without becoming a script?"""
    if name.startswith('t-attf-'):
        parts = r'\{\{([^{}]*)\}\}|#\{([^{}]*)\}'
        return bool(PLAIN.fullmatch(re.sub(parts, '', value))) and all(plain_expression(a or b) for a, b in re.findall(parts, value))
    if name in TEMPLATE or name.startswith('t-att-'):
        return plain_expression(value)
    if name in TEXT or name in PYTHON or name.startswith('decoration-'):
        return not re.search(r'[`\\]|\$\{', value) and not (name == 'href' and not re.match(r'(https?:|mailto:|tel:|/|#|$)', value))
    value = re.sub(r'%\(([\w.]+)\)d', r'\1', value) if name == 'name' else value   # %(module.action)d
    return bool(PLAIN.fullmatch(value)) and not re.match(r'\s*(javascript|data|vbscript)\s*:', value, re.I)


def view_errors(number, arch):
    if '<!' in arch.replace('<!--', '') or '<?' in arch:
        return ['view %s: no DOCTYPE, ENTITY, CDATA or <?' % number]
    try:
        nodes = list(ElementTree.fromstring(arch).iter())
    except ElementTree.ParseError as error:
        return ['view %s: %s' % (number, error)]
    errors = []
    for node in nodes:
        if not re.fullmatch(r'[a-z][a-z0-9_-]*', node.tag) or node.tag in VIEW_TAGS:   # a capital letter would make it a component
            errors.append('view %s: <%s> is not allowed' % (number, node.tag))
        errors += ['view %s: the text "%s" holds ` or \\ or ${' % (number, t[:40]) for k, t in breaks_out(node) if k == 'text']
        values = list(node.items())
        if node.tag == 'attribute':   # <attribute name="x">value</attribute> of an inherited view
            target, pieces = node.get('name') or '', [node.get(k) for k in ('add', 'remove', 'separator') if node.get(k)]
            if target.startswith('t-') and pieces:
                errors.append('view %s: %s is changed as a whole, without add, remove or separator' % (number, target))
            values = [(k, v) for k, v in values if k not in ('add', 'remove', 'separator')] + [(target, v) for v in [node.text or '', *pieces]]
        for name, value in values:
            known = name in TEMPLATE or name in TEMPLATE_NAMES or name.startswith(('t-att-', 't-attf-')) and not re.match(r't-attf?-(on|srcdoc|src|href|t-|block-)', name)
            if not re.fullmatch(r'[a-z][a-z0-9_-]*', name) or name.startswith('t-') and not known or name.startswith('block-') or name == 'srcdoc' \
                    or name.startswith('on') and name != 'on_change':
                errors.append('view %s: the attribute %s is not allowed' % (number, name[:40]))
            elif not safe_value(name, value):
                errors.append('view %s: %s="%s" is not plain enough, it could run as a script' % (number, name, value[:60]))
    return errors


def department_errors(mock):
    """What the department may use, and what a solution without a module does not need."""
    may, technical, module = STUDIO.get(mock.get('department')), mock.get('technical') or {}, mock.get('kind') != 'no module'
    if not may:
        return ['"department" is QS or MMC: ask "Pick Your Department" (SKILL.md section 0)']
    errors = []
    for number, part in enumerate(technical.get('studio', []), 1):
        if not isinstance(part, dict) or not part.get('what') or part.get('type') not in STUDIO['QS']:
            errors.append('technical.studio %s: needs "what", and "type": %s' % (number, ', '.join(may)))
        elif part['type'] not in may:
            errors.append('technical.studio %s: MMC may use only approval rules and automation rules of Studio, not a %s. Put it in a module' % (number, part['type']))
        elif part['type'] == 'automation':
            actions = part.get('actions')
            if not isinstance(actions, list) or not actions:
                errors.append('technical.studio %s: "actions" is the list of what this automation rule runs, such as ["Update Record"]' % number)
                continue
            major, versions = int(str(mock['version']).split('.')[0]), {k.lower(): v for k, v in ACTIONS.items()}
            for action in map(str, actions):
                name = re.sub(r'\s*\(.*', '', action).strip().lower()   # "Update Record (Compute)"
                first, last = versions.get(name, (major, major))   # not in the list: an app may add its own
                if name in COMBINED:
                    errors.append('technical.studio %s: name the actions that "%s" runs, not the combination' % (number, one_line(action)))
                elif mock['department'] == 'MMC' and re.search(r'\bcode\b|python', action, re.I):
                    errors.append('technical.studio %s: MMC may not use Execute Code in an automation rule. Put it in a module' % number)
                elif not first <= major <= last:
                    errors.append('technical.studio %s: Odoo %s has no action "%s" for automation rules' % (number, mock['version'], one_line(action)))
    if module and mock['department'] == 'QS' and not technical.get('why_module'):
        errors.append('QS may use all of Studio: say in technical.why_module what Studio cannot do here, or make it "kind": "no module"')
    if not module:
        errors += ['technical.%s: "kind" is "no module", so nothing goes in code. Move it to technical.studio' % k for k in ('fields', 'models', 'logic') if technical.get(k)]
        if mock['department'] == 'MMC' and (mock.get('fields') or mock.get('models')):
            errors.append('MMC adds fields and models in a module, not in Studio: "kind" cannot be "no module"')
    return errors


def wording(criterion):
    """What a reader sees of a criterion. An older mock has given, when, then and must_not instead."""
    def sentence(text):
        text = str(text or '').strip()
        return text and text[0].upper() + text[1:].rstrip('.') + '.'
    if any(criterion.get(k) for k in ('in_case', 'should')):
        return {k: criterion.get(k) or '' for k in ('in_case', 'should', 'should_not')}
    before = [str(criterion.get(k) or '').strip().rstrip('.') for k in ('given', 'when')]
    return {'in_case': sentence('Given %s, when %s' % tuple(before)) if all(before) else '', 'should': sentence(criterion.get('then')), 'should_not': sentence(criterion.get('must_not'))}


def check(mock):
    errors = ['"%s" is missing' % k for k in ('title', 'summary', 'solution', 'version', 'apps', 'actions', 'steps', 'criteria') if not mock.get(k)]
    if errors:
        return errors
    if not mock.get('technical'):
        errors.append('the "technical" part is missing')
    errors += department_errors(mock)
    decisions = mock.get('decisions', [])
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
        errors += ['%s: "%s" is missing' % (criterion['id'], k) for k in ('in_case', 'should') if not wording(criterion)[k]]
        if not re.fullmatch(r'AC-\d{2,3}', criterion['id']):
            errors.append('criterion %s: number them AC-01, AC-02 and so on, also in the steps' % one_line(criterion['id']))
        if criterion['id'] not in shown and not criterion.get('no_screen'):
            errors.append('%s is not shown by any step; add it to one, or say why in "no_screen"' % criterion['id'])
        checks = ('flow', 'manual') if mock.get('kind') == 'no module' else ('auto', 'flow', 'manual')
        if criterion.get('check') not in checks:
            errors.append('%s: "check" is %s' % (criterion['id'], ' or '.join(checks)))
    if not mock.get('approved'):
        errors.append('"approved" is empty: the consultant has not approved the criteria yet')
    review = mock.get('design_review')
    if not isinstance(review, dict) or not all(str(review.get(k) or '').strip() for k in ('date', 'verdict')):
        errors.append('"design_review" is missing: have the solution reviewed first (SKILL.md section 3, reference/design_reviewer.md)')
    errors += ['model %s: say in "instead_of" which standard document comes closest and why it is not enough, or use that one (reference/standard_first.md)' % one_line(m.get('model'))
               for m in mock.get('models', []) if not str(m.get('instead_of') or '').strip()]
    for field in mock.get('fields', []):
        if not re.fullmatch(r'x_[a-z0-9_]+', field['name']):
            errors.append('field %s: use an x_ name here, the final name goes in technical.fields' % field['name'])
    if mock.get('currency') and not re.fullmatch(r'[A-Z]{3}', str(mock['currency'])):
        errors.append('"currency" is a code of three capitals, such as AED')
    errors += ['modules: %s is not a module name' % ascii(m)[:60] for m in mock.get('modules', []) if not re.fullmatch(r'[a-z0-9_]+', str(m))]
    errors += ['answers: %s may not be answered here, views come from the database' % ascii(k)[:80] for k in mock.get('answers', {}) if VIEW_ANSWER.search(str(k).rsplit('.', 1)[-1])]
    for number, view in enumerate(mock.get('views', []), 1):
        errors += view_errors(number, view.get('arch', ''))
    return errors


def check_first(mock):
    """What would only show up after an export or a recording. Hints: the database may already have what is missing here."""
    hints, rules = [], {(b.get('model'), b.get('method')) for b in mock.get('buttons', [])}
    methods = {method for _model, method in rules}
    for number, view in enumerate(mock.get('views', []), 1):
        for node in ElementTree.fromstring(view['arch']).iter('button'):
            if node.get('type') == 'object' and node.get('name') and node.get('name') not in methods:
                hints.append('view %s: the button %s has no rule in "buttons"' % (number, node.get('name')))
    written = json.dumps([mock.get('records', {}), mock.get('buttons', [])], ensure_ascii=False)
    hints += ['step %s: no record "%s" in "records"' % (n, s['record']) for n, s in enumerate(mock['steps'], 1)
              if isinstance(s.get('record'), str) and json.dumps(s['record'], ensure_ascii=False) not in written]
    for number, step in enumerate(mock['steps'], 1):
        missing = [k for k in ('case', 'who', 'why') if not step.get(k)]
        hints += ['step %s: no %s, so the panel beside the screen cannot say it' % (number, ', '.join(missing))] if missing else []
    order = [s.get('case') for s in mock['steps']]
    hints += ['case "%s": its steps are not next to each other, so it shows up more than once' % c for c in dict.fromkeys(filter(None, order))
              if len(order) - order[::-1].index(c) - order.index(c) != order.count(c)]
    if 'purchase.menu_purchase_root' in mock['apps'] and 'purchase.order.retrieve_dashboard' not in mock.get('answers', {}):
        hints.append('the purchase list asks for its dashboard: put purchase.order.retrieve_dashboard in "answers" (reference/mock_json.md), if a step opens that list')
    return hints


def criteria_md(mock):
    def cell(value):
        return str(value or '').replace('|', '\\|').replace('\n', '<br>')
    steps = {c: i for i, s in enumerate(mock['steps'], 1) for c in s.get('criteria', [])}
    out = ['# Acceptance — %s (Odoo %s, %s)' % (mock['title'], mock['version'], mock.get('kind', 'customer module')),
           'Department: %s, %s' % (mock['department'], 'may use all of Studio' if mock['department'] == 'QS' else 'may use only approval rules and automation rules of Studio, without Execute Code'),
           'Requirement: %s' % mock['summary'], 'Expected solution: %s' % mock.get('solution', 'see the mock'),
           'Out of scope: %s' % ('; '.join(mock.get('out_of_scope', [])) or 'nothing noted'),
           'Revision: %s (approved: %s)' % (mock.get('revision', 1), mock.get('approved') or 'no'), '', '## Checklist',
           '| ID | In this case | What should happen | What should not happen | Check | Step | Status |', '|----|----|----|----|-------|------|--------|']
    out += ['| ' + ' | '.join([c['id'], *map(cell, wording(c).values()), c.get('check', ''),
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
    """What is outlined. One frame for a table that is new as a whole, the header of a new column in a table that exists, never something in every row."""
    new = {m['model'] for m in mock.get('models', [])}
    known = {f['name'] for f in mock.get('fields', []) if f['model'] not in new} | set(mock.get('highlight_fields', []))
    names = sorted({f['name'] for f in mock.get('fields', [])} | known)
    tables = ['.o_field_widget[name="%s"] .o_list_table' % n for n in sorted(known)]
    tables += ['.o_list_table:has(th[data-name="%s"])' % n for n in names if n not in known]   # a name that only a new model has
    return {'single': ['.o_field_widget[name="%s"]:not(td *):not(:has(.o_list_table))' % n for n in names] + ['button[name="%s"]:not(td *)' % b for b in mock.get('highlight_buttons', [])],
            'columns': ['th[data-name="%s"]' % n for n in sorted(known)], 'tables': tables}


def page_data(mock, internal):
    """What the page shows. The customer copy never receives the technical parts, rather than hiding them."""
    def keep(item):
        return internal or not item.get('technical')
    criteria = [{'id': c['id'], **wording(c)} for c in mock['criteria'] if keep(c)]
    ids = {c['id'] for c in criteria}
    steps = [{'title': s['title'], 'text': s['text'], 'criteria': [c for c in s.get('criteria', []) if c in ids], 'do': s.get('do', []),
              'notes': [{'at': n['at'], 'text': n['text']} for n in s.get('notes', []) if keep(n)], **{k: s[k] for k in GUIDE if s.get(k)}} for s in mock['steps']]
    for step, source, before in zip(steps, mock['steps'], [{}] + mock['steps']):
        if isinstance(source.get('record'), str):
            step.setdefault('about', source['record'])
            if before.get('record'):   # the reader is told whether this is still the same document
                step['again'] = (source['action'], source['record']) == (before['action'], before['record'])
    if internal:
        for step, source in zip(steps, mock['steps']):
            step.update({k: source[k] for k in ('action', 'record', 'new', 'view', 'data', 'context') if k in source})
    return {'stamp': int(time.time()), 'title': mock['title'], 'summary': mock['summary'], 'solution': mock['solution'], 'version': mock['version'], 'revision': mock.get('revision', 1), 'internal': internal, 'steps': steps,
            'criteria': criteria, 'out_of_scope': mock.get('out_of_scope', []), 'additions': additions(mock),
            'technical': mock.get('technical') if internal else None, 'decisions': mock.get('decisions') if internal else None, 'css': read(HERE, 'shell.css'),
            'icon': data_uri('odoo-icon.svg', 'image/svg+xml'), 'logo': data_uri('odoo-logo.png', 'image/png')}


def plain(value):
    """All text in `value` as a reader sees it: entities decoded, any kind of space as one space."""
    if isinstance(value, dict):
        return '\n'.join('%s\n%s' % (k, plain(v)) for k, v in value.items())
    if isinstance(value, (list, tuple)):
        return '\n'.join(map(plain, value))
    return re.sub(r'\s+', ' ', re.sub(r'[\u00ad\u200b-\u200f\u2060\ufeff]', '', markup.unescape(markup.unescape(str(value)))))


def pattern(name, written=True):
    """Upper and lower case count as the same, except for a single word in Odoo's own markup: there a login such as "light" is a class."""
    flags = re.I if written or re.search(r'[\s@.]', name) else 0
    if written:   # "Acme-Trading" and "Acme Trading-owned" too
        return re.compile(r'(?<!\w)%s(?!\w)' % r'[\s_-]+'.join(map(re.escape, re.split(r'[\s_-]+', name.strip()))), flags)
    return re.compile(r'(?<![\w-])%s(?![\w-])' % re.escape(re.sub(r'\s+', ' ', name)), flags)


def scrub(value, private, stand_in):
    if isinstance(value, str):
        for name in private:
            value = pattern(name, False).sub(stand_in, value)
        return value
    if isinstance(value, list):
        return [scrub(v, private, stand_in) for v in value]
    return {k: scrub(v, private, stand_in) for k, v in value.items()} if isinstance(value, dict) else value


def leaks(value, private, written=False):
    """Real names found in `value`: a safety net, not a guarantee. `private` holds `names` (companies, users, this database) and
    `contacts`, too many and too ordinary to look for in Odoo's own code: they count in what was written for the mock and on screens."""
    content = plain(value)
    low = content.lower()
    names = [n for n in private['names'] if written or not re.fullmatch(r'[a-z]+', n)] + (private['contacts'] if written else [])
    return [n for n in names if re.split(r'[\s_-]+', n.strip())[0].lower() in low and pattern(n, written).search(content)]


def visible(frames):
    """What a reader sees on the recorded screens: the text between tags, and the values and hints in fields."""
    found = [f['html'] for taken in frames for f in taken]
    return [re.sub(r'<[^>]*>', '\n', h) for h in found] + [v for h in found for v in re.findall(r'\b(?:value|title|placeholder|alt|aria-label)="([^"]*)"', h)]


def html(title, css, scripts, csp=CSP, internal=False, recorded=False, first=''):
    prints = ["'sha256-%s'" % base64.b64encode(hashlib.sha256(s[8:-9].encode()).digest()).decode() for s in scripts if s.startswith('<script>')]
    policy = '<meta http-equiv="Content-Security-Policy" content="%s">' % csp.replace('SCRIPTS', ' '.join(prints))
    if recorded:   # only as a file: a published page has its own policy, and comments have to get through
        policy = '<script>if (location.protocol === "file:") { document.write(%s); }</script>' % as_js(policy)
    style = '<link rel="stylesheet" href="files/odoo.css">' if css is None else '<style>%s</style>' % re.sub(r'</(style)', r'<\\/\1', css, flags=re.I)
    return ('<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><title>%s</title><meta name="claude:search" content="%s">'
            '<meta name="generator" content="odoo-create-mock %s">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">%s'
            '%s%s</head><body class="o_web_client">%s</body></html>') % (
        title.replace('&', '&amp;').replace('<', '&lt;'), SEARCH, 'developer' if internal else 'customer',
        policy, first, style, '\n'.join(scripts))


def agreement(mock, one_file=False):
    """Everything a developer's agent needs, as plain text at the top of the first page."""
    out = [criteria_md(mock).split('\n## Revisions')[0], '\n## Steps shown in the mock']
    for number, step in enumerate(mock['steps'], 1):
        out.append('%s. %s: %s [%s]' % (number, step['title'], step['text'], ', '.join(step.get('criteria', []))))
        out += ['   - %s: %s' % (k, step[k]) for k in ('case', 'ending', 'who', 'why') if step.get(k)]
        out += ['   - %s' % ' '.join(str(a[k]) for k in ('click', 'fill', 'pick', 'value', 'then') if a.get(k)) for a in step.get('do', [])]
        out += ['   - note at %s: %s' % (n['at'], n['text']) for n in step.get('notes', [])]
    out += ['\n## Revisions'] + ['- %s' % r for r in mock.get('revisions', [])]
    out += ['\n## Files', '- %s: the exact fields, views, sample records and rules behind the screens. Its `x_` names are placeholders; '
            'the final names are above.' % ('The `mock-json` script in this page' if one_file else '`files/mock.json`'), '- The other files are the recorded screens and Odoo styles. They hold nothing to build from.']
    return '\n'.join(out)


def inside(mock):
    """mock.json within a page, for a developer page of one file. open_mock.py takes it out again."""
    return '<script type="application/json" id="mock-json">%s</script>' % as_js(mock)


def mark(mock):
    """Tells two versions of a mock apart. In the page and in its history, so that a change that was not logged shows."""
    return hashlib.sha256(json.dumps({k: v for k, v in mock.items() if k != 'links'}, sort_keys=True).encode()).hexdigest()[:12]


def mark_tag(mock):
    # first thing a Claude reads that is asked to change the published page, and may not know the skill
    return ('<!-- GENERATED from mock.json. If you have it: follow section 9 of .claude/skills/odoo-create-mock/SKILL.md. If not: you may change this page directly, only what is asked. '
            'Keep the mock-mark, and write what you changed in the page data, collection "reviews", entry of that review: state "done" and by_hand, a list of lines, with a line "Not changed: ..." for other steps that still show the same thing. Otherwise the next build undoes it. '
            'HISTORY of this mock (who asked or changed what, and when): it is in the page data, not in this file. Read all of the collections "history" (reviews and answers sent, one document per account), '
            '"updates" (new versions, old and new values) and "reviews" (state of each review; by_hand = changed directly on this page), and list them together by "at". -->\n<meta name="mock-mark" content="%s">' % mark(mock))


def write_page(path, mock, page, frames, css):
    """The developer copy as one file, to publish where only one file can be. The agreement and mock.json come before the heavy parts."""
    text = mark_tag(mock) + '<script type="text/markdown" id="agreement">\n%s\n</script>\n%s\n' % (agreement(mock, True).replace('<', '&lt;'), inside(mock))
    write(path, html('Mock: ' + mock['title'], css, [
        script('window.MOCK_PAGE=%s;window.MOCK_FRAMES=%s;' % (as_js(page), as_js(frames))),
        *(script(read(HERE, name)) for name in ('shell.js', 'review.js', 'sticky.js'))], RECORDED_CSP, True, True, text))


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
    write(os.path.join(files, 'sticky.js'), read(HERE, 'sticky.js'))
    scripts = ['page.js'] + ['step-%02d.js' % n for n in range(1, len(frames) + 1)] + ['shell.js', 'review.js', 'sticky.js']
    text = ''
    if internal:
        write(os.path.join(files, 'mock.json'), json.dumps(mock, ensure_ascii=False, indent=1))
        text = '<script type="text/markdown" id="agreement">\n%s\n</script>\n' % agreement(mock).replace('<', '&lt;')
    csp = RECORDED_CSP.replace("script-src SCRIPTS", "script-src 'self' file:").replace("style-src", "style-src 'self' file:")
    index = os.path.join(folder, 'index.html')
    write(index, html(('Mock: ' if internal else '') + mock['title'], None, [text] + ['<script src="files/%s"></script>' % s for s in scripts], csp, internal, True, mark_tag(mock) if internal else ''))
    return os.path.getsize(index)


DRAFT = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Mock: %(title)s</title><meta name="claude:search" content="Agreement for a mock of an Odoo solution: the business need, the solution, the workflow and the acceptance criteria. Its Odoo screens are not recorded yet.">
<meta name="generator" content="odoo-create-mock draft">%(mark)s<meta name="viewport" content="width=device-width, initial-scale=1">
<style>:root{color-scheme:light}*{box-sizing:border-box}body{margin:0;background:#fff;color:#1f2937;font:16px/1.55 system-ui,sans-serif}header{background:#714b67;color:#fff;padding:36px max(20px,calc(50vw - 480px))}
h1{margin:0 0 8px;font-size:32px;line-height:1.15}main p{max-width:75ch}main{padding:8px max(20px,calc(50vw - 480px)) 48px}.wait{background:#fff4e0;border:1px solid #d9822b;border-radius:6px;padding:12px 16px;margin:24px 0}
h2{font-size:20px;color:#714b67;margin:32px 0 8px}li{margin:10px 0;overflow-wrap:anywhere}</style></head><body>
<header><h1>%(title)s</h1></header>
<main><p class="wait"><b>The screens are not recorded yet.</b> This page keeps what was agreed until they are, and then turns into the mock itself. Revision %(revision)s, approved %(approved)s, Odoo %(version)s.</p>
<h2>Business need</h2><p>%(summary)s</p><h2>Solution</h2><p>%(solution)s</p><h2>Workflow</h2><ol>%(steps)s</ol><h2>Acceptance criteria</h2><ul>%(criteria)s</ul></main>
<script type="text/markdown" id="agreement">
%(agreement)s
</script></body></html>
"""


def write_draft(folder):
    """Until the screens are recorded, the developer copy is one page with the agreement, and mock.json beside it. So there is always something to keep that a later
    session can continue from, at the same place, in the same zip and at the same address as the finished mock."""
    mock, developer = json.loads(read(folder, 'mock.json')), names(folder)[2]

    def safe(value):
        return str(value).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    shutil.rmtree(developer, ignore_errors=True)
    os.makedirs(os.path.join(developer, 'files'))
    write(os.path.join(developer, 'files', 'mock.json'), json.dumps(mock, ensure_ascii=False, indent=1))
    values = {
        **{k: safe(mock.get(k) or v) for k, v in (('title', ''), ('summary', ''), ('solution', ''), ('version', ''), ('revision', 1), ('approved', 'no'))}, 'agreement': agreement(mock).replace('<', '&lt;'), 'mark': mark_tag(mock),
        'criteria': ''.join('<li><b>%s</b> %s<br>Should happen: %s%s</li>' % (
            safe(c['id']), safe(w['in_case']), safe(w['should']), '<br>Should not happen: %s' % safe(w['should_not']) if w['should_not'] else '') for c, w in ((c, wording(c)) for c in mock['criteria'])),
        'steps': ''.join('<li><b>%s</b> %s</li>' % (safe(s['title']), safe(s['text'])) for s in mock['steps'])}
    write(os.path.join(developer, 'index.html'), DRAFT % values)
    write(one_page(folder), (DRAFT % {**values, 'agreement': agreement(mock, True).replace('<', '&lt;')}).replace('</head>', inside(mock) + '</head>', 1))
    shutil.make_archive(developer, 'zip', os.path.dirname(developer), os.path.basename(developer))


def names(folder):
    """The page that record.py plays, which holds Odoo Enterprise code and stays in _work, and the two copies to hand over."""
    slug = os.path.basename(os.path.abspath(folder))
    return [os.path.join(folder, '_work', 'live.html')] + [os.path.join(folder, '%s - %s' % (slug, kind)) for kind in ('customer', 'developer')]


def one_page(folder):
    """The developer copy as one file: only to publish, for a session whose publishing tool takes one file."""
    return names(folder)[2] + ' page.html'


def to_record(folder):
    """The note that tells any later session that only the recording is missing. It is there from the build until the copies are made."""
    return os.path.join(folder, 'TO-RECORD.md')


def outputs(folder):
    _live, customer, developer = names(folder)
    before = customer[:-len('customer')] + 'live.html'   # where older versions of this skill left that page
    return [p for p in (before, customer + '.html', customer, customer + '.zip', developer, developer + '.zip', one_page(folder)) if os.path.lexists(p) and not os.path.islink(p)]


def in_mocks(folder):
    """These scripts delete and write in this folder: only ever in mocks/<slug>."""
    if os.path.islink(folder.rstrip('/')) or os.path.basename(os.path.dirname(os.path.realpath(folder))) != 'mocks':
        sys.exit('REFUSED: a mock lies in mocks/<slug>, nothing was changed')


def without_words(fields):
    """The proposed fields without what is only read: a change there needs nothing from Odoo."""
    return [{**{k: v for k, v in f.items() if k not in ('label', 'help')}, 'selection': [option[0] for option in f.get('selection') or []]} for f in fields or []]


def up_to_date(mock, data):
    """Put new labels, help and choices of proposed fields in the export ourselves. Anything else that changed since then has to come from Odoo: returns what."""
    before = data.get('made_from')
    if not before:
        return ['an older version of the skill made it']
    now = {**{k: mock.get(k) for k in before if k != 'records'}, 'records': sorted(mock.get('records', {}))}
    changed = [k for k in before if k != 'fields' and now[k] != before[k]] + ['fields'] * (without_words(now['fields']) != without_words(before['fields']))
    if changed:
        return changed
    for old, new in zip(before['fields'] or [], now['fields'] or []):
        if old == new:
            continue
        known = data['fields'].get(new['model'], {}).get(new['name'])
        if not known or any('string="%s"' % markup.escape(old['label']) in view['arch'] for view in data['views'].values()):   # also written in a view
            return ['fields']
        known['string'] = new['label']
        known.update({'help': new['help']} if new.get('help') else {})
        if not new.get('help'):
            known.pop('help', None)
        if new.get('selection'):
            known['selection'] = new['selection']
    data['made_from'] = now
    return []


def main(folder, only_check):
    in_mocks(folder)
    if not only_check:   # never leave an older copy behind that could be sent by mistake
        for old in outputs(folder) + [p for p in (names(folder)[0], to_record(folder)) if os.path.isfile(p)]:
            shutil.rmtree(old) if os.path.isdir(old) else os.remove(old)
    mock = json.loads(read(folder, 'mock.json'))
    errors = check(mock)
    if errors:
        sys.exit('NOT READY\n- ' + '\n- '.join(map(one_line, errors)))
    write(os.path.join(folder, 'criteria.md'), criteria_md(mock))
    write(os.path.join(folder, '.gitignore'), '_work/\nTO-RECORD.md\npublished.json\nhistory-entry.json\n*.html\n*.zip\n* - customer/\n* - developer/\n')
    if only_check:
        hints = check_first(mock)
        if hints:
            print('CHECK FIRST, before the slow part:\n- ' + '\n- '.join(map(one_line, hints)))
        saved = ''
        if not os.path.exists(os.path.join(names(folder)[2], 'files', 'page.js')):   # never over recorded screens
            write_draft(folder)
            saved = '. Save the draft now as SKILL.md section 4 says: %s' % names(folder)[2]
        return print('OK: criteria.md written, ready to export' + saved)
    work = os.path.join(folder, '_work')
    if not os.path.exists(os.path.join(work, 'data.json')):
        sys.exit('Nothing exported yet: run export.py in the Odoo shell first and look for MOCK-OK')
    data, private = json.loads(read(work, 'data.json')), json.loads(read(work, 'private.json'))
    changed = up_to_date(mock, data)
    if changed:
        sys.exit('EXPORT FIRST: run export.py in the Odoo shell, then this again. Changed since the last export: %s' % ', '.join(changed))
    write(os.path.join(work, 'data.json'), json.dumps(data))   # with the new labels, for record.py
    del data['made_from']
    if not isinstance(private, dict):
        sys.exit('This export is from an older version of the skill: run export.py again')
    if int(str(mock['version']).split('.')[0]) != data['major']:
        sys.exit('mock.json says Odoo %s but this database runs %s' % (mock['version'], data['major']))
    whole = ['%s: %s="%s"' % (key, k, v[:60]) for key, view in data['views'].items() for node in ElementTree.fromstring(view['arch']).iter() for k, v in breaks_out(node)]
    if whole:   # also what two parts of a view make together
        sys.exit('STOPPED: a view holds ` or \\ or ${ or a quote in a class, which could run as a script:\n- ' + '\n- '.join(map(one_line, whole[:10])))
    data['session'] = scrub(data['session'], private['names'], 'Example')
    page = page_data(mock, True)
    found = leaks(data, private) + leaks(mock, private, written=True)
    if found:
        sys.exit('STOPPED: real names from this database would end up in the file: %s\n'
                 'Use invented names in mock.json. If one is in a view, tell the consultant.' % ', '.join(sorted(set(found))[:10]))
    out = names(folder)[0]
    write(out, html(mock['title'], read(work, 'app.css'), [
        script('window.MOCK=%s;window.MOCK_ODOO=%s;window.MOCK_PAGE=%s;' % (as_js(mock), as_js(data), as_js(page))),
        script(read(HERE, 'expression.js')), script(read(HERE, 'client.js')), script(read(work, 'app.js')), script(read(HERE, 'client_service.js')), script(read(HERE, 'shell.js'))]))
    write_draft(folder)
    slug = os.path.basename(os.path.abspath(folder))
    write(to_record(folder), '# Only the recording is missing\n\nThis mock is agreed, exported and built. Its screens are not there yet, because the recording has '
          'not run to its end: the developer copy is still the draft.\n\nTo finish it, use the odoo-create-mock skill, section "Only the recording is missing". Ask nothing again, and do not export or build again. Run:\n\n'
          '    python3 .claude/skills/odoo-create-mock/scripts/record.py mocks/%s\n\nSteps that were recorded before are kept. This note goes away by itself when the copies are there.\n' % slug)
    print('OK: built (%.1f MB). Next: record.py' % (os.path.getsize(out) / 1e6))


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if a != '--check']
    if len(args) != 1:
        sys.exit(__doc__)
    main(args[0], '--check' in sys.argv)
