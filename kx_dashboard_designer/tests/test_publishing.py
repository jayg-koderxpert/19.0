"""Menu publication (S3, B7): explicit, guarded, never a side effect."""

import json

from odoo.exceptions import AccessError
from odoo.fields import Command
from odoo.tests import tagged

from .common import DashboardCase


@tagged('post_install', '-at_install')
class TestPublishing(DashboardCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.root = cls.env.ref('kx_dashboard_designer.menu_dashboard_root')
        cls.settings = cls.env.ref('base.menu_administration')
        cls.technical = cls.env.ref('base.menu_custom')

    def test_creating_a_dashboard_creates_no_menu_and_no_action(self):
        board = self.env['dashboard.board'].with_user(self.owner).create(
            {'name': 'Fresh', 'menu_name': 'Fresh'})
        self.assertFalse(board.menu_id)
        self.assertFalse(board.action_id)
        self.assertFalse(board.menu_published)
        self.assertFalse(self.env['ir.ui.menu'].search([('name', '=', 'Fresh')]))

    def test_the_owner_publishes_under_the_app_root(self):
        self.d1.with_user(self.owner).action_publish_menu()
        self.assertTrue(self.d1.menu_published)
        self.assertEqual(self.d1.menu_id.parent_id, self.root)
        # [changed in 1.1.0 menu fix] D1 belongs to company A, so its menu
        # carries its own menu group alone, listing everyone who may open it
        # there (was: the audience group G_sales only).
        self.assertEqual(self.d1.menu_id.group_ids, self.d1.menu_group_id)
        self.assertIn(self.reader_group, self.d1.menu_group_id.user_ids)
        self.assertEqual(self.d1.action_id.tag, 'kx_dashboard_designer.board')
        self.assertEqual(self.d1.menu_id.action, self.d1.action_id)

    def test_an_editor_publishes_too(self):
        self.d1.with_user(self.editor).action_publish_menu()
        self.assertTrue(self.d1.menu_id)

    def test_an_empty_audience_gives_the_menu_to_every_employee(self):
        self.d2.with_user(self.owner).action_publish_menu()
        self.assertEqual(self.d2.menu_id.group_ids, self.env.ref('base.group_user'))

    def test_a_designer_cannot_choose_another_parent(self):
        with self.assertRaises(AccessError):
            self.d2.with_user(self.owner).parent_menu_id = self.settings
        with self.assertRaises(AccessError):
            self.env['dashboard.board'].with_user(self.owner).create({
                'name': 'Elsewhere', 'parent_menu_id': self.settings.id})

    def test_the_designer_is_offered_the_app_root_only(self):
        self.assertEqual(self.d2.with_user(self.owner).allowed_parent_menu_ids,
                         self.root)
        allowed = self.d2.with_user(self.dd_admin).allowed_parent_menu_ids
        self.assertIn(self.root, allowed)
        self.assertIn(self.settings, allowed)
        self.assertNotIn(self.technical, allowed)

    def test_an_administrator_publishes_under_a_top_level_app_menu(self):
        board = self.d2.with_user(self.dd_admin)
        board.parent_menu_id = self.settings
        board.action_publish_menu()
        self.assertEqual(self.d2.menu_id.parent_id, self.settings)
        self.assertFalse(self.d2.menu_outside_policy)

    def test_an_administrator_cannot_publish_under_a_submenu(self):
        with self.assertRaises(AccessError):
            self.d2.with_user(self.dd_admin).parent_menu_id = self.technical

    def test_a_users_only_audience_is_published_to_those_people(self):
        """[changed in 1.1.0 menu fix] Was refused ("a menu is shown to
        groups"). The dashboard's menu group reaches named people too."""
        self.d4.with_user(self.owner).action_publish_menu()
        self.assertTrue(self.d4.menu_published)
        self.assertEqual(self.d4.menu_id.group_ids, self.d4.menu_group_id)
        members = self.d4.menu_group_id.user_ids
        self.assertIn(self.reader_user, members)
        self.assertIn(self.owner, members)
        self.assertNotIn(self.reader_group, members)
        self.assertNotIn(self.outsider, members)

    def test_narrowing_a_published_audience_to_users_only_keeps_the_menu(self):
        """[changed in 1.1.0 menu fix] Edge 4 used to unpublish: a menu was
        shown to groups only. Now the menu stays and follows the audience:
        the group's members lose it, the named reader keeps it."""
        self.d1.with_user(self.owner).action_publish_menu()
        menu, action = self.d1.menu_id, self.d1.action_id
        self.d1.with_user(self.owner).group_ids = [Command.clear()]
        self.assertTrue(self.d1.menu_published)
        self.assertEqual(self.d1.menu_id, menu)
        self.assertEqual(self.d1.action_id, action)
        members = self.d1.menu_group_id.user_ids
        self.assertIn(self.reader_user, members)
        self.assertNotIn(self.reader_group, members)

    def test_unpublish_archive_and_delete_remove_or_hide_the_menu(self):
        self.d2.action_publish_menu()
        menu, action = self.d2.menu_id, self.d2.action_id
        self.d2.with_user(self.owner).action_unpublish_menu()
        self.assertFalse(menu.exists() or action.exists())
        self.assertFalse(self.d2.menu_published)

        self.d2.action_publish_menu()
        self.d2.with_user(self.owner).active = False
        self.assertFalse(self.d2.menu_id.active)
        self.d2.with_user(self.owner).active = True
        self.assertTrue(self.d2.menu_id.active)

        menu, action = self.d2.menu_id, self.d2.action_id
        self.d2.with_user(self.owner).unlink()
        self.assertFalse(menu.exists() or action.exists())

    def test_copy_never_publishes(self):
        self.d1.action_publish_menu()
        copy = self.d1.with_user(self.owner).copy()
        self.assertFalse(copy.menu_id or copy.action_id or copy.menu_published)

    def test_import_never_publishes_and_ignores_the_caller_s_parent(self):
        definition = self.d2.export_definition()
        definition['menu_name'] = 'From the file'
        definition['menu_sequence'] = 1
        definition['version'] = 1
        result = self.env['dashboard.board'].with_user(self.owner).import_definition(
            json.dumps(definition), parent_menu_id=self.settings.id)
        board = self.env['dashboard.board'].browse(result['board_id'])
        self.assertFalse(board.menu_id or board.menu_published)
        self.assertNotEqual(board.parent_menu_id, self.settings)
        self.assertFalse(board.menu_name)

    def test_the_menu_state_cannot_be_written_directly(self):
        for vals in ({'menu_published': True},
                     {'menu_id': self.technical.id},
                     {'action_id': False}):
            with self.subTest(vals=vals):
                with self.assertRaises(AccessError):
                    self.d2.with_user(self.owner).write(vals)
        board = self.env['dashboard.board'].with_user(self.owner).create(
            {'name': 'Sneaky', 'menu_published': True,
             'menu_id': self.technical.id})
        self.assertFalse(board.menu_published or board.menu_id)

    def test_readers_and_strangers_cannot_do_structural_things_by_rpc(self):
        """B13: publish, layout, import, export - each refused on the server."""
        Board = self.env['dashboard.board']
        for user in (self.reader_group, self.outsider, self.other_designer):
            with self.subTest(user=user.login):
                with self.assertRaises(AccessError):
                    self.d1.with_user(user).action_publish_menu()
                with self.assertRaises(AccessError):
                    self.d1.with_user(user).action_unpublish_menu()
                with self.assertRaises(AccessError):
                    Board.with_user(user).save_layout(self.d1.id, [])
                with self.assertRaises(AccessError):
                    self.d1.with_user(user).export_definition()
        for user in (self.reader_group, self.outsider):
            with self.subTest(user=user.login):
                with self.assertRaises(AccessError):
                    Board.with_user(user).import_definitions(
                        self.d2.export_definitions())

    def test_a_grandfathered_menu_is_flagged_and_left_to_administrators(self):
        """M2: a 1.0.0 menu under a parent the policy now refuses is kept."""
        self.d2.sudo().write({'parent_menu_id': self.technical.id,
                              'menu_published': True})
        self.assertEqual(self.d2.menu_id.parent_id, self.technical)
        self.assertTrue(self.d2.menu_outside_policy)
        self.assertIn(self.d2, self.env['dashboard.board'].search(
            [('menu_outside_policy', '=', True)]))
        self.assertNotIn(self.d1, self.env['dashboard.board'].search(
            [('menu_outside_policy', '=', True)]))
        # Renaming still reaches the menu, under the same parent.
        self.d2.with_user(self.owner).name = 'D2 renamed'
        self.assertEqual(self.d2.menu_id.name, 'D2 renamed')
        self.assertEqual(self.d2.menu_id.parent_id, self.technical)
        with self.assertRaises(AccessError):
            self.d2.with_user(self.owner).action_unpublish_menu()
        with self.assertRaises(AccessError):
            self.d2.with_user(self.owner).parent_menu_id = self.root
        self.d2.with_user(self.dd_admin).action_unpublish_menu()
        self.assertFalse(self.d2.menu_id)

    def test_copying_a_grandfathered_dashboard_resets_its_parent(self):
        self.d2.sudo().write({'parent_menu_id': self.technical.id,
                              'menu_published': True})
        copy = self.d2.with_user(self.owner).copy()
        self.assertEqual(copy.parent_menu_id, self.root)
        self.assertFalse(copy.menu_id)

    def test_publishing_returns_a_reload_so_the_menu_appears(self):
        action = self.d2.with_user(self.owner).action_publish_menu()
        self.assertEqual(action['tag'], 'reload')

    def test_opening_a_dashboard_publishes_nothing(self):
        action = self.d2.with_user(self.reader_group).action_open()
        self.assertEqual(action['params']['board_id'], self.d2.id)
        self.assertFalse(self.d2.action_id)
