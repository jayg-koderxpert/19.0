"""The demo dashboards (C6): they load, belong to the administrator, are in no
menu, and open for an ordinary employee without a single widget error."""

from odoo.tests import tagged
from odoo.tools.convert import convert_file

from .common import DashboardCase


@tagged('post_install', '-at_install')
class TestDemo(DashboardCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Loaded here so the test runs - and proves the file - on databases
        # installed with or without demo data alike.
        convert_file(cls.env, 'kx_dashboard_designer', 'demo/dashboard_demo.xml',
                     {}, mode='init', noupdate=False)
        cls.demo = (cls.env.ref('kx_dashboard_designer.demo_board_contacts_by_country')
                    | cls.env.ref('kx_dashboard_designer.demo_board_companies_individuals'))

    def test_the_demo_dashboards_are_the_administrator_s_and_in_no_menu(self):
        self.assertEqual(len(self.demo), 2)
        for board in self.demo:
            self.assertEqual(board.user_id, self.env.ref('base.user_admin'))
            self.assertFalse(board.group_ids)
            self.assertFalse(board.audience_user_ids)
            self.assertFalse(board.menu_published)
            self.assertFalse(board.menu_id)

    def test_an_employee_opens_them_without_an_error(self):
        Board = self.env['dashboard.board'].with_user(self.outsider)
        for board in self.demo:
            payload = Board.load_board(board.id)
            self.assertTrue(payload['widgets'])
            for widget in payload['widgets']:
                with self.subTest(board=board.name, widget=widget['name']):
                    self.assertFalse(widget['error'], widget['error'])

    def test_they_are_in_every_employee_s_switcher(self):
        names = {entry['name'] for entry in self.env['dashboard.board'].with_user(
            self.reader_group).switcher_entries()}
        self.assertIn('Contacts by country', names)
        self.assertIn('Companies vs individuals', names)

    def test_the_demo_filters_and_drill_down_work_for_an_employee(self):
        """Step C demo: the Kind group, the Country condition and the drill
        level, as an employee."""
        board = self.env.ref('kx_dashboard_designer.demo_board_contacts_by_country')
        Board = self.env['dashboard.board'].with_user(self.outsider)
        companies = self.env.ref('kx_dashboard_designer.demo_filter_companies')
        individuals = self.env.ref('kx_dashboard_designer.demo_filter_individuals')
        country = self.env.ref('kx_dashboard_designer.demo_filter_field_country')
        tile = self.env.ref('kx_dashboard_designer.demo_widget_contacts_total')
        payload = Board.load_board(board.id, None, [companies.id, individuals.id])
        both = next(w for w in payload['widgets'] if w['id'] == tile.id)
        everyone = self.env['res.partner'].with_user(self.outsider).search_count([])
        self.assertEqual(both['value'], everyone, "Companies OR individuals: everyone")
        self.assertEqual([f['name'] for f in payload['filter_fields']], ['Country'])
        belgium = self.env.ref('base.be')
        narrowed = Board.load_board(board.id, None, [], conditions=[
            {'field_ref': country.id, 'operator': 'is', 'value': belgium.id}])
        value = next(w for w in narrowed['widgets'] if w['id'] == tile.id)['value']
        self.assertEqual(value, self.env['res.partner'].with_user(self.outsider)
                         .search_count([('country_id', '=', belgium.id)]))
        bar = self.env.ref('kx_dashboard_designer.demo_widget_contacts_by_country')
        top = Board.load_widget(bar.id)
        self.assertTrue(top['drill']['can_drill'])
        if top['keys']:
            level = Board.load_widget(bar.id, drill=[{'key': top['keys'][0]}])
            self.assertEqual(level['drill']['level'], 1)
            self.assertEqual(level['kind'], 'doughnut')
            self.assertEqual(sum(level['series'][0]['data']),
                             top['series'][0]['data'][0])

