"""The dashboard switcher and My Dashboards (spec 4.2, D5; edge 10)."""

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import DashboardCase


@tagged('post_install', '-at_install')
class TestSwitcher(DashboardCase):

    def entries(self, user):
        return {entry['name']: entry['section'] for entry in
                self.env['dashboard.board'].with_user(user).switcher_entries()}

    def test_a_reader_sees_what_is_shared_with_them_and_what_is_open(self):
        entries = self.entries(self.reader_group)
        self.assertEqual(entries.get('Fixture D1 Restricted'), 'shared')
        self.assertEqual(entries.get('Fixture D2 Open'), 'everyone')
        self.assertNotIn('Fixture D3 Company B', entries)
        self.assertNotIn('Fixture D4 Users Only', entries)

    def test_a_reader_by_name_sees_d1_and_d4(self):
        entries = self.entries(self.reader_user)
        self.assertEqual(entries.get('Fixture D1 Restricted'), 'shared')
        self.assertEqual(entries.get('Fixture D4 Users Only'), 'shared')

    def test_the_outsider_does_not_see_d1(self):
        entries = self.entries(self.outsider)
        self.assertNotIn('Fixture D1 Restricted', entries)
        self.assertNotIn('Fixture D4 Users Only', entries)
        self.assertIn('Fixture D2 Open', entries)

    def test_owners_and_editors_see_theirs_as_mine(self):
        self.assertEqual(self.entries(self.owner).get('Fixture D1 Restricted'), 'mine')
        self.assertEqual(self.entries(self.editor).get('Fixture D1 Restricted'), 'mine')
        self.assertNotIn('Fixture D1 Restricted', self.entries(self.other_designer))

    def test_an_administrator_sees_the_rest_as_other_dashboards(self):
        entries = self.entries(self.dd_admin)
        self.assertEqual(entries.get('Fixture D1 Restricted'), 'other')
        self.assertEqual(entries.get('Fixture D4 Users Only'), 'other')
        self.assertEqual(entries.get('Fixture D2 Open'), 'everyone')

    def test_archived_dashboards_are_not_listed(self):
        self.d2.active = False
        self.assertNotIn('Fixture D2 Open', self.entries(self.reader_group))

    def test_the_company_rule_still_applies(self):
        entries = self.entries(self.company_b_user)
        self.assertIn('Fixture D3 Company B', entries)
        self.assertNotIn('Fixture D2 Open', entries)

    def test_portal_users_get_no_switcher(self):
        with self.assertRaises(AccessError):
            self.env['dashboard.board'].with_user(self.portal).switcher_entries()

    # --- My Dashboards -----------------------------------------------------

    def home(self, user, preferred=None):
        return self.env['dashboard.board'].with_user(user).resolve_home(preferred)

    def test_my_dashboards_opens_the_last_one_used(self):
        self.assertEqual(self.home(self.reader_group, self.d2.id)['board_id'], self.d2.id)

    def test_a_remembered_dashboard_no_longer_shared_is_not_opened(self):
        home = self.home(self.outsider, self.d1.id)
        self.assertNotEqual(home['board_id'], self.d1.id)
        self.assertTrue(home['board_id'])

    def test_without_a_remembered_one_the_first_readable_opens(self):
        first = self.env['dashboard.board'].with_user(self.reader_group).search(
            [], limit=1)
        self.assertEqual(self.home(self.reader_group)['board_id'], first.id)
        self.assertEqual(self.home(self.reader_group, 'not an id')['board_id'], first.id)

    def test_nothing_shared_says_so(self):
        everything = self.env['dashboard.board'].search([])
        everything.write({'audience_user_ids': [(6, 0, [self.reader_user.id])]})
        home = self.home(self.outsider)
        self.assertFalse(home['board_id'])
        self.assertFalse(home['can_design'])
        self.assertTrue(self.home(self.other_designer)['can_design'])

    def test_a_deleted_dashboard_gives_a_friendly_message(self):
        board_id = self.d2.id
        self.d2.unlink()
        with self.assertRaisesRegex(UserError, 'no longer exists'):
            self.env['dashboard.board'].with_user(self.reader_group).load_board(board_id)
        with self.assertRaises(UserError):
            self.env['dashboard.board'].with_user(self.reader_group).load_board('1')

    def test_the_my_dashboards_menu_is_for_every_employee(self):
        menu = self.env.ref('kx_dashboard_designer.menu_my_dashboards')
        self.assertEqual(menu.action, self.env.ref(
            'kx_dashboard_designer.action_my_dashboards'))
        self.assertIn(self.env.ref('base.group_user'), menu.group_ids)
        self.assertEqual(menu.action.tag, 'kx_dashboard_designer.board')
        self.assertFalse(menu.action.params)
