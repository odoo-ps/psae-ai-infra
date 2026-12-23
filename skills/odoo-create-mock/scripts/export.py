# Runs inside the Odoo shell:
#   MOCK_DIR=mocks/<slug> odoo-bin shell --no-http < export.py
# Reads mock.json, adds the proposed fields and views INSIDE A TRANSACTION THAT IS ALWAYS ROLLED BACK,
# and writes the real client code, styles and views to $MOCK_DIR/_work. Nothing is saved in the database.
import base64
import hashlib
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
from odoo.modules import get_module_path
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
    print('MOCK-ERROR ' + re.sub(r'[\x00-\x1f\x7f-\x9f\u2028\u2029]+', ' ', msg)[:600])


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
            data['arch'] = re.sub(r' data-used-by="[^"]*"', '', data['arch'])   # Odoo's own remark on why it added a field; nothing in the browser reads it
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


def export_currency(env, session, code):
    """The currency on the screens. One that is not active here is only added to what the page gets: nothing changes in the database."""
    currency = env.company.currency_id
    if code:
        currency = env['res.currency'].sudo().with_context(active_test=False).search([('name', '=', code)], limit=1)
        if not currency:
            raise ValueError('currency: Odoo has no currency %s' % code)
    session['currencies'] = {**(session.get('currencies') or {}), str(currency.id): {
        'name': currency.name, 'symbol': currency.symbol, 'position': currency.position, 'digits': [69, currency.decimal_places]}}
    return currency.id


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


def digest(content):
    return hashlib.sha256(content.encode()).hexdigest()


def export_assets(env):
    AssetsBundle.get_attachments = lambda self, *a, **k: []
    AssetsBundle.save_attachment = lambda self, extension, content: [content]
    qweb = env['ir.qweb']
    # the same modules with the same files as last time: keep what was made then
    parts = [(qweb._get_asset_bundle('web.assets_web', css=False), 'js'), (qweb._get_asset_bundle('web.assets_web', js=False), 'css')]
    made = [MAJOR, sorted(env.registry._init_modules), *(bundle.get_checksum(kind) for bundle, kind in parts)]
    try:
        kept = []
        for name in ('assets.json', 'app.js', 'app.css'):
            with open(os.path.join(WORK, name), encoding='utf-8', newline='') as handle:
                kept.append(handle.read())
        if json.loads(kept[0]) == [made, *map(digest, kept[1:])]:
            return kept[1], kept[2], made
    except (OSError, ValueError):
        pass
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
    return js, re.sub(r'url\(((?:"[^"]*"|\'[^\']*\'|[^)"\']*))\)', inline, css), made


def is_standard(module):
    """Shipped with Odoo itself, not added for this project."""
    path = get_module_path(module, display_warning=False) or ''
    enterprise = get_module_path('web_enterprise', display_warning=False)
    roots = [os.path.dirname(os.path.dirname(os.path.abspath(odoo.__file__ or odoo.release.__file__)))] + ([os.path.dirname(enterprise)] if enterprise else [])
    return any(os.path.abspath(path).startswith(os.path.abspath(root) + os.sep) for root in roots)


def custom_parts(env, mock, views, models, menus):
    """Fields and buttons of the exported views that come from the project's own modules: the customer copy may show too much."""
    own = {f['name'] for f in mock.get('fields', [])}
    used = set(re.findall(r'<(?:field|button)[^>]*?\sname="(\w+)"', ' '.join(v['arch'] for v in views.values()))) - own
    found, known = {}, {}
    for field in env['ir.model.fields'].sudo().search([('model', 'in', sorted(models)), ('name', 'in', sorted(used))]):
        modules = [m.strip() for m in (field.modules or '').split(',') if m.strip()]
        if not any(known.setdefault(m, is_standard(m)) for m in modules):
            found[field.name] = field.field_description
    for model in models:
        for name in used - set(env[model]._fields):
            makers = [c.__dict__[name] for c in type(env[model]).__mro__ if name in c.__dict__ and getattr(c.__dict__[name], '__module__', '').startswith('odoo.addons.')]
            module = makers[-1].__module__.split('.')[2] if makers else None
            if module and not known.setdefault(module, is_standard(module)):
                found[name] = 'button'
    # buttons that open an action (their name is its number), and menus of the apps shown
    def added(model, ids):
        rows = env['ir.model.data'].sudo().search([('model', 'in', model), ('res_id', 'in', ids)])
        return {row.res_id for row in rows if not known.setdefault(row.module, is_standard(row.module))}
    kinds = ['ir.actions.act_window', 'ir.actions.server', 'ir.actions.report', 'ir.actions.client', 'ir.actions.act_url']
    found.update({str(i): 'button that opens an action' for i in added(kinds, [int(n) for n in used if n.isdigit()])})
    shown = {m['id']: m['name'] for key, m in menus.items() if key != 'root'}
    found.update({'menu:%s' % i: shown[i] for i in added(['ir.ui.menu'], list(shown))})
    return found


def short(name):
    """"Acme Trading L.L.C" is also "Acme Trading"."""
    return re.sub(r'[\s,.-]+(l\.?\s?l\.?\s?c|ltd|limited|inc|corp|co|company|fze|fzco|fzc|fz|pjsc|psc|plc|est|gmbh|s\.?a\.?(r\.?l)?|b\.?v|w\.?l\.?l)\.?$', '', name or '', flags=re.I).strip()


def private_names(env):
    """Names that identify the real database. build.py and record.py refuse a file that shows one of them."""
    companies = env['res.company'].sudo().search([])
    users = env['res.users'].sudo().with_context(active_test=False).search([], limit=2000)
    names = {env.cr.dbname, *companies.mapped('name'), *companies.mapped('email'), *companies.mapped('vat'),
             *users.mapped('name'), *users.mapped('login'), *users.mapped('email'),
             env['ir.config_parameter'].sudo().search([('key', '=', 'web.base.url')]).value}
    generic = {'admin', 'administrator', 'odoobot', 'public user', 'default', 'user', 'demo', 'portal', 'my company', 'yourcompany',
               'default user template', 'portaltemplate', 'portal user template', 'mitchell admin', 'marc demo', '__system__',
               'false', 'odoo', 'http://localhost:8069', 'example company', 'demo user', 'public',
               'ask ai'}   # also a button in Odoo's own menu bar
    names |= {short(n) for n in companies.mapped('name')}
    # contacts of more than one word; the ones that Odoo itself ships are no secret
    shipped = set(env['ir.model.data'].sudo().search([('model', '=', 'res.partner')]).filtered(lambda d: is_standard(d.module)).mapped('res_id'))
    if 'ai.agent' in env:   # Odoo makes a contact for each of its own AI agents, without an XML ID on the contact
        agents = env['ir.model.data'].sudo().search([('model', '=', 'ai.agent')]).filtered(lambda d: is_standard(d.module)).mapped('res_id')
        shipped |= set(env['ai.agent'].sudo().with_context(active_test=False).browse(agents).exists().partner_id.ids)
    partners = [p for p in env['res.partner'].sudo().with_context(active_test=False).search_read([], ['name'], limit=50000) if p['id'] not in shipped]
    contacts = {n for p in partners if p['name'] for n in (p['name'], short(p['name'])) if ' ' in n.strip()}

    def wanted(found):
        return sorted({str(n).strip() for n in found if n and len(str(n).strip()) >= 5 and str(n).strip().lower() not in generic})
    return {'names': wanted(names), 'contacts': wanted(contacts - names)}


def blocked(*args, **kwargs):
    raise RuntimeError('the mock export never commits')


def main(env):
    if os.environ.get('ODOO_STAGE') == 'production':
        return fail('not on production: use a development build')
    with open(os.path.join(MOCK_DIR, 'mock.json'), encoding='utf-8') as handle:
        mock = json.load(handle)
    installed = set(env['ir.module.module'].sudo().search([('state', '=', 'installed')]).mapped('name'))
    missing = [m for m in mock.get('modules', []) if m not in installed]
    if missing:
        return fail('MISSING_MODULES ' + ','.join(m for m in missing if re.fullmatch(r'[a-z0-9_]+', str(m))))
    if MAJOR < 17:
        return fail('Odoo %s is not supported, 17.0 is the oldest' % MAJOR)
    if os.path.exists(os.path.join(WORK, 'data.json')):   # a failed export must not leave the previous one to build from
        os.remove(os.path.join(WORK, 'data.json'))
    env.cr.commit = blocked
    try:
        env = env(user=env.ref('base.user_admin').id, context={'lang': 'en_US', 'tz': 'UTC'})
        private = private_names(env)
        js, css, made = export_assets(env)   # slow, so before the proposal: new fields lock their table until the rollback
        env.cr.execute("SET LOCAL lock_timeout = '5s'")
        create_proposal(env, mock)
        actions, views, info = export_actions(env, mock)
        fields, rec_names = export_fields(env, set(info), mock)
        session, menus = export_session(env)
        currency = export_currency(env, session, mock.get('currency'))
        shown_menus = export_menus(env, menus, mock)
        data = {
            'major': MAJOR, 'enterprise': 'web_enterprise' in installed, 'actions': actions, 'views': views, 'fields': fields, 'model_info': info,
            'rec_names': rec_names, 'session': session, 'menus': shown_menus,
            'currency_id': currency, 'custom': custom_parts(env, mock, views, set(info), shown_menus),
            'made_from': {**{k: mock.get(k) for k in ('modules', 'apps', 'models', 'fields', 'views', 'menus', 'actions', 'currency')}, 'records': sorted(mock.get('records', {}))},   # build.py compares
        }
        env.cr.rollback()   # give the tables free before writing the files
        os.makedirs(WORK, exist_ok=True)
        for name, content in (('app.js', js), ('app.css', css), ('data.json', json.dumps(jsonable(data))),
                              ('private.json', json.dumps(private)), ('assets.json', json.dumps([made, digest(js), digest(css)]))):
            with open(os.path.join(WORK, name), 'w', encoding='utf-8', newline='') as handle:
                handle.write(content)
        print('MOCK-OK Odoo %s, %s actions, %s models' % (MAJOR, len(actions), len(info)))
    except Exception as error:
        print('\n'.join('  | ' + line for line in traceback.format_exc(limit=-3).splitlines()))
        fail('%s: %s' % (type(error).__name__, error))
    finally:
        env.cr.rollback()
        del env.cr.commit


main(env)
