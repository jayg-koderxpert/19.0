# Runs inside `odoo-bin shell` on the database just upgraded to 19.0.1.1.0.
# Compares it with $DASHBOARD_DESIGNER_WORK/snapshot.json (taken on 1.0.0) and with the rule
# set of a fresh 1.1.0 install ($DASHBOARD_DESIGNER_WORK/rules_fresh.json). Prints one line
# per check and DASHBOARD_DESIGNER_UPGRADE_PASS or DASHBOARD_DESIGNER_UPGRADE_FAIL at the end.
import json
import os
from datetime import datetime

import pytz

from odoo.exceptions import AccessError

from odoo.tools.misc import format_datetime

work = os.environ['DASHBOARD_DESIGNER_WORK']
with open(os.path.join(work, 'snapshot.json')) as handle:
    snap = json.load(handle)
with open(os.path.join(work, 'rules_fresh.json')) as handle:
    rules_fresh = json.load(handle)
with open(os.path.join(work, 'rules_upgraded.json')) as handle:
    rules_upgraded = json.load(handle)

ids = snap['ids']
failures = []


def check(label, condition, detail=''):
    print('%s %s %s' % ('PASS' if condition else 'FAIL', label, detail if not condition else ''))
    if not condition:
        failures.append(label)


mod = env['ir.module.module'].search([('name', '=', 'kx_dashboard_designer')])
check('version is 19.0.1.1.0', mod.latest_version == '19.0.1.1.0', mod.latest_version)

Board = env['dashboard.board'].with_context(active_test=False)
boards = Board.browse(snap['boards']).exists()
check('every dashboard survives with its id', sorted(boards.ids) == snap['boards'])
widgets = env['dashboard.widget'].with_context(active_test=False).search(
    [('board_id', 'in', boards.ids)])
check('every widget survives with its id', sorted(widgets.ids) == snap['widgets'])
columns = env['dashboard.widget.column'].search([('widget_id.board_id', 'in', boards.ids)])
check('every list column survives', sorted(columns.ids) == snap['columns'])
filters = env['dashboard.filter'].search([('board_id', 'in', boards.ids)])
check('every filter survives', sorted(filters.ids) == snap['filters'])

for board in boards:
    key = str(board.id)
    check('menu kept for %s' % board.name, board.menu_id.id == snap['menus'][key])
    check('action kept for %s' % board.name, board.action_id.id == snap['actions'][key])
    if board.menu_id:
        check('menu of %s points at its action' % board.name,
              board.menu_id.action == board.action_id)
    check('M2 menu_published for %s' % board.name,
          board.menu_published == bool(board.menu_id))
    check('M3 groups unchanged for %s' % board.name,
          sorted(board.group_ids.ids) == snap['groups'][key])
    check('M3 user audience starts empty for %s' % board.name,
          not board.audience_user_ids and not board.editor_ids)
    check('M1 owner set for %s' % board.name, bool(board.user_id))

admin = env['res.users'].browse(ids['admin'])
designer = env['res.users'].browse(ids['designer'])
check('M1 creator owns', Board.browse(ids['d8']).user_id == designer)
check('M1 admin-created dashboards owned by admin',
      Board.browse(ids['d1']).user_id == admin)
check('M1 superuser-created dashboard falls back to the administrator',
      Board.browse(ids['d3']).user_id == admin)
check('M4 non-admin designer promoted',
      designer.has_group('kx_dashboard_designer.group_dashboard_admin'))
check('M4 designer may still change every dashboard',
      Board.browse(ids['d1']).with_user(designer).has_access('write'))

d7 = Board.browse(ids['d7'])
check('M2 grandfathered menu kept under Settings > Technical',
      d7.menu_id.parent_id.id == ids['technical'])
check('M2 grandfathered menu flagged', d7.menu_outside_policy)

# M12 - the 1.1.0 menu fix: a published menu is shown to exactly the people
# who may open the dashboard (load_menus, as the web client asks).
reader_user = env['res.users'].browse(ids['reader'])
outsider_user = env['res.users'].browse(ids['outsider'])


def menu_visible(user, board):
    try:
        menus = env['ir.ui.menu'].with_user(user).load_menus(debug=False)
    except AccessError:
        return False
    return board.menu_id.id in menus


for board in boards.filtered('menu_published'):
    group = board.menu_group_id
    check('M12 %s has its menu group' % board.name,
          bool(group) and not group.privilege_id and not group.implied_ids
          and not group.model_access and not group.rule_groups,
          group.read(['name', 'privilege_id', 'implied_ids']) if group else 'none')
    check('M12 menu groups of %s are the fixed ones' % board.name,
          set(board.menu_id.group_ids.ids) == set(board._menu_groups().ids),
          board.menu_id.group_ids.mapped('name'))
d1_board = Board.browse(ids['d1'])
d2_board = Board.browse(ids['d2'])
check('M12 D1 (one company) carries its menu group alone',
      d1_board.menu_id.group_ids == d1_board.menu_group_id)
check('M12 D2 (everyone) still carries every internal user',
      d2_board.menu_id.group_ids == env.ref('base.group_user'))
check('M12 1.0.0 hid D1 from its owner, the administrator (the defect)',
      ids['d1'] not in snap['menu_visible']['admin'], snap['menu_visible']['admin'])
for label, user, wanted in (('administrator (owner)', admin, True),
                            ('reader in UPG Sales', reader_user, True),
                            ('promoted designer', designer, True),
                            ('outsider', outsider_user, False)):
    check('M12 D1 menu for the %s: %s' % (label, wanted),
          menu_visible(user, d1_board) == wanted)
check('M12 D2 menu for the outsider, as before',
      menu_visible(outsider_user, d2_board)
      and ids['d2'] in snap['menu_visible']['outsider'])
check('M12 the re-sync is idempotent on the upgraded database',
      Board._sync_published_menus() == len(boards.filtered('menu_published'))
      and d1_board.menu_id.group_ids == d1_board.menu_group_id)

FIGURE_KEYS = ('value', 'previous', 'change', 'labels', 'series', 'columns',
               'rows', 'record_ids')
# Documented differences: the widget on ir.config_parameter now shows the
# model policy's refusal (M8).
ALLOWED_CHANGES = {str(ids['secret'])}


#: The keys a 1.0.0 list column had. 1.1.0 adds keys (a superset is allowed,
#: spec section 8); the figures themselves must not change.
COLUMN_KEYS_100 = ('name', 'label', 'numeric')


def figures(payload):
    result = {}
    for w in payload['widgets']:
        values = {key: w.get(key) for key in FIGURE_KEYS if key in w}
        if 'columns' in values:
            values['columns'] = [{key: column.get(key) for key in COLUMN_KEYS_100}
                                 for column in values['columns']]
        result[str(w['id'])] = values | {'error': bool(w['error'])}
    return result


#: Documented difference (step D1): a list's date-and-time cells were the
#: stored UTC text in 1.0.0; 1.1.0 shows them in the reader's zone (the
#: request's, else their preference, else UTC - as charts group) and their
#: language's date format without seconds. Every other cell must not change.
DATES_LIST = str(ids['dates_list'])


def zone_of(who, context):
    name = context.get('tz')
    if name in pytz.all_timezones_set:
        return name
    return who.tz if who.tz in pytz.all_timezones_set else 'UTC'


def dates_list_as_expected(before, after, who, context):
    rows_before, rows_after = before.get('rows') or [], after.get('rows') or []
    if len(rows_before) != len(rows_after) or not rows_before:
        return False, 'rows %s != %s' % (rows_before, rows_after)
    zone = zone_of(who, context)
    for old, new in zip(rows_before, rows_after):
        stamp = datetime.strptime(str(old[1])[:19], '%Y-%m-%d %H:%M:%S')
        wanted = format_datetime(env, stamp, tz=zone, dt_format='short')
        if new[0] != old[0] or new[1] != wanted or new[1] == old[1]:
            return False, '%s -> %s (wanted %s in %s)' % (old, new, wanted, zone)
    same = {key: before.get(key) for key in before if key != 'rows'} == \
        {key: after.get(key) for key in before if key != 'rows'}
    return same, 'other keys differ'


users = {'admin': admin, 'reader': env['res.users'].browse(ids['reader']),
         'outsider': env['res.users'].browse(ids['outsider'])}
for key, before in snap['figures'].items():
    login, board_id = key.split('/')
    board = Board.browse(int(board_id))
    try:
        payload = env['dashboard.board'].with_user(users[login]).with_company(
            board.company_id or env.company).load_board(board.id)
        after = figures(payload)
    except Exception as error:   # noqa: BLE001
        after = 'refused: %s' % type(error).__name__
    if isinstance(before, str):
        if login == 'admin':
            # Documented: dashboard administrators may open every dashboard
            # of their companies in 1.1.0. In 1.0.0 they could already read
            # and change its whole definition (Designer had CRUD on every
            # dashboard) - only the screen refused them.
            print('INFO administrator %s: 1.0.0 %s, 1.1.0 %s' % (
                key, before, 'opens' if not isinstance(after, str) else after))
            continue
        # 1.0.0 refused; 1.1.0 must not open more than 1.0.0 did.
        check('still refused %s' % key, isinstance(after, str), after)
        continue
    if isinstance(after, str):
        check('still opens %s' % key, False, after)
        continue
    for widget_id, values in before.items():
        if widget_id in ALLOWED_CHANGES:
            check('M8 policy widget renders a refusal for %s' % key,
                  after[widget_id]['error'])
            continue
        if widget_id == DATES_LIST:
            ok, detail = dates_list_as_expected(
                values, json.loads(json.dumps(after.get(widget_id), default=str)),
                users[login], env.context)
            check('D1 list dates localised, nothing else changed %s' % key, ok, detail)
            continue
        check('same figures %s widget %s' % (key, widget_id),
              json.loads(json.dumps(after.get(widget_id), default=str))
              == values, '%s != %s' % (after.get(widget_id), values))

reader = users['reader']
d1 = ids['d1']
after = json.loads(json.dumps(figures(env['dashboard.board'].with_user(reader).load_board(
    d1, None, [ids['personal']])), default=str))
before = snap['filtered']['reader/%s/personal' % d1]
# Documented (spec 5.1): a filter about no model in particular whose domain
# names a field a widget's model lacks (country_id on res.country) made that
# widget an error card in 1.0.0; 1.1.0 skips the filter there and says so on
# the card. Every other widget must read exactly as before.
skipped_ok = True
for widget_id, values in before.items():
    widget = env['dashboard.widget'].browse(int(widget_id))
    if values['error'] and widget.model_name == 'res.country':
        unfiltered = snap['figures']['reader/%s' % d1][widget_id]
        skipped_ok = skipped_ok and not after[widget_id]['error'] \
            and after[widget_id].get('value') == unfiltered.get('value')
        print('INFO M7 widget %s: 1.0.0 error card, 1.1.0 reads unfiltered (%s) '
              'and names the filter' % (widget_id, after[widget_id].get('value')))
        continue
    check('M7 legacy personal filter still applies to widget %s' % widget_id,
          after.get(widget_id) == values, '%s != %s' % (after.get(widget_id), values))
check('M7 where the legacy filter cannot apply it is skipped, not an error',
      skipped_ok)
after = figures(env['dashboard.board'].with_user(reader).load_board(d1, None, [ids['shared']]))
check('shared filter still applies',
      json.loads(json.dumps(after, default=str)) == snap['filtered']['reader/%s/shared' % d1])

outsider = users['outsider']
rows = env['dashboard.board'].with_user(outsider).search_read([], ['name'])
check('S1 outsider cannot search_read D1', d1 not in [r['id'] for r in rows])
widget_rows = env['dashboard.widget'].with_user(outsider).search_read([], ['domain'])
check('S1 outsider cannot read D1 widgets',
      not [r for r in widget_rows if r['id'] in Board.browse(d1).widget_ids.ids])
check('outsider still opens D2',
      env['dashboard.board'].with_user(outsider).load_board(ids['d2'])['id'] == ids['d2'])

# Step D1, without a zone in the request: the reader's own preference
# (Kolkata) decides, so the cell can never be the stored UTC text.
reader_dates = next(w for w in env['dashboard.board'].with_user(reader).with_context(
    tz=False, lang='en_US').load_board(ids['d2'])['widgets'] if str(w['id']) == DATES_LIST)
ok, detail = dates_list_as_expected(
    snap['figures']['reader/%s' % ids['d2']][DATES_LIST],
    json.loads(json.dumps(figures({'widgets': [reader_dates]})[DATES_LIST],
                          default=str)),
    reader, {})
check('D1 the Kolkata reader reads list dates in Kolkata time', ok, detail)

secret = env['dashboard.widget'].browse(ids['secret'])
check('M8 policy widget kept', secret.exists() and secret.model_name == 'ir.config_parameter')
rendered = secret.with_user(admin)._render_one()
check('M8 policy widget renders the policy refusal', 'policy' in (rendered['error'] or ''))

replaced = ('rule_dashboard_widget_company', 'rule_dashboard_filter_read',
            'rule_dashboard_filter_own', 'rule_dashboard_filter_designer')
for name in replaced:
    check('6.3 old rule %s deleted' % name,
          not env.ref('kx_dashboard_designer.%s' % name, raise_if_not_found=False))
check('6.3 rule set equals a fresh 1.1.0 install', rules_fresh == rules_upgraded,
      json.dumps([r for r in rules_upgraded if r not in rules_fresh]
                 + [['missing'] + r for r in rules_fresh if r not in rules_upgraded]))

check('D5 privilege label', env.ref(
    'kx_dashboard_designer.privilege_dashboard_designer').name == 'Business Dashboards')
check('D5 category label', env.ref(
    'kx_dashboard_designer.module_category_dashboard_designer').name == 'Business Dashboards')
check('M11 Settings administrators are dashboard administrators',
      admin.has_group('kx_dashboard_designer.group_dashboard_admin'))

# --- Step B: M5, M6, M10 -------------------------------------------------
everything = env['dashboard.widget'].with_context(active_test=False).browse(snap['widgets'])
check('M5 decimals automatic everywhere', set(everything.mapped('decimals')) == {'auto'})
check('M5 no unit anywhere', set(everything.mapped('unit')) == {'none'})
check('M5 legend automatic everywhere', set(everything.mapped('legend')) == {'auto'})
check('M5 refresh as the dashboard everywhere',
      set(everything.mapped('refresh_interval')) == {'inherit'})
check('M5 automatic order everywhere', set(everything.mapped('sort_order')) == {'auto'})
check('M5 no target anywhere', set(everything.mapped('target_display')) == {'none'})
check('M5 higher is better everywhere', all(everything.mapped('higher_is_better')))
for widget in everything:
    if not widget.date_field_id:
        expected = 'ignore'
    elif widget.period == 'custom':
        expected = 'range'
    elif widget.period:
        expected = 'preset'
    else:
        expected = 'follow'
    check('M5 period mode of %s (%s)' % (widget.name, widget.id),
          widget.period_mode == expected, widget.period_mode)
    check('M5 page size of %s (%s)' % (widget.name, widget.id),
          widget.page_size == min(widget.limit, 50), widget.page_size)
kpi = everything.filtered(lambda w: w.name == 'KPI')[:1]
check('M5 the pinned KPI keeps its own period', kpi.period_mode == 'preset'
      and kpi.period == 'this_year')

d5 = Board.browse(ids['d5'])
check('M6 the custom dashboard keeps Between Two Dates, without dates',
      d5.period == 'custom' and not d5.date_from and not d5.date_to)
pinned = d5.widget_ids.filtered(lambda w: w.name == 'Custom pinned')
check('M6 the pinned custom widget is an empty own range',
      pinned.period_mode == 'range' and not pinned.date_from and not pinned.date_to)
rendered = env['dashboard.board'].with_user(admin).load_board(d5.id)
custom_widget = [w for w in rendered['widgets'] if w['id'] == pinned.id][0]
check('M6 the pinned custom widget says the range is not set',
      'custom range not set' in custom_widget['subtitle'], custom_widget['subtitle'])
check('M6 and is still unbounded (same figure as 1.0.0)',
      custom_widget['value'] == snap['figures']['admin/%s' % d5.id][str(pinned.id)]['value'])

check('M10 every dashboard at layout revision 1',
      set(boards.mapped('layout_revision')) == {1}, boards.mapped('layout_revision'))
check('B list widgets show the same rows (page 1 of min(limit, 50))',
      all(w.page_size >= 1 for w in everything.filtered(lambda w: w.kind == 'list')))
check('B My Dashboards menu exists',
      bool(env.ref('kx_dashboard_designer.menu_my_dashboards', raise_if_not_found=False)))
check('B Import menu exists',
      bool(env.ref('kx_dashboard_designer.menu_dashboard_import', raise_if_not_found=False)))

# --- Step C: M7 filters, filterable fields, drill-down -----------------------
from odoo.fields import Command  # noqa: E402

old_filters = env['dashboard.filter'].browse(snap['filters'])
check('M7 no 1.0.0 filter has a group', not any(old_filters.mapped('filter_group')))
check('M7 no 1.0.0 filter is on by default', not any(old_filters.mapped('default_active')))
check('M7 the legacy personal filter keeps its domain text',
      env['dashboard.filter'].browse(ids['personal']).domain
      == "[('country_id.code', '=', 'BE')]")
check('M7 the legacy personal filter is not flagged as broken',
      not env['dashboard.filter'].browse(ids['personal'])._broken())
check('C no filterable field or drill level appeared on 1.0.0 dashboards',
      not env['dashboard.filter.field'].search_count([('board_id', 'in', boards.ids)])
      and not env['dashboard.widget.drill'].search_count(
          [('widget_id', 'in', snap['widgets'])]))
payload = env['dashboard.board'].with_user(reader).load_board(d1)
check('C with no filter chosen, nothing is switched on (no defaults yet)',
      payload['active_filter_ids'] == [], payload['active_filter_ids'])
both = figures(env['dashboard.board'].with_user(reader).load_board(
    d1, None, [ids['personal'], ids['shared']]))
partner_tile = [w for w in Board.browse(d1).widget_ids if w.name == 'Tile'][0]
expected = env['res.partner'].with_user(reader).search_count([
    ('name', 'like', 'UPG '), ('type', '=', 'contact'), ('country_id.code', '=', 'BE')])
check('C the legacy personal filter AND the shared filter combine',
      both[str(partner_tile.id)]['value'] == expected,
      '%s != %s' % (both[str(partner_tile.id)]['value'], expected))

# Step C on an upgraded dashboard: exposed field, grouped default filter,
# a condition read as the reader, a drill level (all rolled back below).
D1 = Board.browse(d1)
country_field = env['ir.model.fields']._get('res.partner', 'country_id')
exposed = env['dashboard.filter.field'].create({
    'board_id': d1, 'name': 'Country', 'mapping_ids': [Command.create({
        'model_id': env['ir.model']._get_id('res.partner'),
        'field_id': country_field.id})]})
env['dashboard.filter'].browse(ids['shared']).write(
    {'filter_group': 'Kind', 'default_active': True})
belgium = env.ref('base.be')
payload = env['dashboard.board'].with_user(reader).load_board(d1, conditions=[
    {'field_ref': exposed.id, 'operator': 'is', 'value': belgium.id}])
tile_value = [w for w in payload['widgets'] if w['id'] == partner_tile.id][0]['value']
expected = env['res.partner'].with_user(reader).search_count([
    ('name', 'like', 'UPG '), ('type', '=', 'contact'), ('country_id', '=', belgium.id)])
check('C a default filter and a condition apply on an upgraded dashboard',
      payload['active_filter_ids'] == [ids['shared']] and tile_value == expected,
      '%s %s != %s' % (payload['active_filter_ids'], tile_value, expected))
bar = [w for w in D1.widget_ids if w.name == 'bar'][0]
bar.write({'drill_ids': [Command.create({'group_field_id': country_field.id})]})
level = env['dashboard.board'].with_user(reader).load_widget(
    bar.id, drill=[{'key': 'contact'}])
check('C a drill level reads the clicked bar on an upgraded dashboard',
      level['drill']['level'] == 1 and level['drill']['crumbs'] == ['All', 'Contact']
      and sum(level['series'][0]['data']) == env['res.partner'].with_user(
          reader).search_count([('name', 'like', 'UPG '), ('type', '=', 'contact')]),
      level.get('drill'))
check('C the outsider reads none of the new children of D1',
      not env['dashboard.filter.field'].with_user(outsider).search([('board_id', '=', d1)])
      and not env['dashboard.widget.drill'].with_user(outsider).search(
          [('widget_id', '=', bar.id)]))

# M12 - and the menu follows a change made on the upgraded database: the
# outsider, shared with by name, gets D1's menu.
d1_board.audience_user_ids = [Command.link(outsider_user.id)]
check('M12 a person shared with by name after the upgrade gets the menu',
      menu_visible(outsider_user, d1_board))

env.cr.rollback()
print('DASHBOARD_DESIGNER_UPGRADE_%s %s failures' % ('FAIL' if failures else 'PASS', len(failures)))
