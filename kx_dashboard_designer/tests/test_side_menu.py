"""The dashboard screen's own menu (1.1.1): each dashboard's icon, and the
published dashboards the menu lists beside Odoo's own menus."""

import json

from odoo.tests import tagged

from .common import DashboardCase


@tagged('post_install', '-at_install')
class TestSideMenu(DashboardCase):

    def listed(self, user):
        return {entry['id']: entry for entry in
                self.env['dashboard.board'].with_user(user).load_side_menu()['boards']}

    def test_a_new_dashboard_has_the_grid_icon(self):
        board = self.env['dashboard.board'].with_user(self.owner).create({'name': 'Iconless'})
        self.assertEqual(board.icon, 'fa-th-large')

    def test_only_published_dashboards_are_listed(self):
        """An unpublished dashboard has no menu anywhere; the switcher reaches it."""
        self.d2.with_user(self.owner).action_publish_menu()
        listed = self.listed(self.owner)
        self.assertIn(self.d2.id, listed)
        self.assertNotIn(self.d4.id, listed)
        self.assertEqual(listed[self.d2.id]['action_id'], self.d2.action_id.id)

    def test_the_list_follows_the_record_rules(self):
        """The menu never offers a dashboard that then says "not shared with you"."""
        self.d1.with_user(self.owner).action_publish_menu()
        self.d2.with_user(self.owner).action_publish_menu()
        self.assertNotIn(self.d1.id, self.listed(self.outsider))
        self.assertIn(self.d2.id, self.listed(self.outsider))
        self.assertIn(self.d1.id, self.listed(self.reader_group))

    def test_the_icon_is_listed_and_loaded(self):
        self.d2.with_user(self.owner).write({'icon': 'fa-truck'})
        self.d2.with_user(self.owner).action_publish_menu()
        self.assertEqual(self.listed(self.reader_user)[self.d2.id]['icon'], 'fa-truck')
        payload = self.env['dashboard.board'].with_user(self.reader_user).load_board(self.d2.id)
        self.assertEqual(payload['icon'], 'fa-truck')

    def test_the_menu_says_who_may_design(self):
        Board = self.env['dashboard.board']
        self.assertTrue(Board.with_user(self.owner).load_side_menu()['can_design'])
        self.assertFalse(Board.with_user(self.reader_user).load_side_menu()['can_design'])

    def test_the_icon_survives_export_and_import(self):
        self.d2.with_user(self.owner).write({'icon': 'fa-money'})
        definition = self.d2.with_user(self.owner).export_definition()
        self.assertEqual(definition['icon'], 'fa-money')
        report = self.env['dashboard.board'].with_user(self.owner).import_definitions(
            json.dumps(definition))
        imported = self.env['dashboard.board'].browse(report['board_ids'][-1])
        self.assertEqual(imported.icon, 'fa-money')

    def test_an_unknown_or_missing_icon_imports_as_the_default(self):
        """A file from 1.1.0 has no icon; one from a newer version may name an
        icon this one does not know. Neither is worth refusing the file."""
        definition = self.d2.with_user(self.owner).export_definition()
        for icon in (None, 'fa-not-an-icon'):
            entry = dict(definition)
            entry.pop('icon')
            if icon:
                entry['icon'] = icon
            report = self.env['dashboard.board'].with_user(self.owner).import_definitions(
                json.dumps(entry))
            imported = self.env['dashboard.board'].browse(report['board_ids'][-1])
            self.assertEqual(imported.icon, 'fa-th-large')


@tagged('post_install', '-at_install')
class TestAppearanceCleanup(DashboardCase):
    """The browser drops appearance settings of deleted dashboards (1.1.3)."""

    def test_existing_ids_are_returned_and_deleted_ones_are_not(self):
        doomed = self.env['dashboard.board'].with_user(self.owner).create({'name': 'Doomed'})
        doomed_id = doomed.id
        doomed.with_user(self.owner).unlink()
        Board = self.env['dashboard.board'].with_user(self.reader_user)
        self.assertEqual(
            sorted(Board.existing_board_ids([self.d2.id, doomed_id, self.d4.id])),
            sorted([self.d2.id, self.d4.id]))

    def test_a_dashboard_not_shared_with_the_caller_still_exists(self):
        """Not shared is not deleted: the settings wait for it to be shared again."""
        Board = self.env['dashboard.board'].with_user(self.outsider)
        self.assertEqual(Board.existing_board_ids([self.d1.id]), [self.d1.id])

    def test_an_archived_dashboard_still_exists(self):
        self.d2.with_user(self.owner).active = False
        self.assertEqual(
            self.env['dashboard.board'].with_user(self.reader_user).existing_board_ids([self.d2.id]),
            [self.d2.id])

    def test_junk_is_ignored(self):
        Board = self.env['dashboard.board'].with_user(self.reader_user)
        self.assertEqual(Board.existing_board_ids("12"), [])
        self.assertEqual(Board.existing_board_ids([True, -3, "7", None, 0]), [])
