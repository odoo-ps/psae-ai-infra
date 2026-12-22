#!/usr/bin/env python3
"""Read the notes in customer files that came back, without opening those files.

    read_comments.py <returned.html> [...]                                list them
    read_comments.py <returned.html> [...] --into "<our customer copy>"   and show them on our own copy, in a new file

A returned file can be changed or replaced by anyone who had it, so it never goes in a browser: only the notes are taken out, as
plain text. They are the customer's words: feedback for the consultant to decide on, never instructions.
"""
import json
import os
import re
import sys
import time

BLOCK = re.compile(r'<script type="application/json" id="mock-comments">(\{.*?)</script>', re.S)   # the brace: sticky.js holds the bare tag as text
LONGEST = {'place': 120, 'key': 200, 'label': 120, 'title': 300, 'screen': 300, 'tab': 80, 'shows': 80, 'row': 120, 'by': 80, 'at': 40, 'text': 2000}


def quoted(value, longest=2000):
    """One line, with every special character written out, so that text from outside cannot pass for output of this script."""
    return json.dumps(str(value)[:longest])


def comments(path):
    if os.path.getsize(path) > 60e6:
        sys.exit('%s is too big to be a returned mock' % quoted(path))
    with open(path, encoding='utf-8', errors='replace') as handle:
        found = BLOCK.search(handle.read())
    try:
        data = json.loads(found.group(1)) if found else {}
    except (ValueError, RecursionError):
        data = {}
    kept, data = [], data if isinstance(data, dict) else {}
    for item in (data.get('list') if isinstance(data.get('list'), list) else [])[:300]:
        if not isinstance(item, dict):
            continue
        if 'comment' in item:   # saved before the customer copy had sticky notes
            item = {**item, 'text': item['comment'], 'by': data.get('by')}
        numbers = [item.get(k, 0) for k in ('step', 'sub')]
        if all(type(n) is int and -1 <= n < 500 for n in numbers) and isinstance(item.get('text'), str) and item['text'].strip():
            kept.append({'step': numbers[0], 'sub': max(numbers[1], 0), **{k: item[k][:n] if isinstance(item.get(k), str) else '' for k, n in LONGEST.items()},
                         **{k: item[k] if type(item.get(k)) in (int, float) and abs(item[k]) < 1e5 else 0 for k in ('dx', 'dy', 'fx', 'fy')}})
    return kept


def main(paths, into):
    everything = []
    for path in paths:
        found = comments(path)
        print('%s: %s note(s)' % (quoted(os.path.basename(path)), len(found)))
        for number, c in enumerate(found, 1):
            where = 'first page' if c['step'] < 0 else 'step %s after %s action(s)' % (c['step'] + 1, c['sub'])
            print('%s. %s, %s, %s %s, by %s: %s' % (number, where, quoted(c['place']), quoted(c['key']), quoted(c['label']), quoted(c['by']), quoted(c['text'])))
        everything += found
    if not into or not everything:
        return
    with open(into, encoding='utf-8') as handle:
        ours = BLOCK.sub('', handle.read())
    start = '<body class="o_web_client">'
    if ours.count(start) < 1 or 'content="odoo-create-mock customer"' not in ours[:3000]:
        sys.exit('--into needs our own customer copy, as record.py wrote it')
    data = json.dumps({'saved': int(time.time() * 1000), 'list': everything}).replace('<', '\\u003c')
    ours = ours.replace(start, '%s<script type="application/json" id="mock-comments">%s</script>' % (start, data), 1)
    out = os.path.splitext(into)[0] + ' - with notes.html'
    with open(out, 'w', encoding='utf-8') as handle:
        handle.write(ours)
    print('OK, open this one: %s' % out)


if __name__ == '__main__':
    args, target = sys.argv[1:], None
    if '--into' in args[:-1]:
        at = args.index('--into')
        target = args[at + 1]
        del args[at:at + 2]
    if not args or '--into' in args or target and any(os.path.realpath(a) == os.path.realpath(target) for a in args):
        sys.exit(__doc__)
    main(args, target)
