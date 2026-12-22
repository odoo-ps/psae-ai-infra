# Runs inside the Odoo shell:
#   MOCK_DIR=mocks/<slug> odoo-bin shell --no-http < export.py
# Reads mock.json, adds the proposed fields and views INSIDE A TRANSACTION THAT IS ALWAYS ROLLED BACK,
# and writes the real client code, styles and views to $MOCK_DIR/_work. Nothing is saved in the database.
import base64
import json
import mimetypes
import os
import re
import sys
import traceback
from unittest.mock import MagicMock

import odoo
import odoo.http
from odoo.addons.base.models.assetsbundle import AssetsBundle
from odoo.tools.misc import file_path

MAJOR = odoo.release.version_info[0]
MOCK_DIR = os.path.abspath(os.environ['MOCK_DIR'])
WORK = os.path.join(MOCK_DIR, '_work')
MODES = {'list', 'kanban', 'form'}
SESSION_KEYS = {
    'uid', 'is_system', 'is_admin', 'is_public', 'is_internal_user', 'user_context', 'user_settings', 'server_version',
    'server_version_info', 'active_ids_limit', 'max_file_upload_size', 'currencies', 'bundle_params', 'view_info',
    'groups', 'numbering_system', 'cache_hashes', 'translation_hash', 'registry_hash', 'storeData', 'show_effect',
    'display_switch_company_menu', 'home_action_id', 'tour_enabled', 'odoobot_initialized', 'device_salt',
}


def fail(msg):
    print('MOCK-ERROR ' + msg)


def jsonable(value):
    return json.loads(json.dumps(value, default=str))


def fix_arch(arch):
    return arch.replace('<list', '<tree').replace('</list>', '</tree>') if MAJOR < 18 else arch


def create_proposal(env, mock):
    """The proposed models, fields, views and menus, as manual (x_) records."""
    IrModel = env['ir.model'].sudo()
    for model in mock.get('models', []):
        new = IrModel.create({'model': model['model'], 'name': model['label'], 'field_id': []})
        if 'ir.access' in env:   # 20.0 and later
            env['ir.access'].sudo().create({'name': 'mock', 'model_id': new.id, 'operation': 'crud',
                                            'group_id': env.ref('base.group_user').id})
        else:
            env['ir.model.access'].sudo().create({'name': 'mock', 'model_id': new.id, 'perm_read': True, 'perm_write': True,
                                                  'perm_create': True, 'perm_unlink': True})
    # plain fields first, one2many last: they need their inverse
    for field in sorted(mock.get('fields', []), key=lambda f: f['type'] == 'one2many'):
        vals = {
            'name': field['name'], 'field_description': field['label'], 'ttype': field['type'],
            'model_id': IrModel._get(field['model']).id, 'help': field.get('help'), 'required': field.get('required', False),
            'relation': field.get('relation'), 'relation_field': field.get('relation_field'),
        }
        if field['type'] == 'selection':
            vals['selection_ids'] = [(0, 0, {'value': v, 'name': n, 'sequence': i}) for i, (v, n) in enumerate(field['selection'])]
        if field['type'] == 'monetary' and 'currency_field' in env['ir.model.fields']._fields:
            vals['currency_field'] = field.get('currency_field', 'currency_id')
        env['ir.model.fields'].sudo().create(vals)
    # a proposed button calls a method that does not exist yet: give the view validation something to find
    for rule in mock.get('buttons', []):
        if rule['model'] in env and not hasattr(type(env[rule['model']]), rule['method']):
            setattr(type(env[rule['model']]), rule['method'], lambda self: None)
    for index, view in enumerate(mock.get('views', [])):
        parent = env.ref(view['inherit']).sudo() if view.get('inherit') else None
        env['ir.ui.view'].sudo().create({
            'name': 'mock %s' % index, 'model': parent.model if parent else view['model'], 'arch': fix_arch(view['arch']),
            'inherit_id': parent.id if parent else False, 'priority': 999 if parent else 1,
        })
    env.flush_all()


def export_actions(env, mock):
    actions, views, info = {}, {}, {}
    for key, spec in mock['actions'].items():
        modes = [m for m in spec.get('views', ['list', 'form']) if m in MODES]
        given = {}
        if spec.get('xmlid'):
            action = env.ref(spec['xmlid']).sudo()
            model, name = action.res_model, action.name
            given = {('list' if t == 'tree' else t): vid for vid, t in action.views if vid}
            if not spec.get('views'):
                modes = [m for m in (('list' if t == 'tree' else t) for _vid, t in action.views) if m in MODES] or modes
        else:
            model, name = spec['model'], spec['name']
            action = env['ir.actions.act_window'].sudo().create({'name': name, 'res_model': model})
        for mode, xmlid in spec.get('view_ids', {}).items():
            given[mode] = env.ref(xmlid).id
        asked = [(given.get(m, False), 'tree' if m == 'list' and MAJOR < 18 else m) for m in modes]
        if spec.get('target') != 'new':
            asked.append((action.search_view_id.id or False, 'search'))
        result = env[model].get_views(asked, {'toolbar': False, 'load_filters': False})
        resolved = []
        for mode, data in result['views'].items():
            mode = 'list' if mode == 'tree' else mode
            data = {k: v for k, v in data.items() if k in ('arch', 'id', 'model', 'custom_view_id', 'field_parent')}
            views['%s/%s' % (key, mode)] = data
            if mode != 'search':
                resolved.append([data['id'], mode])
        resolved.sort(key=lambda v: modes.index(v[1]))
        info.update({m: {k: v for k, v in d.items() if k != 'fields'} if MAJOR >= 18 else {} for m, d in result['models'].items()})
        actions[key] = {
            'id': action.id, 'type': 'ir.actions.act_window', 'name': spec.get('name') or name, 'res_model': model,
            'views': resolved, 'view_mode': ','.join(v[1] for v in resolved), 'search_view_id': [False, 'search'],
            'target': spec.get('target', 'current'), 'domain': spec.get('domain', []), 'context': spec.get('context', {}),
            'help': False, 'limit': 80, 'app_id': env.ref(spec.get('app') or mock['apps'][0]).id, 'path': 'mock-%s' % key,
        }
    for index, menu in enumerate(mock.get('menus', [])):
        env['ir.ui.menu'].sudo().create({
            'name': menu['name'], 'parent_id': env.ref(menu['parent']).id if menu.get('parent') else False, 'sequence': 900 + index,
            'action': 'ir.actions.act_window,%s' % actions[menu['action']]['id'],
        })
    env.flush_all()
    return actions, views, info


def export_fields(env, models, mock):
    attrs = ['type', 'string', 'help', 'relation', 'relation_field', 'selection', 'required', 'readonly', 'store', 'searchable',
             'sortable', 'groupable', 'currency_field', 'digits', 'domain', 'context', 'name', 'aggregator', 'group_operator']
    models |= set(mock.get('records', {})) & set(env)
    linked = {f.comodel_name for m in list(models) for f in env[m]._fields.values() if f.relational}
    out, rec_names = {}, {}
    for name in sorted(models | linked):
        fields = env[name].sudo().fields_get(attributes=attrs)
        if name not in models:   # only linked to: enough to read a label or a tag colour
            fields = {k: {a: f[a] for a in ('type', 'relation', 'relation_field', 'name') if a in f} for k, f in fields.items()}
        out[name] = fields
        rec_names[name] = env[name]._rec_name or 'name'
    return out, rec_names


class Session(dict):
    """session_info() reads the web session by key and by attribute."""
    __getattr__ = dict.get
    __setattr__ = dict.__setitem__


def export_session(env):
    request = MagicMock(env=env, db=env.cr.dbname, cookies={}, session=Session(
        uid=env.uid, login='admin', debug='', context=dict(env.context), db=env.cr.dbname))
    request.httprequest.cookies = {}
    request.httprequest.user_agent.browser = 'chrome'
    if hasattr(odoo.http, 'request_var'):   # 20.0 and later
        token = odoo.http.request_var.set(request)
        release = lambda: odoo.http.request_var.reset(token)
    else:
        odoo.http._request_stack.push(request)
        release = odoo.http._request_stack.pop
    try:
        session = jsonable(env['ir.http'].session_info())
        menus = jsonable(env['ir.ui.menu'].load_web_menus(''))
    finally:
        release()
    return {k: v for k, v in session.items() if k in SESSION_KEYS}, menus


def export_menus(env, menus, mock):
    """Only the apps the mock shows. Their other menus stay visible and answer 'not part of this mock'."""
    roots = [str(env.ref(x).id) for x in mock['apps']]
    keep, todo = {}, list(roots)
    while todo:
        key = str(todo.pop())
        menu = menus.get(key)
        if menu and key not in keep:
            keep[key] = menu
            todo += menu['children']
    if len([r for r in roots if r in keep]) != len(roots):
        raise ValueError('some apps in "apps" are not root menus')
    keep['root'] = {**menus['root'], 'children': [int(r) for r in roots]}
    return keep


def export_assets(env):
    AssetsBundle.get_attachments = lambda self, *a, **k: []
    AssetsBundle.save_attachment = lambda self, extension, content: [content]
    qweb = env['ir.qweb']
    js = qweb._get_asset_bundle('web.assets_web', css=False).js()
    if MAJOR == 17 and 'web_editor' in env.registry._init_modules:   # its text editor is loaded on demand
        js += ';\n' + qweb._get_asset_bundle('web_editor.backend_assets_wysiwyg', css=False).js()
    bundle = qweb._get_asset_bundle('web.assets_web', js=False)
    css = bundle.css()[0]
    if bundle.css_errors:
        raise ValueError('styles do not compile: %s' % bundle.css_errors[:1])

    def inline(match):
        url = match.group(1).strip('\'"')
        if not url.startswith('/'):
            return match.group(0) if url.startswith(('data:', '#')) else 'url("data:,")'
        try:
            with open(file_path(url.split('?')[0].split('#')[0].lstrip('/')), 'rb') as handle:
                raw = handle.read()
        except (OSError, ValueError):
            return 'url("data:,")'
        if len(raw) > 200000:
            return 'url("data:,")'
        mime = mimetypes.guess_type(url.split('?')[0].split('#')[0])[0] or 'application/octet-stream'
        return 'url("data:%s;base64,%s")' % (mime, base64.b64encode(raw).decode())

    css = re.sub(r'@import[^;]+;', '', css)
    return js, re.sub(r'url\(((?:"[^"]*"|\'[^\']*\'|[^)"\']*))\)', inline, css)


def private_names(env):
    """Names that identify the real database. build.py refuses a file that contains one of them."""
    companies = env['res.company'].sudo().search([])
    users = env['res.users'].sudo().with_context(active_test=False).search([], limit=2000)
    names = {env.cr.dbname, *companies.mapped('name'), *companies.mapped('email'), *companies.mapped('vat'),
             *users.mapped('name'), *users.mapped('login'), *users.mapped('email'),
             env['ir.config_parameter'].sudo().search([('key', '=', 'web.base.url')]).value}
    generic = {'admin', 'administrator', 'odoobot', 'public user', 'default', 'user', 'demo', 'portal', 'my company', 'yourcompany',
               'default user template', 'portaltemplate', 'portal user template', 'mitchell admin', 'marc demo', '__system__',
               'false', 'odoo', 'http://localhost:8069', 'example company', 'demo user', 'public'}
    return sorted(n for n in names if n and len(str(n)) >= 5 and str(n).lower() not in generic)


def blocked(*args, **kwargs):
    raise RuntimeError('the mock export never commits')


def main(env):
    with open(os.path.join(MOCK_DIR, 'mock.json'), encoding='utf-8') as handle:
        mock = json.load(handle)
    installed = set(env['ir.module.module'].sudo().search([('state', '=', 'installed')]).mapped('name'))
    missing = [m for m in mock.get('modules', []) if m not in installed]
    if missing:
        return fail('MISSING_MODULES ' + ','.join(missing))
    if MAJOR < 17:
        return fail('Odoo %s is not supported, 17.0 is the oldest' % MAJOR)
    env.cr.commit = blocked
    try:
        env = env(user=env.ref('base.user_admin').id, context={'lang': 'en_US', 'tz': 'UTC'})
        private = private_names(env)
        create_proposal(env, mock)
        actions, views, info = export_actions(env, mock)
        fields, rec_names = export_fields(env, set(info), mock)
        session, menus = export_session(env)
        data = {
            'major': MAJOR, 'enterprise': 'web_enterprise' in installed, 'actions': actions, 'views': views, 'fields': fields, 'model_info': info,
            'rec_names': rec_names, 'session': session, 'menus': export_menus(env, menus, mock),
            'currency_id': env.company.currency_id.id,
        }
        js, css = export_assets(env)
        os.makedirs(WORK, exist_ok=True)
        for name, content in (('app.js', js), ('app.css', css), ('data.json', json.dumps(jsonable(data))),
                              ('private.json', json.dumps(private))):
            with open(os.path.join(WORK, name), 'w', encoding='utf-8') as handle:
                handle.write(content)
        print('MOCK-OK Odoo %s, %s actions, %s models' % (MAJOR, len(actions), len(info)))
    except Exception as error:
        traceback.print_exc(limit=-3, file=sys.stdout)
        fail('%s: %s' % (type(error).__name__, error))
    finally:
        env.cr.rollback()
        del env.cr.commit


main(env)
