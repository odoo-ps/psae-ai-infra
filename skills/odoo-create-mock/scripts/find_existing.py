#!/usr/bin/env python3
"""What was already developed? The project's own modules, and psae-internal: find_existing.py 19.0 [--project <folder>]

Both are looked for in the project: /home/odoo/src/user on Odoo.sh, else the git repository of this folder or --project. On a local machine
psae-internal is then looked for in the home folder too, but custom modules never are: those would be other customers' work.
One line per module: folder | name | summary | models it extends | new models. Reads only.
"""
import ast
import glob
import os
import re
import sys

SH = '/home/odoo/src/user'
SKIP = {'node_modules', '__pycache__', 'filestore'}


def folders(root, depth):
    for path, names, _files in os.walk(root):
        level = path[len(root):].count(os.sep)
        for name in [n for n in names if n.startswith('psae-internal')]:
            yield os.path.join(path, name)
        names[:] = [] if level >= depth else [n for n in names if not n.startswith(('.', 'psae-internal')) and n not in SKIP]


def one_line(value):
    return ' '.join(re.sub(r'[|\x00-\x1f\x7f-\x9f\u200b-\u200f\u2028-\u202e]+', ' ', str(value or '')).split())[:200]


def models(folder):
    """Names of the models a module extends and adds, read from its Python files without running them."""
    extends, adds = set(), set()
    for path in glob.glob(os.path.join(folder, '**', '*.py'), recursive=True):
        if re.search(r'/(tests|migrations|upgrades)/', path[len(folder):]):
            continue
        try:
            with open(path, encoding='utf-8') as handle:
                classes = [n for n in ast.walk(ast.parse(handle.read())) if isinstance(n, ast.ClassDef)]
        except (OSError, SyntaxError, ValueError, RecursionError):
            continue
        for node in classes:
            found = {}
            for line in node.body:
                if isinstance(line, ast.Assign) and isinstance(line.targets[0], ast.Name) and line.targets[0].id in ('_name', '_inherit'):
                    try:
                        value = ast.literal_eval(line.value)
                    except ValueError:
                        continue
                    found[line.targets[0].id] = [value] if isinstance(value, str) else [v for v in value or [] if isinstance(v, str)]
            name, parents = found.get('_name', []), found.get('_inherit', [])
            if name and name[0] not in parents:
                adds.add(name[0])
            else:
                extends |= set(name or parents)
    return sorted(extends), sorted(adds)


def describe(manifest, version):
    """The module as one line, or None when it is not for this version."""
    try:
        with open(manifest, encoding='utf-8') as handle:
            data = ast.literal_eval(handle.read())
        assert isinstance(data, dict)
    except (OSError, SyntaxError, ValueError, RecursionError, AssertionError):
        return None
    number = str(data.get('version', ''))
    if data.get('installable', True) is False or not (number.startswith(version + '.') or re.fullmatch(r'\d+(\.\d+){0,2}', number) or not number):
        return None   # 1.0 or no version at all: written for the version of the branch
    folder = os.path.dirname(manifest)
    extends, adds = models(folder)
    return ' | '.join([one_line(os.path.basename(folder)), one_line(data.get('name')), one_line(data.get('summary')),
                       'extends ' + (', '.join(map(one_line, extends[:12])) or '-'), 'adds ' + (', '.join(map(one_line, adds[:12])) or '-')])


def modules(folder, version):
    return [line for line in (describe(m, version) for m in sorted(glob.glob(os.path.join(folder, '*', '__manifest__.py')))) if line]


def custom(project, version):
    """Manifests of the project itself. None when the folder holds several projects."""
    manifests, repositories = [], 0
    for path, names, files in os.walk(project):
        level = path[len(project):].count(os.sep)
        repositories += path != project and os.path.isdir(os.path.join(path, '.git'))   # a submodule has a .git file, not a folder
        if repositories > 1:
            return None
        if '__manifest__.py' in files:
            manifests.append(os.path.join(path, '__manifest__.py'))
            names[:] = []
        names[:] = [] if level >= 4 else sorted(n for n in names if not n.startswith(('.', 'psae-internal')) and n not in SKIP)
    return [line for line in (describe(m, version) for m in manifests) if line]


def main(version, project):
    on_sh = os.path.isdir(SH)
    if not project:
        project = SH if on_sh else os.getcwd()
        while not on_sh and project != '/' and not os.path.exists(os.path.join(project, '.git')):
            project = os.path.dirname(project)
        if project == '/':   # never list whatever happens to be in this folder
            sys.exit('This folder is not inside a project. Ask which project, and run again with --project <folder>')
    project = os.path.abspath(project)
    own = custom(project, version)
    if own is None:
        print('CUSTOM MODULES: %s holds several projects. Ask which one, and run again with --project <folder>' % project)
    else:
        print('CUSTOM MODULES in %s: %s for %s' % (project, len(own) or 'none', version))
        print('\n'.join(own))
    seen = []
    for root, depth in [(project, 4)] if on_sh else [(project, 3), (os.path.expanduser('~'), 6)]:
        best = []
        for folder in folders(root, depth):
            found = modules(folder, version)
            seen.append(folder)
            if len(found) > len(best[1:]):
                best = [folder] + found
        if best:
            print('\nPSAE-INTERNAL FOUND in %s: %d for %s' % (best[0], len(best) - 1, version))
            return print('\n'.join(best[1:]))
    print('\nPSAE-INTERNAL NOT AVAILABLE for %s: %s' % (version, 'the folder is there but empty (submodule not loaded) or holds other versions (%s)' % ', '.join(seen[:3]) if seen else 'no such folder here'))


if __name__ == '__main__':
    args, folder = sys.argv[1:], None
    if '--project' in args[:-1]:
        at = args.index('--project')
        folder = args[at + 1]
        del args[at:at + 2]
    if len(args) != 1 or not re.fullmatch(r'\d+\.\d+', args[0]) or folder and not os.path.isdir(folder):
        sys.exit(__doc__)
    main(args[0], folder)
