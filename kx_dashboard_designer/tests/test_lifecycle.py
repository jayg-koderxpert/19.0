"""What a dashboard builds, and what removing the module takes away (B7, C7)."""

from odoo.tests import tagged

from odoo.addons.kx_dashboard_designer import uninstall_hook

from .common import DashboardCase

#: Menus whose action reference points at a record that no longer exists.
#: Reused by the real-uninstall check of the upgrade script.
ORPHAN_MENUS = """
    SELECT m.id
      FROM ir_ui_menu m
     WHERE m.action LIKE 'ir.actions.client,%%'
       AND NOT EXISTS (
            SELECT 1 FROM ir_act_client a
             WHERE a.id = split_part(m.action, ',', 2)::int)
"""


@tagged('post_install', '-at_install')
class TestLifecycle(DashboardCase):

    def test_the_uninstall_hook_removes_every_generated_menu_and_action(self):
        self.d1.action_publish_menu()
        self.d2.action_publish_menu()
        self.d2.active = False
        built = (self.d1 | self.d2)
        menus, actions = built.menu_id, built.action_id
        self.assertEqual(len(menus), 2)
        uninstall_hook(self.env)
        self.assertFalse(menus.exists())
        self.assertFalse(actions.exists())
        self.env.cr.execute(ORPHAN_MENUS)
        self.assertFalse(self.env.cr.fetchall())

    def test_deleting_a_published_dashboard_leaves_no_orphan_menu(self):
        self.d2.action_publish_menu()
        self.d2.with_user(self.owner).unlink()
        self.env.cr.execute(ORPHAN_MENUS)
        self.assertFalse(self.env.cr.fetchall())
