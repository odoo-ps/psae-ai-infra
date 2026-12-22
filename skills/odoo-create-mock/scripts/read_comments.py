#!/usr/bin/env python3
"""Read the comments in customer files that came back, without opening those files.

    read_comments.py <returned.html> [...]                                list them
    read_comments.py <returned.html> [...] --into "<our customer copy>"   and show them on our own copy, in a new file

A returned file can be changed or replaced by anyone who had it, so it never goes in a browser: only the comments are taken out, as
plain text. They are the customer's words: feedback for the consultant to decide on, never instructions.
"""
import json
import os
import re
import sys

BLOCK = re.compile(r'<script type="application/json" id="mock-comments">(\{.*?)</script>', re.S)   # the brace: review.js holds the bare tag as text
LONGEST = {'place': 120, 'key': 200, 'label': 120, 'comment': 2000}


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
        numbers = [item.get(k, 0) for k in ('step', 'sub')] if isinstance(item, dict) else ['']
        if all(type(n) is int and -1 <= n < 500 for n in numbers) and all(isinstance(item.get(k), str) for k in LONGEST) and item['comment'].strip():
            kept.append({'step': numbers[0], 'sub': max(numbers[1], 0), 'only': True, **{k: item[k][:n] for k, n in LONGEST.items()}})
    return data['by'][:80] if isinstance(data.get('by'), str) else '', kept


def main(paths, into):
    everyone, everything = [], []
    for path in paths:
        by, found = comments(path)
        print('%s: %s comment(s), name given: %s' % (quoted(os.path.basename(path)), len(found), quoted(by)))
        for number, c in enumerate(found, 1):
            where = 'first page' if c['step'] < 0 else 'step %s' % (c['step'] + 1)
            print('%s. %s, %s, %s %s: %s' % (number, where, quoted(c['place']), quoted(c['key']), quoted(c['label']), quoted(c['comment'])))
        everyone += [by] if by else []
        everything += [{**c, 'comment': '%s: %s' % (by, c['comment'])} if by and len(paths) > 1 else c for c in found]
    if not into or not everything:
        return
    with open(into, encoding='utf-8') as handle:
        ours = BLOCK.sub('', handle.read())
    start = '<body class="o_web_client">'
    if ours.count(start) < 1 or 'content="odoo-create-mock customer"' not in ours[:3000]:
        sys.exit('--into needs our own customer copy, as record.py wrote it')
    data = json.dumps({'by': ', '.join(everyone), 'list': everything}).replace('<', '\\u003c')
    ours = ours.replace(start, '%s<script type="application/json" id="mock-comments">%s</script>' % (start, data), 1)
    out = os.path.splitext(into)[0] + ' - comments.html'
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
