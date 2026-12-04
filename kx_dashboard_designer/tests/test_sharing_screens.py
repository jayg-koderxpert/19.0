"""What the Sharing page says (spec 4.1.4, 4.1.5): editors who lost the role,
and - since the 1.1.0 menu fix - the one menu gap left: a dashboard open to
everyone in a company whose menu reaches users outside that company."""

from odoo.fields import Command
from odoo.tests import tagged

from .common import DashboardCase


@tagged('post_install', '-at_install')
class TestSharingScreens(DashboardCase):

    def test_an_editor_who_lost_the_role_is_flagged_not_removed(self):
        self.assertFalse(self.d1.lapsed_editor_ids)
        self.editor.group_ids = [Command.link(self.env.ref('base.group_user').id),
                                 Command.unlink(self.designer_group.id)]
        self.d1.invalidate_recordset(['lapsed_editor_ids'])
        self.assertEqual(self.d1.with_user(self.owner).lapsed_editor_ids, self.editor)
        self.assertEqual(self.d1.editor_ids, self.editor, "still listed")
        self.assertFalse(self.d1.with_user(self.editor).has_access('write'))

    def test_the_flag_is_readable_by_whoever_opens_the_form(self):
        self.editor.group_ids = [Command.link(self.env.ref('base.group_user').id),
                                 Command.unlink(self.designer_group.id)]
        for user in (self.owner, self.dd_admin, self.reader_group):
            with self.subTest(user=user.login):
                board = self.d1.with_user(user)
                board.invalidate_recordset(['lapsed_editor_ids'])
                self.assertEqual(board.lapsed_editor_ids, self.editor)

    def test_managers_outside_the_groups_are_not_warned_any_more(self):
        """[changed in 1.1.0 menu fix] Was: a warning naming the owner and the
        editor, who were outside the menu's groups. The menu now reaches them
        through the dashboard's menu group, so there is nothing to warn of."""
        self.assertFalse(self.d1.with_user(self.owner).menu_visibility_warning)
        self.d1.action_publish_menu()
        self.assertIn(self.owner, self.d1.menu_group_id.user_ids)
        self.assertIn(self.editor, self.d1.menu_group_id.user_ids)

    def test_no_warning_when_every_manager_sees_the_menu(self):
        (self.owner | self.editor).write({'group_ids': [Command.link(self.g_sales.id)]})
        self.d1.invalidate_recordset(['menu_visibility_warning'])
        self.assertFalse(self.d1.with_user(self.owner).menu_visibility_warning)

    def test_an_open_dashboard_of_one_company_warns_of_users_outside_it(self):
        """[changed in 1.1.0 menu fix] Was: no warning for an open dashboard.
        Open to everyone, its menu still goes to every internal user, and the
        fixture's company B user cannot open D2 (company A)."""
        warning = self.d2.with_user(self.owner).menu_visibility_warning
        self.assertTrue(warning)
        self.assertIn(self.company_a.name, warning)
        self.assertIn('(1)', warning)
        self.assertNotIn(self.company_b_user.name, warning, "a count, not names")

    def test_no_warning_when_everybody_reaches_the_company(self):
        self.company_b_user.active = False
        self.d2.invalidate_recordset(['menu_visibility_warning'])
        self.assertFalse(self.d2.with_user(self.owner).menu_visibility_warning)

    def test_no_warning_for_an_open_dashboard_of_every_company(self):
        self.d2.company_id = False
        self.assertFalse(self.d2.with_user(self.owner).menu_visibility_warning)

    def test_no_warning_for_a_users_only_dashboard(self):
        """[changed in 1.1.0 menu fix] Such a dashboard can be published now,
        and its menu reaches exactly its people."""
        self.assertFalse(self.d4.with_user(self.owner).menu_visibility_warning)

    def test_the_form_asks_before_publishing_with_a_warning(self):
        """[changed in 1.1.0 menu fix] The question is about users outside the
        company now, not about managers outside the groups."""
        arch = self.env.ref('kx_dashboard_designer.dashboard_board_view_form').arch_db
        self.assertEqual(arch.count('name="action_publish_menu"'), 2)
        self.assertIn('confirm="Some internal users have no access to this '
                      'dashboard', arch)
        self.assertNotIn('Some of the people who manage this dashboard', arch)
        self.assertIn('dashboard_designer_editor_tags', arch)

    def test_narrowing_a_published_audience_to_people_needs_no_warning(self):
        """[changed in 1.1.0 menu fix] Was: an onchange warning that saving
        would take the dashboard out of the menu. It stays in the menu now
        (test_publishing), so the onchange is gone."""
        self.assertFalse(hasattr(type(self.env['dashboard.board']),
                                 '_onchange_audience_menu'))
        self.d1.action_publish_menu()
        self.d1.with_user(self.owner).group_ids = [Command.clear()]
        self.assertTrue(self.d1.menu_published)
        self.assertFalse(self.d1.menu_visibility_warning)
