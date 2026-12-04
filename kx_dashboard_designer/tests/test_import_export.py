"""Import is data only and validated; export is for editors (S5, S8, B8, B11)."""

import json
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tools import file_open

from odoo.addons.kx_dashboard_designer.models.dashboard_board import DashboardBoard

from .common import DashboardCase


def v1_file():
    with file_open('kx_dashboard_designer/tests/data/v1_dashboard.json') as handle:
        return handle.read()


@tagged('post_install', '-at_install')
class TestImport(DashboardCase):

    def importer(self, user=None):
        return self.env['dashboard.board'].with_user(user or self.owner)

    def test_a_1_0_0_file_imports_without_its_menu(self):
        report = self.importer().import_definitions(v1_file())
        self.assertFalse(report['skipped'], report['skipped'])
        board = self.env['dashboard.board'].browse(report['board_ids'])
        self.assertEqual(len(board), 1)
        self.assertEqual(len(board.widget_ids), 3)
        self.assertEqual(len(board.filter_ids), 1)
        self.assertEqual(board.period, 'this_year')
        self.assertFalse(board.menu_id or board.menu_published or board.menu_name)
        self.assertEqual(board.user_id, self.owner)
        # Decision D2: owner only until shared.
        self.assertEqual(board.audience_user_ids, self.owner)
        self.assertFalse(board.group_ids)
        self.assertEqual(board.company_id, self.env.company)
        self.env['dashboard.board'].with_user(self.owner).load_board(board.id)
        with self.assertRaises(AccessError):
            board.with_user(self.reader_group).read(['name'])

    def test_a_2_0_file_with_three_dashboards_imports_them_all(self):
        exported = self.env['dashboard.board'].browse(
            [self.d1.id, self.d2.id, self.d3.id]).export_definitions()
        self.assertEqual(exported['version'], 2)
        self.assertEqual(len(exported['dashboards']), 3)
        report = self.importer().import_definitions(json.dumps(exported))
        self.assertEqual(len(report['board_ids']), 3)
        self.assertFalse(report['skipped'])
        for entry in report['dashboards']:
            self.assertEqual(entry['widgets'], 4)

    def test_a_newer_version_is_refused(self):
        for version in (99, 3):
            with self.subTest(version=version), self.assertRaises(UserError) as caught:
                self.importer().import_definitions({'version': version, 'widgets': []})
            self.assertIn('newer version', str(caught.exception))
        for bad in ({'widgets': []}, {'version': 'two', 'widgets': []},
                    {'version': 0, 'widgets': []}):
            with self.subTest(bad=bad), self.assertRaises(UserError):
                self.importer().import_definitions(bad)

    def test_size_dashboard_and_widget_caps(self):
        huge = json.dumps({'version': 2, 'name': 'x' * (5 * 1024 * 1024),
                           'widgets': []})
        with self.assertRaises(UserError):
            self.importer().import_definitions(huge)
        many = {'version': 2, 'dashboards': [
            {'name': 'D%s' % index, 'widgets': []} for index in range(21)]}
        with self.assertRaises(UserError):
            self.importer().import_definitions(many)
        crowded = {'version': 2, 'name': 'Crowded', 'widgets': [
            {'name': 'W%s' % index, 'kind': 'tile', 'model': 'res.partner'}
            for index in range(61)]}
        with self.assertRaises(UserError):
            self.importer().import_definitions(crowded)
        self.assertFalse(self.env['dashboard.board'].search([('name', '=', 'Crowded')]))

    def test_a_bad_value_skips_its_widget_and_the_rest_imports(self):
        definition = {'version': 2, 'name': 'Mixed', 'widgets': [
            {'name': 'Good', 'kind': 'tile', 'model': 'res.partner'},
            {'name': 'Nonsense kind', 'kind': 'nonsense', 'model': 'res.partner'},
            {'name': 'Bad measure', 'kind': 'tile', 'measure': 'median',
             'model': 'res.partner'},
            {'name': 'Bad colour', 'kind': 'tile', 'colour': 'neon',
             'model': 'res.partner'},
            {'name': 'Bad limit', 'kind': 'tile', 'limit': 'many',
             'model': 'res.partner'},
            {'name': 'No model', 'kind': 'tile', 'model': 'not.installed.here'},
            {'name': 'No field', 'kind': 'bar', 'model': 'res.partner',
             'group_field': 'no_such_field'},
            {'name': 'Bad icon', 'kind': 'tile', 'model': 'res.partner',
             'icon': 'fa-x position-fixed'},
            {'name': 'Bad domain', 'kind': 'tile', 'model': 'res.partner',
             'domain': "[('nope', '=', 1)]"},
            'not even a widget',
        ]}
        report = self.importer().import_definitions(definition)
        board = self.env['dashboard.board'].browse(report['board_ids'])
        self.assertEqual(board.widget_ids.mapped('name'), ['Good'])
        self.assertEqual(len(report['skipped']), 9)
        for name in ('Nonsense kind', 'Bad measure', 'No model', 'No field',
                     'Bad domain'):
            self.assertTrue([line for line in report['skipped'] if name in line],
                            name)
        self.assertTrue(report['lines'])

    def test_code_in_the_file_stays_inert(self):
        payload = "__import__('os').system('touch /tmp/dashboard_designer_pwned')"
        definition = {'version': 2, 'name': payload, 'note': payload, 'widgets': [
            {'name': payload, 'kind': 'tile', 'model': 'res.partner'},
            {'name': 'Coded domain', 'kind': 'tile', 'model': 'res.partner',
             'domain': payload},
        ], 'filters': [{'name': payload, 'domain': payload}]}
        report = self.importer().import_definitions(definition)
        board = self.env['dashboard.board'].browse(report['board_ids'])
        self.assertEqual(board.name, payload)
        self.assertEqual(board.widget_ids.name, payload)
        self.assertEqual(len(report['skipped']), 1)
        self.assertFalse(board.filter_ids)
        import os
        self.assertFalse(os.path.exists('/tmp/dashboard_designer_pwned'))

    def test_a_dry_run_creates_nothing(self):
        before = self.env['dashboard.board'].search_count([])
        report = self.importer().import_definitions(v1_file(), dry_run=True)
        self.assertEqual(report['dashboards'][0]['widgets'], 3)
        self.assertFalse(report['board_ids'])
        self.assertEqual(self.env['dashboard.board'].search_count([]), before)

    def test_all_or_nothing(self):
        """A dashboard that fails rolls the whole file back."""
        exported = self.env['dashboard.board'].browse(
            [self.d1.id, self.d2.id]).export_definitions()
        original = DashboardBoard._import_one
        calls = []

        def second_fails(board_model, entry, report):
            calls.append(entry['name'])
            if len(calls) == 2:
                raise UserError("the second dashboard is broken")
            return original(board_model, entry, report)

        before = self.env['dashboard.board'].search_count([])
        with patch.object(DashboardBoard, '_import_one', second_fails), \
                self.assertRaises(UserError):
            self.importer().import_definitions(exported)
        self.assertEqual(self.env['dashboard.board'].search_count([]), before)

    def test_importing_twice_renames_and_an_invisible_name_is_avoided(self):
        """A name the importer cannot see (another team's dashboard) is found
        by the unique constraint, not by reading it with sudo."""
        hidden = self.env['dashboard.board'].create({
            'name': 'Hidden name', 'user_id': self.other_designer.id,
            'audience_user_ids': [(6, 0, [self.other_designer.id])]})
        self.assertFalse(hidden.with_user(self.owner).search(
            [('name', '=', 'Hidden name')]))
        definition = {'version': 2, 'name': 'Hidden name', 'widgets': []}
        first = self.importer().import_definitions(definition)
        second = self.importer().import_definitions(definition)
        names = self.env['dashboard.board'].browse(
            first['board_ids'] + second['board_ids']).mapped('name')
        self.assertEqual(names, ['Hidden name (2)', 'Hidden name (3)'])

    def test_readers_cannot_import(self):
        with self.assertRaises(AccessError):
            self.importer(self.reader_group).import_definitions(v1_file())


@tagged('post_install', '-at_install')
class TestExport(DashboardCase):

    def test_the_export_carries_no_audience_owner_company_or_menu(self):
        self.d1.action_publish_menu()
        exported = self.d1.with_user(self.owner).export_definitions()
        text = json.dumps(exported)
        for key in ('group_ids', 'audience', 'user_id', 'editor', 'company',
                    'menu_name', 'menu_sequence', 'menu_id', 'parent_menu'):
            self.assertNotIn('"%s' % key, text, key)
        self.assertEqual(exported['version'], 2)
        self.assertEqual(exported['dashboards'][0]['widgets'][0]['model'],
                         'res.partner')

    def test_personal_filters_are_not_exported(self):
        exported = self.d1.export_definition()
        self.assertEqual([entry['name'] for entry in exported['filters']],
                         [self.d1_shared_filter.name])

    def test_only_editors_export_a_definition(self):
        """S8: reading a dashboard is not the right to take its design away."""
        for user in (self.owner, self.editor, self.dd_admin):
            self.d1.with_user(user).export_definition()
        for user in (self.reader_group, self.reader_user, self.other_designer,
                     self.outsider):
            with self.subTest(user=user.login), self.assertRaises(AccessError):
                self.d1.with_user(user).export_definition()

    def test_the_reader_payload_hides_the_editor_controls(self):
        payload = self.env['dashboard.board'].with_user(self.reader_group).load_board(
            self.d1.id)
        self.assertFalse(payload['can_edit'])
        self.assertFalse(payload['can_design'])
        payload = self.env['dashboard.board'].with_user(self.editor).load_board(
            self.d1.id)
        self.assertTrue(payload['can_edit'])
        payload = self.env['dashboard.board'].with_user(self.other_designer).load_board(
            self.d2.id)
        self.assertFalse(payload['can_edit'])


@tagged('post_install', '-at_install')
class TestMultiExport(DashboardCase):
    """X1: several dashboards, one file, from the list."""

    def test_the_list_exports_the_selected_dashboards_in_one_file(self):
        boards = (self.d1 | self.d2).with_user(self.owner)
        action = boards.action_export_definitions()
        self.assertEqual(action['type'], 'ir.actions.act_url')
        self.assertEqual(action['target'], 'download')
        self.assertTrue(action['url'].endswith('board_ids=%s,%s' % (self.d1.id, self.d2.id)))
        payload = boards.export_definitions()
        self.assertEqual(payload['version'], 2)
        self.assertEqual([entry['name'] for entry in payload['dashboards']],
                         [self.d1.name, self.d2.name])

    def test_only_who_may_change_every_one_of_them(self):
        with self.assertRaises(AccessError):
            (self.d1 | self.d2).with_user(self.other_designer).action_export_definitions()
        with self.assertRaises(AccessError):
            self.d2.with_user(self.reader_group).action_export_definitions()

    def test_the_list_offers_the_button_to_designers(self):
        arch = self.env.ref('kx_dashboard_designer.dashboard_board_view_list').arch_db
        self.assertIn('action_export_definitions', arch)
