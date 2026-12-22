#!/usr/bin/env python3
"""Continue an existing mock: open_mock.py "<developer zip, developer folder or mock.json>" [--replace]

Takes only mock.json out of it and puts it in mocks/<slug>/. Never replaces a different mock.json without --replace, and then keeps
the old one as mock.previous.json.
"""
import json
import os
import re
import sys
import zipfile

args = [a for a in sys.argv[1:] if a != '--replace']
if len(args) != 1:
    sys.exit(__doc__)
source = os.path.abspath(args[0])
if not os.path.exists(source):
    sys.exit('Not found: %s' % source)
if os.path.isdir(source):
    found = [p for p in (os.path.join(source, 'files', 'mock.json'), os.path.join(source, 'mock.json')) if os.path.isfile(p)]
    text = open(found[0], encoding='utf-8').read() if found else None
elif zipfile.is_zipfile(source):
    with zipfile.ZipFile(source) as archive:
        found = [n for n in archive.namelist() if re.search(r'(^|/)files/mock\.json$', n)]
        text = archive.read(found[0]).decode() if len(found) == 1 else None
else:
    text = open(source, encoding='utf-8').read() if source.endswith('.json') else None
if text is None:
    sys.exit('No mock in it. Use the developer zip or folder: the customer file holds only the screens.')
mock = json.loads(text)
if not isinstance(mock, dict) or not {'title', 'version', 'criteria', 'steps'} <= set(mock):
    sys.exit('This mock.json is not from odoo-create-mock.')

name = os.path.basename(source)
name = name.split(' - developer')[0] if ' - developer' in name else mock['title']
slug = re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-') or 'mock'
target = os.path.join('mocks', slug, 'mock.json')
if os.path.exists(target):
    with open(target, encoding='utf-8') as handle:
        old = handle.read()
    if json.loads(old) != mock:
        if '--replace' not in sys.argv:
            sys.exit('DIFFERENT: %s exists already (revision %s, this one is revision %s). Ask which one to continue; --replace takes this one.'
                     % (target, json.loads(old).get('revision', 1), mock.get('revision', 1)))
        with open(os.path.join('mocks', slug, 'mock.previous.json'), 'w', encoding='utf-8') as handle:
            handle.write(old)
os.makedirs(os.path.dirname(target), exist_ok=True)
with open(target, 'w', encoding='utf-8') as handle:
    json.dump(mock, handle, ensure_ascii=False, indent=1)
print('OPENED mocks/%s: "%s", %s mock, Odoo %s, revision %s, %s criteria, %s steps' % (
    slug, mock['title'], mock.get('type'), mock['version'], mock.get('revision', 1), len(mock['criteria']), len(mock['steps'])))
print('Apps needed: %s' % ', '.join(mock.get('modules', [])))
print('Developer page: %s' % ((mock.get('links') or {}).get('developer') or 'none saved'))
