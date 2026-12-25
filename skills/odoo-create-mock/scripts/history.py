#!/usr/bin/env python3
"""What changed in a mock since its page was last updated, for the history that is kept with the page.

    history.py mocks/<slug> [--review <id>]... [--by <account id>] [--name "<their name>"] [--why "<reason in one sentence>"]   after publishing: writes history-entry.json
    history.py mocks/<slug> --done                                                   after that entry is stored

It compares mock.json with published.json, the mock as it was at the last update, so nobody has to remember what was changed.
"""
import datetime
import difflib
import json
import os
import re
import sys
import time

import build

MOST, LONGEST = 60, 500
# in this order, the most important first: what does not fit in one entry is cut at the end
NAMES = {
    'title': 'Title', 'summary': 'Business need', 'solution': 'Solution', 'type': 'Type', 'version': 'Odoo version', 'kind': 'Kind', 'department': 'Department', 'revision': 'Revision', 'approved': 'Approved',
    'criteria': 'Acceptance criterion', 'out_of_scope': 'Out of scope', 'not_applicable': 'Not applicable', 'decisions': 'Decision', 'technical': 'Technical', 'models': 'New model',
    'fields': 'Field', 'views': 'View', 'buttons': 'Button', 'menus': 'Menu', 'steps': 'Step', 'records': 'Sample data', 'revisions': 'Revision note'}
KEYS = {'criteria': ('id',), 'decisions': ('area', 'question', 'skip'), 'fields': ('model', 'name'), 'models': ('model',), 'views': ('inherit', 'model', 'type'), 'buttons': ('model', 'method'),
        'menus': ('name',), 'steps': ('title',)}
UNNAMED = {'views', 'steps', 'decisions', 'menus'}   # their name may change: what is left over is compared in order


def key_of(kind, item):
    found = [str(item[k]) for k in KEYS.get(kind, ()) if item.get(k)] or [str(item[k]) for k in ('_key', 'name', 'id', 'title', 'at', 'click', 'fill', 'pick') if item.get(k)][:1]
    return ' '.join(found)


def shown(value, longest=220):
    text = re.sub(r'\s+', ' ', value if isinstance(value, str) else json.dumps(value, ensure_ascii=False))
    return '"%s"' % (text if len(text) <= longest else text[:longest] + '…')


def both(old, new):
    """old -> new, and of a long text only the part that differs."""
    if isinstance(old, str) and isinstance(new, str) and max(len(old), len(new)) > 160:
        a, b = old.split(), new.split()
        parts = [p for p in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if p[0] != 'equal']
        if parts:   # else only spaces changed
            a, b = a[max(0, parts[0][1] - 3):parts[-1][2] + 3], b[max(0, parts[0][3] - 3):parts[-1][4] + 3]
            old, new = '… %s …' % ' '.join(a), '… %s …' % ' '.join(b)
    return '%s -> %s' % (shown(old), shown(new))


def pairs(kind, old, new):
    """(name, old item, new item) of two lists of objects."""
    def named(items):
        out = {}
        for item in items:
            key, n = key_of(kind, item), 1
            while (key, n) in out:
                n += 1
            out[key, n] = item
        return out
    a, b = named(old), named(new)
    gone, come = [k for k in a if k not in b], [k for k in b if k not in a]
    renamed = dict(zip(come, gone)) if kind in UNNAMED or not KEYS.get(kind) else {}
    for key, item in b.items():
        before = a.get(key, a.get(renamed.get(key)))
        name = '%d %s' % (new.index(item) + 1, shown(key[0])) if kind == 'steps' else key[0]
        yield name, before, item
    for key in gone:
        if key not in renamed.values():
            yield key[0], a[key], None


def compare(label, kind, old, new):
    if old == new:
        return
    if isinstance(old, dict) and isinstance(new, dict):
        for key in dict.fromkeys([*new, *old]):
            yield from compare('%s, %s' % (label, key), key, old.get(key), new.get(key))
    elif isinstance(old or [], list) and isinstance(new or [], list) and all(isinstance(i, dict) for i in (old or []) + (new or [])):
        old, new = old or [], new or []
        for name, before, after in pairs(kind, old, new):
            where = ('%s %s' % (label, name)).strip()
            if before is None:
                yield '%s added: %s' % (where, shown(after, 400))
            elif after is None:
                yield '%s removed: %s' % (where, shown(before, 400))
            else:
                yield from compare(where, '', before, after)
        order = [[key_of(kind, i) for i in items] for items in (old, new)]
        if order[0] != order[1] and sorted(order[0]) == sorted(order[1]):
            yield '%s: the order changed' % label
    elif isinstance(old or [], list) and isinstance(new or [], list):
        yield from ('%s added: %s' % (label, shown(i, 400)) for i in new or [] if i not in (old or []))
        yield from ('%s removed: %s' % (label, shown(i, 400)) for i in old or [] if i not in (new or []))
        if sorted(map(str, old or [])) == sorted(map(str, new or [])):
            yield '%s: the order changed' % label
    elif old is None:
        yield '%s added: %s' % (label, shown(new))
    elif new is None:
        yield '%s removed: %s' % (label, shown(old))
    else:
        yield '%s: %s' % (label, both(old, new))


def changes(old, new):
    lines = []
    for key in dict.fromkeys([*NAMES, *new, *old]):
        if key != 'links':
            lines += compare(NAMES.get(key, key.replace('_', ' ').capitalize()), key, old.get(key), new.get(key))
    return [line if len(line) <= LONGEST else line[:LONGEST] + '…' for line in lines]


def main(folder, reviews, by, name, why, done):
    build.in_mocks(folder)
    mock, published, entry = json.loads(build.read(folder, 'mock.json')), os.path.join(folder, 'published.json'), os.path.join(folder, 'history-entry.json')
    if done:
        if not os.path.exists(entry):
            sys.exit('There is no entry to finish: run this without --done first')
        # what was put in the entry, not what mock.json may have become since
        if json.loads(build.read(entry)).popitem()[1]['after'] != build.mark(mock):
            sys.exit('mock.json was changed after the entry was made. Publish it, then run this without --done again')
        build.write(published, json.dumps(mock, ensure_ascii=False, indent=1))
        os.remove(entry)
        return print('OK: the next entry is compared with this version')
    old = json.loads(build.read(published)) if os.path.exists(published) else None
    now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    data = {'kind': 'changed' if old else 'started', 'at': now, 'revision': mock.get('revision', 1), 'after': build.mark(mock)}
    if old:
        lines = changes(old, mock)
        if not lines:
            return print('NOTHING CHANGED since the last update: no entry')
        data.update({'before': build.mark(old), 'lines': lines[:MOST] + (['and %d smaller changes' % (len(lines) - MOST)] if len(lines) > MOST else [])})
    else:
        data['lines'] = ['The history starts here: %d criteria, %d steps, approved: %s' % (len(mock['criteria']), len(mock['steps']), mock.get('approved') or 'no')]
    if reviews:
        data['reviews'] = reviews
    if by:
        data['by'] = by
    if name:
        data['name'] = name[:80]
    if why:
        data['why'] = why[:300]
    key = 'c%x' % int(time.time() * 1000)
    build.write(entry, json.dumps({key: data}, ensure_ascii=False, indent=1))
    print('ENTRY %s, id %s\n- %s' % (entry, key, '\n- '.join(data['lines'])))


if __name__ == '__main__':
    args, asked, given = sys.argv[1:], [], {}
    while len(args) > 2 and args[-2] in ('--review', '--by', '--name', '--why'):
        flag, value = args[-2:]
        del args[-2:]
        if flag == '--review':
            asked.insert(0, value)
        else:
            given[flag] = value
    finish = '--done' in args
    args = [a for a in args if a != '--done']
    if len(args) != 1 or args[0].startswith('--'):
        sys.exit(__doc__)
    main(args[0], asked, given.get('--by'), given.get('--name'), given.get('--why'), finish)
