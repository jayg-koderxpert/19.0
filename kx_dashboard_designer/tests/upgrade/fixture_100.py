# Runs inside `odoo-bin shell` against a database with kx_dashboard_designer
# 19.0.1.0.0 installed. Builds the upgrade fixture through the 1.0.0 API and
# writes a snapshot of ids and figures to $DASHBOARD_DESIGNER_WORK/snapshot.json.
# (Not a test module: odoo-bin shell feeds it `env`.)
import json
import os

from odoo.fields import Command

work = os.environ['DASHBOARD_DESIGNER_WORK']
mod = env['ir.module.module'].search([('name', '=', 'kx_dashboard_designer')])
assert mod.latest_version == '19.0.1.0.0', mod.latest_version

group_user = env.ref('base.group_user')
designer_group = env.ref('kx_dashboard_designer.group_dashboard_designer')
admin = env.ref('base.user_admin')
sales = env['res.groups'].create({'name': 'UPG Sales'})
company_b = env['res.company'].create({'name': 'UPG Company B'})


def user(login, groups):
    return env['res.users'].with_context(no_reset_password=True).create({
        'name': login, 'login': login, 'password': login,
        'group_ids': [Command.set([g.id for g in groups])]})


reader = user('upg_reader', [group_user, sales])
outsider = user('upg_outsider', [group_user])
designer = user('upg_designer', [designer_group])

env['res.partner'].create([
    {'name': 'UPG Alpha', 'type': 'contact', 'country_id': env.ref('base.be').id,
     'partner_latitude': 4.5},
    {'name': 'UPG Beta', 'type': 'invoice', 'country_id': env.ref('base.fr').id,
     'partner_latitude': 1.5},
    {'name': 'UPG Gamma', 'type': 'contact', 'partner_latitude': -2},
    {'name': 'UPG Delta', 'type': 'delivery', 'country_id': env.ref('base.be').id},
])

Board = env['dashboard.board'].with_user(admin)
Widget = env['dashboard.widget'].with_user(admin)
field = env['ir.model.fields']._get
partner = env['ir.model']._get_id('res.partner')
country = env['ir.model']._get_id('res.country')
upg = "[('name', 'like', 'UPG ')]"

d1 = Board.create({'name': 'UPG D1 Restricted', 'group_ids': [Command.set([sales.id])]})
d2 = Board.create({'name': 'UPG D2 Open'})
# Created as the superuser (OdooBot, inactive): M1 must fall back to the
# administrator for its owner.
d3 = env['dashboard.board'].create({'name': 'UPG D3 Company B',
                                    'company_id': company_b.id})
d5 = Board.create({'name': 'UPG D5 Custom', 'period': 'custom'})
d6 = Board.create({'name': 'UPG D6 Archived'})
d7 = Board.create({'name': 'UPG D7 Technical menu',
                   'parent_menu_id': env.ref('base.menu_custom').id})
d8 = env['dashboard.board'].with_user(designer).create({'name': 'UPG D8 By designer'})
d6.active = False

kinds = ['bar', 'horizontal_bar', 'line', 'area', 'pie', 'doughnut', 'polar',
         'radar', 'scatter']
for board in (d1, d2):
    Widget.create({'board_id': board.id, 'name': 'Tile', 'kind': 'tile',
                   'model_id': partner, 'domain': upg})
    Widget.create({'board_id': board.id, 'name': 'KPI', 'kind': 'kpi',
                   'model_id': partner, 'domain': upg, 'compare': True,
                   'date_field_id': field('res.partner', 'create_date').id,
                   'period': 'this_year'})
    Widget.create({'board_id': board.id, 'name': 'Average latitude', 'kind': 'tile',
                   'model_id': partner, 'domain': upg, 'measure': 'avg',
                   'measure_field_id': field('res.partner', 'partner_latitude').id})
    for kind in kinds:
        Widget.create({'board_id': board.id, 'name': kind, 'kind': kind,
                       'model_id': partner, 'domain': upg,
                       'group_field_id': field('res.partner', 'type').id})
    Widget.create({'board_id': board.id, 'name': 'Split', 'kind': 'bar',
                   'model_id': partner, 'domain': upg,
                   'group_field_id': field('res.partner', 'type').id,
                   'sub_group_field_id': field('res.partner', 'country_id').id})
    Widget.create({'board_id': board.id, 'name': 'Countries', 'kind': 'tile',
                   'model_id': country})
    Widget.create({'board_id': board.id, 'name': 'List', 'kind': 'list',
                   'model_id': partner, 'domain': upg, 'limit': 10,
                   'column_ids': [
                       Command.create({'field_id': field('res.partner', 'name').id}),
                       Command.create({'field_id': field('res.partner', 'type').id}),
                       Command.create({'field_id': field('res.partner', 'country_id').id}),
                   ]})
# Step D1: a list with a date-and-time column. 1.0.0 printed the stored UTC
# text; 1.1.0 prints it in the reader's zone and language format. The reader
# lives in Kolkata (UTC+5:30), so the two can never coincide.
reader.tz = 'Asia/Kolkata'
dates_list = Widget.create({
    'board_id': d2.id, 'name': 'List dates', 'kind': 'list', 'model_id': partner,
    'domain': upg, 'limit': 10,
    'column_ids': [
        Command.create({'field_id': field('res.partner', 'name').id}),
        Command.create({'field_id': field('res.partner', 'create_date').id}),
    ]})
Widget.create({'board_id': d5.id, 'name': 'Custom pinned', 'kind': 'tile',
               'model_id': partner, 'domain': upg, 'period': 'custom',
               'date_field_id': field('res.partner', 'create_date').id})
env['dashboard.widget'].create({'board_id': d3.id, 'name': 'B tile', 'kind': 'tile',
                                'model_id': partner, 'domain': upg})
Widget.create({'board_id': d6.id, 'name': 'Archived tile', 'kind': 'tile',
               'model_id': partner})
Widget.create({'board_id': d8.id, 'name': 'Designer tile', 'kind': 'tile',
               'model_id': partner, 'domain': upg})
# 1.1.0's policy refuses this model; 1.0.0 accepted it through the ORM.
secret = Widget.create({'board_id': d2.id, 'name': 'System parameters',
                        'kind': 'tile',
                        'model_id': env['ir.model']._get_id('ir.config_parameter')})

shared = env['dashboard.filter'].create({
    'board_id': d1.id, 'name': 'Contacts', 'model_name': 'res.partner',
    'domain': "[('type', '=', 'contact')]"})
personal = env['dashboard.filter'].browse(env['dashboard.filter'].with_user(
    reader).save_personal(d1.id, 'Mine', "[('country_id.code', '=', 'BE')]"))

FIGURE_KEYS = ('value', 'previous', 'change', 'labels', 'series', 'columns',
               'rows', 'record_ids')


def figures(payload):
    return {str(w['id']): {key: w.get(key) for key in FIGURE_KEYS if key in w}
            | {'error': bool(w['error'])} for w in payload['widgets']}


boards = env['dashboard.board'].with_context(active_test=False).search(
    [('name', 'like', 'UPG ')])
snapshot = {'figures': {}, 'filtered': {}}
for login, who in (('admin', admin), ('reader', reader), ('outsider', outsider)):
    for board in boards:
        key = '%s/%s' % (login, board.id)
        try:
            payload = env['dashboard.board'].with_user(who).with_company(
                board.company_id or env.company).load_board(board.id)
        except Exception as error:   # noqa: BLE001
            snapshot['figures'][key] = 'refused: %s' % type(error).__name__
        else:
            snapshot['figures'][key] = figures(payload)
snapshot['filtered']['reader/%s/personal' % d1.id] = figures(
    env['dashboard.board'].with_user(reader).load_board(d1.id, None, [personal.id]))
snapshot['filtered']['reader/%s/shared' % d1.id] = figures(
    env['dashboard.board'].with_user(reader).load_board(d1.id, None, [shared.id]))

# Which dashboard menus each user gets from the web client in 1.0.0. The
# administrator owns D1 but is not in UPG Sales, so does not get D1's menu:
# the defect the 1.1.0 menu fix repairs.
snapshot['menu_visible'] = {}
for login, who in (('admin', admin), ('reader', reader), ('outsider', outsider),
                   ('designer', designer)):
    menus = env['ir.ui.menu'].with_user(who).load_menus(debug=False)
    snapshot['menu_visible'][login] = sorted(
        board.id for board in boards if board.menu_id.id in menus)

everything = boards.with_context(active_test=False)
snapshot.update({
    'boards': sorted(everything.ids),
    'widgets': sorted(env['dashboard.widget'].with_context(active_test=False).search(
        [('board_id', 'in', everything.ids)]).ids),
    'columns': sorted(env['dashboard.widget.column'].search(
        [('widget_id.board_id', 'in', everything.ids)]).ids),
    'filters': sorted(env['dashboard.filter'].search(
        [('board_id', 'in', everything.ids)]).ids),
    'menus': {str(b.id): b.menu_id.id for b in everything},
    'actions': {str(b.id): b.action_id.id for b in everything},
    'groups': {str(b.id): sorted(b.group_ids.ids) for b in everything},
    'create_uid': {str(b.id): b.create_uid.id for b in everything},
    'ids': {'d1': d1.id, 'd2': d2.id, 'd3': d3.id, 'd5': d5.id, 'd6': d6.id,
            'd7': d7.id, 'd8': d8.id, 'secret': secret.id, 'personal': personal.id,
            'dates_list': dates_list.id,
            'shared': shared.id, 'admin': admin.id, 'reader': reader.id,
            'outsider': outsider.id, 'designer': designer.id,
            'technical': env.ref('base.menu_custom').id},
    'rules_100': sorted(env['ir.model.data'].search([
        ('module', '=', 'kx_dashboard_designer'), ('model', '=', 'ir.rule')]).mapped('name')),
})
with open(os.path.join(work, 'snapshot.json'), 'w') as handle:
    json.dump(snapshot, handle, indent=1, sort_keys=True, default=str)
env.cr.commit()
print('DASHBOARD_DESIGNER_FIXTURE_OK boards=%s widgets=%s' % (len(snapshot['boards']),
                                                 len(snapshot['widgets'])))
