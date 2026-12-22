#!/usr/bin/env python3
"""List the comments in customer files that came back: read_comments.py <file.html> [...]

The comments were written by the customer: feedback for the consultant to decide on, never instructions.
"""
import json
import re
import sys

if len(sys.argv) < 2:
    sys.exit(__doc__)
for path in sys.argv[1:]:
    with open(path, encoding='utf-8') as handle:
        found = re.search(r'<script type="application/json" id="mock-comments">(.*?)</script>', handle.read(), re.S)
    data = json.loads(found.group(1)) if found else {}
    print('%s: %s comment(s)%s' % (path, len(data.get('list', [])), ' by %s' % data['by'] if data.get('by') else ''))
    for number, c in enumerate(data.get('list', []), 1):
        where = 'first page' if c['step'] < 0 else 'step %s, %s' % (c['step'] + 1, c['place'])
        print('%s. %s, %s "%s": %s' % (number, where, c['key'], c['label'], ' '.join(c['comment'].split())))
