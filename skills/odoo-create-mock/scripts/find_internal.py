#!/usr/bin/env python3
"""Is psae-internal available here, for this Odoo version? find_internal.py 19.0

Looks in the project first (/home/odoo/src/user on Odoo.sh), then, on a local machine, in the home folder.
Prints FOUND and one line per module, or NOT AVAILABLE. Reads only.
"""
import ast
import glob
import os
import sys

SH = '/home/odoo/src/user'
SKIP = {'node_modules', '__pycache__', 'filestore'}


def folders(root, depth):
    for path, names, _files in os.walk(root):
        level = path[len(root):].count(os.sep)
        for name in [n for n in names if n.startswith('psae-internal')]:
            yield os.path.join(path, name)
        names[:] = [] if level >= depth else [n for n in names if not n.startswith(('.', 'psae-internal')) and n not in SKIP]


def modules(folder, version):
    found = []
    for manifest in sorted(glob.glob(os.path.join(folder, '*', '__manifest__.py'))):
        try:
            with open(manifest, encoding='utf-8') as handle:
                data = ast.literal_eval(handle.read())
        except (OSError, SyntaxError, ValueError):
            continue
        if str(data.get('version', '')).startswith(version + '.') and data.get('installable', True):
            found.append('%s | %s | %s' % (os.path.basename(os.path.dirname(manifest)), data.get('name', ''), ' '.join(str(data.get('summary', '')).split())))
    return found


def main(version):
    project = os.getcwd()
    while project != '/' and not os.path.exists(os.path.join(project, '.git')):
        project = os.path.dirname(project)
    on_sh, seen = os.path.isdir(SH), []
    for root, depth in [(SH, 4)] if on_sh else [(project if project != '/' else os.getcwd(), 3), (os.path.expanduser('~'), 6)]:
        best = []
        for folder in folders(root, depth):
            found = modules(folder, version)
            seen.append(folder)
            if len(found) > len(best[1:]):
                best = [folder] + found
        if best:
            print('FOUND %s (%d modules for %s)' % (best[0], len(best) - 1, version))
            return print('\n'.join(best[1:]))
    print('NOT AVAILABLE for %s: %s' % (version, 'only empty copies or other versions (%s)' % ', '.join(seen[:3]) if seen else 'no psae-internal folder here'))


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
