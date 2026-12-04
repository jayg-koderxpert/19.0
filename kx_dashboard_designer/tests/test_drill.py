"""Drill-down and "Open with" (spec 5.2, TEST_PLAN_OUTLINE 2.9).

Up to four levels below a chart's axis, each segment checked like a
click-through, a breadcrumb to go back, the last level opening the records, an
"Open with" action whose id is all the server returns - read as the reader at
every level.
"""

import csv
import io
import json
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.fields import Command
from odoo.tests import HttpCase, tagged

from odoo.addons.kx_dashboard_designer.models import domain_tools

from .common import AmountsFixture, DashboardCase, DashboardFixture


class DrillFixture(DashboardFixture):

    @classmethod
    def setup_drill(cls):
        env = cls.env
        cls.belgium, cls.france = env.ref('base.be'), env.ref('base.fr')
        alpha, beta, gamma = cls.partners
        alpha.country_id = cls.belgium
        beta.country_id = cls.belgium
        gamma.country_id = cls.france
        cls.delta = env['res.partner'].create({
            'name': 'DDX Delta', 'type': 'contact', 'country_id': cls.belgium.id})
        cls.bar = cls.d1.widget_ids.filtered(lambda w: w.name == 'By type')
        cls.bar.write({'drill_ids': [
            Command.create({'sequence': 1, 'group_field_id': cls._field(
                'res.partner', 'country_id').id}),
            Command.create({'sequence': 2, 'group_field_id': cls._field(
                'res.partner', 'name').id, 'kind': 'horizontal_bar'}),
        ]})


class DrillCase(DrillFixture, DashboardCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.setup_drill()

    def load(self, widget, drill=None, user=None, **kwargs):
        return self.env['dashboard.board'].with_user(user or self.reader_group) \
            .load_widget(widget.id, drill=drill, **kwargs)

    def bar_value(self, payload, label):
        return payload['series'][0]['data'][payload['labels'].index(label)]


@tagged('post_install', '-at_install')
class TestDrillDown(DrillCase):

    def test_the_top_level_says_a_click_drills(self):
        top = self.load(self.bar)
        self.assertEqual(top['drill']['level'], 0)
        self.assertEqual(top['drill']['levels'], 3)
        self.assertTrue(top['drill']['can_drill'])
        self.assertEqual(top['drill']['crumbs'], ['All'])
        self.assertEqual(self.bar_value(top, 'Contact'), 3)

    def test_level_two_adds_the_segment_and_sums_to_the_bar(self):
        level = self.load(self.bar, drill=[{'key': 'contact'}])
        self.assertEqual(level['drill']['level'], 1)
        self.assertEqual(level['drill']['crumbs'], ['All', 'Contact'])
        self.assertEqual(level['drill']['path'], [{'key': 'contact'}])
        self.assertEqual(dict(zip(level['labels'], level['series'][0]['data'])),
                         {'Belgium': 2, 'France': 1})
        self.assertEqual(level['keys'], [self.belgium.id, self.france.id])
        self.assertEqual(sum(level['series'][0]['data']), 3, "the Contact bar")

    def test_the_last_level_has_its_own_kind_and_does_not_drill(self):
        level = self.load(self.bar, drill=[{'key': 'contact'}, {'key': self.belgium.id}])
        self.assertEqual(level['drill']['level'], 2)
        self.assertFalse(level['drill']['can_drill'])
        self.assertEqual(level['kind'], 'horizontal_bar')
        self.assertEqual(sorted(level['labels']), ['DDX Alpha', 'DDX Delta'])
        self.assertEqual(level['drill']['crumbs'], ['All', 'Contact', 'Belgium'])

    def test_drilling_up_gives_the_top_level_back(self):
        top = self.load(self.bar)
        again = self.load(self.bar, drill=[])
        for key in ('labels', 'keys', 'series', 'kind'):
            self.assertEqual(again[key], top[key])

    def test_the_last_level_opens_the_records_of_the_segment(self):
        action = self.bar.with_user(self.reader_group).action_open_records(
            drill=[{'key': 'contact'}, {'key': self.belgium.id}],
            segment={'key': 'DDX Alpha'})
        self.assertEqual(action['name'], 'By type - Contact / Belgium / DDX Alpha')
        records = self.env['res.partner'].with_user(self.reader_group).search(
            action['domain'])
        self.assertEqual(records, self.partners[0])
        level_records = self.env['res.partner'].search(
            self.bar.with_user(self.reader_group).action_open_records(
                drill=[{'key': 'contact'}], segment={'key': self.belgium.id})['domain'])
        self.assertEqual(level_records, self.partners[0] | self.delta)

    def test_none_drills_into_no_value(self):
        self.delta.country_id = False
        level = self.load(self.bar, drill=[{'key': 'contact'}, {'key': None}])
        self.assertEqual(level['labels'], ['DDX Delta'])
        self.assertEqual(level['drill']['crumbs'][-1], 'None')

    def test_others_cannot_be_drilled_it_opens_records(self):
        pie = self.env['dashboard.widget'].create({
            'board_id': self.d1.id, 'name': 'Type pie', 'kind': 'pie',
            'model_id': self.partner_model, 'domain': "[('name', 'like', 'DDX ')]",
            'group_field_id': self._field('res.partner', 'type').id, 'limit': 1,
            'drill_ids': [Command.create({'group_field_id': self._field(
                'res.partner', 'country_id').id})]})
        top = self.load(pie)
        self.assertIn({'others': True}, top['keys'])
        drilled = self.load(pie, drill=[{'key': {'others': True}}])
        self.assertTrue(drilled['drill']['reset'])
        self.assertEqual(drilled['drill']['level'], 0)
        with self.assertRaises(UserError):
            pie.with_user(self.reader_group).action_open_records(
                drill=[{'key': {'others': True}}], segment={'key': self.belgium.id})
        action = pie.with_user(self.reader_group).action_open_records(
            segment={'key': {'others': True}})
        self.assertEqual(self.env['res.partner'].search_count(action['domain']), 1)

    def test_a_stale_path_goes_back_to_the_top_with_a_flag(self):
        invoices = self.env['dashboard.filter'].create({
            'board_id': self.d1.id, 'name': 'Invoices', 'model_name': 'res.partner',
            'domain': "[('type', '=', 'invoice')]"})
        level = self.load(self.bar, drill=[{'key': 'contact'}],
                          filter_ids=[invoices.id])
        self.assertTrue(level['drill']['reset'])
        self.assertEqual(level['drill']['level'], 0)
        self.assertEqual(level['labels'], ['Invoice'])

    def test_a_tampered_path_reads_the_top_level_and_is_refused_on_click(self):
        paths = [
            [{'key': 'nonsense'}],
            [{'key': 'contact', 'series_key': 1}],
            [{'key': 'contact'}, {'key': 'Belgium'}],
            [{'key': 'contact'}] * 3,
            [{'key': 'contact', 'domain': "[('id', '>', 0)]"}],
            [{'series_key': 1}],
            ['contact'],
        ]
        for path in paths:
            with self.subTest(path=path):
                payload = self.load(self.bar, drill=path)
                self.assertFalse(payload['error'], payload['error'])
                self.assertEqual(payload['drill']['level'], 0)
                self.assertTrue(payload['drill']['reset'])
                with self.assertRaises(UserError):
                    self.bar.with_user(self.reader_group).action_open_records(
                        drill=path, segment={'key': 'contact'})

    def test_a_refresh_keeps_the_drill_path(self):
        Board = self.env['dashboard.board'].with_user(self.reader_group)
        drills = {str(self.bar.id): [{'key': 'contact'}]}
        refreshed = Board.load_widgets(self.d1.id, [self.bar.id], drills=drills)
        self.assertEqual(refreshed[0]['drill']['level'], 1)
        whole = Board.load_board(self.d1.id, drills=drills)
        entry = next(w for w in whole['widgets'] if w['id'] == self.bar.id)
        self.assertEqual(entry['drill']['level'], 1)
        others = [w for w in whole['widgets'] if w['id'] != self.bar.id]
        self.assertFalse([w for w in others if 'drill' in w])

    def test_every_level_is_read_as_the_viewer(self):
        viewer = self._make_user('dd_viewer_drill', [
            self.env.ref('base.group_user'), self.g_sales])
        self.env['ir.rule'].create({
            'name': 'DD test: dd_viewer_drill sees Belgian contacts only',
            'model_id': self.partner_model,
            'domain_force': "[('country_id.code', '=', 'BE')] "
                            "if user.login == 'dd_viewer_drill' else []",
        })
        level = self.load(self.bar, drill=[{'key': 'contact'}], user=viewer)
        self.assertEqual(level['labels'], ['Belgium'])
        self.assertEqual(self.load(self.bar, drill=[{'key': 'contact'}])['labels'],
                         ['Belgium', 'France'])

    def test_a_removed_drill_field_is_skipped_with_a_notice(self):
        first = self.bar.drill_ids.sorted('sequence')[0]
        self.env.cr.execute("UPDATE dashboard_widget_drill SET group_field_id = NULL "
                            "WHERE id = %s", [first.id])
        first.invalidate_recordset()
        top = self.load(self.bar)
        self.assertTrue(top['drill']['notice'])
        self.assertEqual(top['drill']['levels'], 2)
        level = self.load(self.bar, drill=[{'key': 'contact'}])
        self.assertEqual(sorted(level['labels']), ['DDX Alpha', 'DDX Delta', 'DDX Gamma'])


@tagged('post_install', '-at_install')
class TestDrillDates(DrillCase):

    def test_a_date_drills_year_quarter_month_in_the_reader_s_zone(self):
        self.reader_group.tz = 'Asia/Kolkata'
        created = self._field('res.partner', 'create_date')
        widget = self.env['dashboard.widget'].create({
            'board_id': self.d1.id, 'name': 'By year', 'kind': 'bar',
            'model_id': self.partner_model, 'domain': "[('name', 'like', 'DDX ')]",
            'group_field_id': created.id, 'group_interval': 'year',
            'drill_ids': [
                Command.create({'sequence': 1, 'group_field_id': created.id,
                                'group_interval': 'quarter'}),
                Command.create({'sequence': 2, 'group_field_id': created.id,
                                'group_interval': 'month'}),
            ]})
        # 31 March 20:00 UTC is 1 April 01:30 in Kolkata: Q2, April.
        self.env.cr.execute(
            "UPDATE res_partner SET create_date = '2025-03-31 20:00:00' "
            "WHERE id IN %s", [tuple(self.partners.ids + self.delta.ids)])
        self.env['res.partner'].invalidate_model(['create_date'])
        top = self.load(widget)
        self.assertEqual(top['keys'], ['2025-01-01 00:00:00'])
        quarter = self.load(widget, drill=[{'key': '2025-01-01 00:00:00'}])
        self.assertEqual(quarter['keys'], ['2025-04-01 00:00:00'])
        self.assertEqual(quarter['key_interval'], 'quarter')
        month = self.load(widget, drill=[{'key': '2025-01-01 00:00:00'},
                                         {'key': '2025-04-01 00:00:00'}])
        self.assertEqual(month['keys'], ['2025-04-01 00:00:00'])
        self.assertEqual(month['series'][0]['data'], [4])
        self.assertEqual(month['drill']['crumbs'], ['All', '2025', '2025 Q2'])


@tagged('post_install', '-at_install')
class TestDrillDefinitions(DrillCase):

    def test_a_level_grouping_by_its_parent_s_field_is_refused(self):
        with self.assertRaises(ValidationError):
            self.bar.write({'drill_ids': [Command.create({
                'sequence': 0, 'group_field_id': self._field('res.partner', 'type').id})]})
        with self.assertRaises(ValidationError):
            self.bar.write({'drill_ids': [Command.create({
                'sequence': 1, 'group_field_id': self._field(
                    'res.partner', 'country_id').id})]})

    def test_the_same_date_drills_only_to_a_finer_interval(self):
        created = self._field('res.partner', 'create_date')
        widget = self.env['dashboard.widget'].create({
            'board_id': self.d1.id, 'name': 'By month', 'kind': 'line',
            'model_id': self.partner_model, 'group_field_id': created.id,
            'group_interval': 'month'})
        widget.write({'drill_ids': [Command.create({
            'group_field_id': created.id, 'group_interval': 'day'})]})
        for interval in ('month', 'year'):
            with self.subTest(interval=interval):
                with self.assertRaises(ValidationError):
                    with self.env.cr.savepoint():
                        widget.write({'drill_ids': [Command.create({
                            'sequence': 0, 'group_field_id': created.id,
                            'group_interval': interval})]})

    def test_levels_are_charts_only_four_at_most_and_checked(self):
        Drill = self.env['dashboard.widget.drill']
        tile = self.d1.widget_ids.filtered(lambda w: w.kind == 'tile')[:1]
        bad = [
            {'widget_id': tile.id, 'group_field_id': self._field('res.partner', 'type').id},
            {'widget_id': self.bar.id, 'group_field_id': False},
            {'widget_id': self.bar.id,
             'group_field_id': self._field('res.country', 'name').id},
            {'widget_id': self.bar.id,
             'group_field_id': self._field('res.partner', 'display_name').id},
            {'widget_id': self.bar.id, 'limit': 0, 'sequence': 9,
             'group_field_id': self._field('res.partner', 'email').id},
        ]
        for index, values in enumerate(bad):
            with self.subTest(index=index):
                with self.assertRaises(ValidationError):
                    with self.env.cr.savepoint():
                        Drill.create(values)
        Drill.create([{'widget_id': self.bar.id, 'sequence': 10 + index,
                       'group_field_id': self._field('res.partner', name).id}
                      for index, name in enumerate(('email', 'city'))])
        with self.assertRaises(ValidationError):
            Drill.create({'widget_id': self.bar.id, 'sequence': 20,
                          'group_field_id': self._field('res.partner', 'zip').id})

    def test_who_may_change_drill_levels(self):
        Drill = self.env['dashboard.widget.drill']
        for user in (self.owner, self.editor, self.dd_admin):
            with self.subTest(user=user.login):
                line = Drill.with_user(user).create({
                    'widget_id': self.bar.id, 'sequence': 30,
                    'group_field_id': self._field('res.partner', 'email').id})
                line.write({'limit': 5})
                line.unlink()
        level = self.bar.drill_ids[:1]
        for user in (self.other_designer, self.reader_group, self.outsider):
            with self.subTest(user=user.login):
                with self.assertRaises(AccessError):
                    Drill.with_user(user).create({
                        'widget_id': self.bar.id, 'sequence': 30,
                        'group_field_id': self._field('res.partner', 'email').id})
                with self.assertRaises(AccessError):
                    level.with_user(user).write({'limit': 3})
        self.assertFalse(Drill.with_user(self.outsider).search(
            [('widget_id', '=', self.bar.id)]))
        self.assertEqual(len(Drill.with_user(self.reader_user).search(
            [('widget_id', '=', self.bar.id)])), 2)

    def test_a_copy_and_a_file_keep_the_levels(self):
        copy = self.bar.with_user(self.owner).copy()
        self.assertEqual(copy.drill_ids.mapped('group_field_id.name'),
                         ['country_id', 'name'])
        entry = self.bar.with_user(self.owner)._export_definition()
        self.assertEqual([level['field'] for level in entry['drill_levels']],
                         ['country_id', 'name'])
        values = self.env['dashboard.widget'].with_user(self.owner)._import_values(
            entry, self.d2)
        widget = self.env['dashboard.widget'].with_user(self.owner).create(values)
        self.assertEqual(widget.drill_ids.mapped('kind'), [False, 'horizontal_bar'])


@tagged('post_install', '-at_install')
class TestDrillHours(AmountsFixture, DashboardCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.setup_amounts()

    def test_hours_are_for_dates_with_a_time(self):
        widget = self.env['dashboard.widget'].create({
            'board_id': self.d2.id, 'name': 'Amounts by kind', 'kind': 'bar',
            'model_id': self.amount_model.id,
            'group_field_id': self.amount_field('x_kind').id})
        with self.assertRaises(ValidationError):
            widget.write({'drill_ids': [Command.create({
                'group_field_id': self.amount_field('x_day').id,
                'group_interval': 'hour'})]})
        widget.write({'drill_ids': [Command.create({
            'group_field_id': self.amount_field('x_day').id,
            'group_interval': 'day'})]})
        self.assertEqual(widget.drill_ids.field_type, 'date')


@tagged('post_install', '-at_install')
class TestOpenWith(DrillCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Action = cls.env['ir.actions.act_window']
        cls.partner_action = Action.create({
            'name': 'DD contacts board', 'res_model': 'res.partner',
            'context': "{'drill_marker': uid, 'search_default_customer': 1}"})
        cls.sales_action = Action.create({
            'name': 'DD sales-only contacts', 'res_model': 'res.partner',
            'group_ids': [Command.set([cls.g_sales.id])]})
        cls.country_action = Action.create({
            'name': 'DD countries', 'res_model': 'res.country'})

    def test_an_action_on_another_model_is_refused(self):
        with self.assertRaises(ValidationError):
            self.bar.with_user(self.owner).open_action_id = self.country_action

    def test_a_designer_chooses_only_actions_they_may_use(self):
        with self.assertRaises(AccessError):
            self.bar.with_user(self.owner).open_action_id = self.sales_action
        self.bar.with_user(self.owner).open_action_id = self.partner_action
        offered = self.env['dashboard.widget'].with_user(self.owner).picker_actions(
            'res.partner')
        ids = [entry['id'] for entry in offered]
        self.assertIn(self.partner_action.id, ids)
        self.assertNotIn(self.sales_action.id, ids)
        with self.assertRaises(AccessError):
            self.env['dashboard.widget'].with_user(self.reader_group).picker_actions(
                'res.partner')

    def test_the_server_returns_the_action_id_and_evaluates_no_context(self):
        self.bar.open_action_id = self.partner_action
        seen = []
        real = domain_tools.safe_eval

        def recording(expression, *args, **kwargs):
            seen.append(expression)
            return real(expression, *args, **kwargs)

        with patch.object(domain_tools, 'safe_eval', side_effect=recording):
            action = self.bar.with_user(self.reader_group).action_open_records(
                drill=[{'key': 'contact'}], segment={'key': self.belgium.id})
        self.assertEqual(action['dashboard_designer_open_with'], self.partner_action.id)
        self.assertNotIn('context', action)
        self.assertFalse([text for text in seen if 'drill_marker' in str(text)])
        records = self.env['res.partner'].search(action['domain'])
        self.assertEqual(records, self.partners[0] | self.delta)

    def test_a_reader_who_may_not_use_the_action_gets_the_plain_list(self):
        self.bar.open_action_id = self.sales_action
        for user, expected in ((self.reader_group, True), (self.reader_user, False)):
            with self.subTest(user=user.login):
                action = self.bar.with_user(user).action_open_records(
                    segment={'key': 'contact'})
                self.assertEqual('dashboard_designer_open_with' in action, expected)

    def test_a_file_names_the_action_by_its_external_id(self):
        core = self.env.ref('base.action_partner_form')
        self.bar.open_action_id = core
        entry = self.bar.with_user(self.owner)._export_definition()
        self.assertEqual(entry['open_action'], 'base.action_partner_form')
        values = self.env['dashboard.widget'].with_user(self.owner)._import_values(
            entry, self.d2)
        self.assertEqual(values['open_action_id'], core.id)
        warnings = []
        entry['open_action'] = 'base.action_country'
        values = self.env['dashboard.widget'].with_user(self.owner)._import_values(
            entry, self.d2, warnings=warnings)
        self.assertFalse(values['open_action_id'])
        self.assertTrue(warnings)


@tagged('post_install', '-at_install')
class TestDrillExport(DrillFixture, HttpCase):
    """The data exports export the level the reader is on."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.setup_dashboard_fixture()
        cls.setup_drill()

    def test_the_csv_is_the_current_level(self):
        self.authenticate('dd_reader_group', 'dd_reader_group')
        response = self.url_open('/kx_dashboard_designer/export/csv', params={
            'widget_id': self.bar.id, 'filter_ids': '[]',
            'drill': json.dumps([{'key': 'contact'}])})
        self.assertEqual(response.status_code, 200)
        rows = list(csv.reader(io.StringIO(response.content.decode('utf-8-sig'))))
        self.assertEqual(rows[0][0], 'Country')
        self.assertEqual({row[0]: row[1] for row in rows[1:]},
                         {'Belgium': '2', 'France': '1'})

    def test_the_csv_carries_conditions(self):
        self.authenticate('dd_reader_group', 'dd_reader_group')
        response = self.url_open('/kx_dashboard_designer/export/csv', params={
            'widget_id': self.bar.id, 'filter_ids': '[]',
            'conditions': json.dumps([{'field_ref': self.d1_type_field.id,
                                       'operator': 'is', 'value': 'invoice'}])})
        rows = list(csv.reader(io.StringIO(response.content.decode('utf-8-sig'))))
        self.assertEqual([row[0] for row in rows[1:]], ['Invoice'])

    def test_an_outsider_exports_nothing_of_d1(self):
        self.authenticate('dd_outsider', 'dd_outsider')
        response = self.url_open('/kx_dashboard_designer/export/csv', params={
            'widget_id': self.bar.id, 'filter_ids': '[]',
            'drill': json.dumps([{'key': 'contact'}])})
        self.assertNotEqual(response.status_code, 200)
