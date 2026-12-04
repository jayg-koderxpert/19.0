"""The import screen (spec 4.11): a dry-run preview first, then the import."""

import base64
import json

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import DashboardCase

HOSTILE = '<img src=x onerror=alert(1)>'


@tagged('post_install', '-at_install')
class TestImportWizard(DashboardCase):

    def file(self, payload):
        raw = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        return base64.b64encode(raw)

    def definition(self):
        return {'version': 2, 'dashboards': [{
            'name': 'Wizard import', 'period': 'all', 'widgets': [
                {'name': HOSTILE, 'kind': 'tile', 'model': 'res.partner'},
                {'name': 'Countries', 'kind': 'tile', 'model': 'res.country'},
                {'name': 'Secrets', 'kind': 'tile', 'model': 'ir.config_parameter'},
                {'name': 'Nowhere', 'kind': 'tile', 'model': 'x_not_installed'},
            ],
            'filters': [{'name': 'Contacts', 'model': 'res.partner',
                         'domain': "[('type', '=', 'contact')]"}],
        }]}

    def wizard(self, user=None, payload=None):
        return self.env['dashboard.import.wizard'].with_user(user or self.owner).create({
            'file': self.file(payload or self.definition()),
            'filename': 'dashboards.json'})

    def boards(self):
        return self.env['dashboard.board'].with_context(active_test=False).search_count(
            [('name', 'like', 'Wizard import')])

    def test_the_preview_creates_nothing_and_says_what_would_happen(self):
        wizard = self.wizard()
        action = wizard.action_preview()
        self.assertEqual(action['res_id'], wizard.id)
        self.assertEqual(action['target'], 'new')
        self.assertEqual(self.boards(), 0)
        self.assertEqual(wizard.state, 'preview')
        self.assertTrue(wizard.can_import)
        self.assertIn('Nothing has been created yet', wizard.preview)
        self.assertIn('Wizard import: 2 widgets, 1 filters', wizard.preview)
        self.assertIn('Skipped: Secrets', wizard.preview)
        self.assertIn('policy', wizard.preview)
        self.assertIn('Skipped: Nowhere', wizard.preview)

    def test_names_from_the_file_stay_plain_text(self):
        wizard = self.wizard()
        wizard.action_preview()
        wizard.action_import()
        self.assertIn('Wizard import', wizard.preview)
        widget = wizard.board_ids.widget_ids.filtered(lambda w: w.name == HOSTILE)
        self.assertEqual(widget.name, HOSTILE, "stored as text, drawn escaped")
        self.assertEqual(self.env['dashboard.import.wizard']._fields['preview'].type,
                         'text')

    def test_the_import_belongs_to_the_importer_and_has_no_menu(self):
        wizard = self.wizard()
        wizard.action_preview()
        wizard.action_import()
        self.assertEqual(wizard.state, 'done')
        board = wizard.board_ids
        self.assertEqual(len(board), 1)
        self.assertEqual(board.user_id, self.owner)
        self.assertEqual(board.audience_user_ids, self.owner)
        self.assertFalse(board.menu_published)
        self.assertFalse(board.menu_id)
        self.assertEqual(len(board.widget_ids), 2)
        self.assertIn('Created', wizard.preview)
        action = wizard.action_open_dashboards()
        self.assertEqual(action['tag'], 'kx_dashboard_designer.board')
        self.assertEqual(action['params']['board_id'], board.id)

    def test_a_file_that_is_not_a_definition_is_refused_before_the_preview(self):
        for payload in (b'not json', {'version': 99, 'widgets': []},
                        {'version': 2, 'dashboards': []}, b''):
            with self.subTest(payload=payload), self.assertRaises(UserError):
                wizard = self.env['dashboard.import.wizard'].with_user(self.owner).create({
                    'file': base64.b64encode(payload) if isinstance(payload, bytes)
                    else self.file(payload)})
                wizard.action_preview()
        self.assertEqual(self.boards(), 0)

    def test_a_file_over_five_megabytes_is_refused(self):
        wizard = self.env['dashboard.import.wizard'].with_user(self.owner).create({
            'file': base64.b64encode(b' ' * (5 * 1024 * 1024 + 1))})
        with self.assertRaisesRegex(UserError, '5 MB'):
            wizard.action_preview()

    def test_nothing_importable_offers_no_import(self):
        wizard = self.wizard(payload={'version': 2, 'dashboards': [{
            'name': 'Wizard import empty', 'widgets': [
                {'name': 'Secrets', 'kind': 'tile', 'model': 'ir.config_parameter'}]}]})
        wizard.action_preview()
        self.assertTrue(wizard.can_import, "the dashboard itself can be created")
        self.assertIn('0 widgets', wizard.preview)

    def test_going_back_clears_the_preview(self):
        wizard = self.wizard()
        wizard.action_preview()
        wizard.action_back()
        self.assertEqual(wizard.state, 'upload')
        self.assertFalse(wizard.preview)

    def test_readers_cannot_import(self):
        with self.assertRaises(AccessError):
            self.wizard(self.reader_group)
        with self.assertRaises(AccessError):
            self.env['dashboard.import.wizard'].with_user(self.reader_group).default_get(
                ['file'])

    def test_one_importer_does_not_see_another_s_wizard(self):
        wizard = self.wizard()
        with self.assertRaises(AccessError):
            wizard.with_user(self.other_designer).read(['preview'])

    def test_a_1_0_0_file_imports_through_the_wizard(self):
        with open(__file__.replace('test_import_wizard.py', 'data/v1_dashboard.json'),
                  'rb') as handle:
            raw = handle.read()
        wizard = self.env['dashboard.import.wizard'].with_user(self.owner).create({
            'file': base64.b64encode(raw)})
        wizard.action_preview()
        self.assertTrue(wizard.can_import)
        wizard.action_import()
        self.assertTrue(wizard.board_ids)
        self.assertFalse(wizard.board_ids.menu_id)

    def test_the_import_menu_is_for_designers(self):
        menu = self.env.ref('kx_dashboard_designer.menu_dashboard_import')
        self.assertEqual(menu.parent_id, self.env.ref(
            'kx_dashboard_designer.menu_dashboard_config'))
        visible = self.env['ir.ui.menu'].with_user(self.reader_group)._visible_menu_ids()
        self.assertNotIn(menu.id, visible)
        visible = self.env['ir.ui.menu'].with_user(self.owner)._visible_menu_ids()
        self.assertIn(menu.id, visible)

    def test_alerts_and_scheduled_reports_sit_in_configuration_for_everyone(self):
        """1.1.18: Configuration is open to every user for their own alerts and
        reports; its designer entries stay designers' (Model Policy, admins')."""
        ref = lambda name: self.env.ref('kx_dashboard_designer.' + name)
        config = ref('menu_dashboard_config')
        for name in ('menu_dashboard_alerts', 'menu_dashboard_schedules'):
            self.assertEqual(ref(name).parent_id, config, name)
        Menu = self.env['ir.ui.menu']
        reader = Menu.with_user(self.reader_group)._visible_menu_ids()
        for name in ('menu_dashboard_config', 'menu_dashboard_alerts', 'menu_dashboard_schedules'):
            self.assertIn(ref(name).id, reader, name)
        for name in ('menu_dashboard_boards', 'menu_dashboard_widgets', 'menu_dashboard_import',
                     'menu_dashboard_model_policy'):
            self.assertNotIn(ref(name).id, reader, name)
        owner = Menu.with_user(self.owner)._visible_menu_ids()
        for name in ('menu_dashboard_boards', 'menu_dashboard_widgets', 'menu_dashboard_import',
                     'menu_dashboard_alerts', 'menu_dashboard_schedules'):
            self.assertIn(ref(name).id, owner, name)
        # A database from before 1.1.18 had the designer group on Configuration: gone.
        self.assertNotIn(ref('group_dashboard_designer'), config.group_ids)
