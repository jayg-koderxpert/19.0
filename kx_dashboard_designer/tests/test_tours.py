"""One browser tour per role (TEST_PLAN_OUTLINE section 3, step A subset)."""

from odoo.fields import Command
from odoo.tests import HttpCase, tagged

from .common import DashboardFixture


@tagged('post_install', '-at_install')
class TestAccessTours(DashboardFixture, HttpCase):

    browser_size = '1920x1080'

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.setup_dashboard_fixture()
        cls.d1.action_publish_menu()
        # A top-level application menu every employee sees, so a dashboard
        # administrator who is not a Settings administrator can publish under
        # "another app" and then find it there.
        root = cls.env['ir.ui.menu'].create({
            'name': 'DD Reports', 'sequence': 999,
            'group_ids': [Command.set([cls.env.ref('base.group_user').id])]})
        cls.env['ir.ui.menu'].create({
            'name': 'DD Reports Home', 'parent_id': root.id,
            'action': 'ir.actions.act_window,%s' % cls.env.ref(
                'kx_dashboard_designer.dashboard_board_action').id})

    def test_reader_tour(self):
        self.start_tour('/odoo', 'dashboard_designer_reader_tour', login='dd_reader_group')

    def test_outsider_tour(self):
        self.start_tour('/odoo/action-%s' % self.d1.action_id.id,
                        'dashboard_designer_outsider_tour', login='dd_outsider')

    def test_owner_tour(self):
        # [changed in 1.1.0 menu fix] The owner shares this dashboard with DD
        # Sales and is NOT a member (was: made a member first, decision 3).
        # The menu is shown to everyone who may open the dashboard, so the
        # owner finds it in the navbar right after publishing.
        self.assertNotIn(self.g_sales, self.owner.all_group_ids)
        self.start_tour('/odoo', 'dashboard_designer_owner_tour', login='dd_designer_owner')
        board = self.env['dashboard.board'].search([('name', '=', 'Tour Dashboard')])
        self.assertEqual(board.user_id, self.owner)
        self.assertEqual(board.audience_user_ids, self.reader_user)
        self.assertEqual(board.group_ids, self.g_sales)
        self.assertTrue(board.menu_published)
        self.assertEqual(board.menu_id.parent_id,
                         self.env.ref('kx_dashboard_designer.menu_dashboard_root'))
        self.assertIn(self.owner, board.menu_group_id.user_ids)

    def test_editor_tour(self):
        self.start_tour(
            '/odoo/action-kx_dashboard_designer.dashboard_board_action/%s' % self.d1.id,
            'dashboard_designer_editor_tour', login='dd_designer_editor')
        self.assertEqual(self.d1.note, 'Edited by the editor')
        self.assertEqual(self.d1.user_id, self.owner)

    def test_designer_other_tour(self):
        self.start_tour('/odoo', 'dashboard_designer_designer_other_tour',
                        login='dd_designer_other')

    def test_admin_tour(self):
        self.start_tour('/odoo', 'dashboard_designer_admin_tour', login='dd_admin')
        self.assertTrue(self.d2.menu_published)
        self.assertEqual(self.d2.menu_id.parent_id.name, 'DD Reports')
        self.assertTrue(self.env['dashboard.model.policy'].search(
            [('model_name', '=', 'ir.config_parameter')]))
