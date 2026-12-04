"""Bounded work per widget and per dashboard (S4, B10, spec section 7)."""

from odoo.exceptions import ValidationError
from odoo.fields import Command
from odoo.tests import tagged

from odoo.addons.kx_dashboard_designer.models.dashboard_board import WIDGET_LIMIT
from odoo.addons.kx_dashboard_designer.models.dashboard_widget import MAX_LIMIT

from .common import DashboardCase


@tagged('post_install', '-at_install')
class TestCaps(DashboardCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.board = cls.env['dashboard.board'].create({
            'name': 'Caps', 'user_id': cls.owner.id})
        cls.pie_partners = cls.env['res.partner'].create([
            {'name': 'DDP %02d' % index, 'partner_latitude': index}
            for index in range(1, 16)])

    def widget(self, **values):
        return self.env['dashboard.widget'].create({
            'board_id': self.board.id, 'name': values.pop('name', 'W'),
            'model_id': self.partner_model, **values})

    def test_a_pie_shows_ten_slices_and_folds_the_rest_into_others(self):
        pie = self.widget(kind='pie', domain="[('name', 'like', 'DDP ')]",
                          group_field_id=self._field('res.partner', 'name').id)
        figures = pie._render_one()
        self.assertEqual(len(figures['labels']), 11)
        self.assertEqual(figures['labels'][-1], 'Others')
        self.assertTrue(figures['others'])
        data = figures['series'][0]['data']
        self.assertEqual(data[-1], 5)
        self.assertEqual(sum(data), 15)

    def test_others_is_exact_for_sums_and_averages(self):
        domain = "[('name', 'like', 'DDP ')]"
        group = self._field('res.partner', 'name').id
        latitude = self._field('res.partner', 'partner_latitude').id
        total = sum(range(1, 16))
        pie_sum = self.widget(kind='doughnut', domain=domain, group_field_id=group,
                              measure='sum', measure_field_id=latitude)
        data = pie_sum._render_one()['series'][0]['data']
        self.assertAlmostEqual(sum(data), total)
        # The ten largest are 6..15; Others is 1..5.
        self.assertAlmostEqual(data[-1], 15)
        pie_avg = self.widget(kind='pie', domain=domain, group_field_id=group,
                              measure='avg', measure_field_id=latitude)
        self.assertAlmostEqual(pie_avg._render_one()['series'][0]['data'][-1], 3)

    def test_a_split_chart_shows_ten_series_and_others(self):
        countries = self.env['res.country'].search([], limit=14)
        self.env['res.partner'].create([
            {'name': 'DDS %02d' % index, 'type': 'contact', 'country_id': country.id}
            for index, country in enumerate(countries)])
        chart = self.widget(kind='bar', domain="[('name', 'like', 'DDS ')]",
                            group_field_id=self._field('res.partner', 'type').id,
                            sub_group_field_id=self._field('res.partner',
                                                           'country_id').id)
        figures = chart._render_one()
        self.assertEqual(len(figures['series']), 11)
        self.assertEqual(figures['series'][-1]['label'], 'Others')
        self.assertEqual(sum(sum(entry['data']) for entry in figures['series']), 14)
        self.assertEqual(figures['series'][-1]['data'], [4])

    def test_an_axis_past_its_limit_is_cut_and_says_so(self):
        bar = self.widget(kind='bar', domain="[('name', 'like', 'DDP ')]",
                          group_field_id=self._field('res.partner', 'name').id,
                          limit=4)
        figures = bar._render_one()
        self.assertEqual(len(figures['labels']), 4)
        self.assertTrue(figures['truncated'])
        self.assertFalse(figures['others'])
        bar.limit = 15
        self.assertFalse(bar._render_one()['truncated'])

    def test_groups_shown_is_capped_at_366(self):
        self.widget(kind='bar', limit=MAX_LIMIT,
                    group_field_id=self._field('res.partner', 'name').id)
        with self.assertRaises(ValidationError):
            self.widget(kind='bar', limit=MAX_LIMIT + 1,
                        group_field_id=self._field('res.partner', 'name').id)

    def test_a_list_reads_fifty_rows_at_most(self):
        self.env['res.partner'].create([{'name': 'DDL %03d' % index}
                                        for index in range(60)])
        listing = self.widget(kind='list', limit=200,
                              domain="[('name', 'like', 'DDL ')]",
                              column_ids=[Command.create({
                                  'field_id': self._field('res.partner', 'name').id})])
        self.assertEqual(len(listing._render_one()['rows']), 50)

    def test_thirty_widgets_warn_and_the_sixty_first_is_refused(self):
        existing = len(self.board.widget_ids)
        self.env['dashboard.widget'].create([{
            'board_id': self.board.id, 'name': 'W%s' % index, 'kind': 'tile',
            'model_id': self.country_model} for index in range(31 - existing)])
        payload = self.env['dashboard.board'].load_board(self.board.id)
        self.assertTrue(payload['too_many_widgets'])
        self.env['dashboard.widget'].create([{
            'board_id': self.board.id, 'name': 'X%s' % index, 'kind': 'tile',
            'model_id': self.country_model} for index in range(WIDGET_LIMIT - 31)])
        with self.assertRaises(ValidationError):
            self.env['dashboard.widget'].with_user(self.owner).create({
                'board_id': self.board.id, 'name': 'One too many', 'kind': 'tile',
                'model_id': self.country_model})

    def test_a_small_dashboard_does_not_warn(self):
        payload = self.env['dashboard.board'].load_board(self.d2.id)
        self.assertFalse(payload['too_many_widgets'])
