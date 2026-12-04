"""'Between Two Dates' really filters between the two dates (spec 4.4, M6).

1.0.0 offered the period and resolved it to no bounds at all, so it silently
meant "all time". Now: the dashboard's dates, the reader's own dates, or a
widget's own range; either bound may be empty; the end day is included; a
first date after the second is refused; and the period can be ignored by a
widget that has a date field.
"""

from datetime import date

from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from odoo.addons.kx_dashboard_designer.models.date_periods import range_bounds

from .common import AmountsFixture, DashboardCase


@tagged('post_install', '-at_install')
class TestCustomRange(AmountsFixture, DashboardCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.setup_amounts()
        cls.amounts([
            {'name': 'R jan', 'day': '2026-01-15'},
            {'name': 'R feb1', 'day': '2026-02-01'},
            {'name': 'R feb28', 'day': '2026-02-28'},
            {'name': 'R mar', 'day': '2026-03-31'},
            {'name': 'R none'},
        ])
        cls.board = cls.env['dashboard.board'].create({
            'name': 'Range', 'user_id': cls.owner.id, 'period': 'custom',
            'date_from': '2026-02-01', 'date_to': '2026-02-28'})
        cls.tile = cls.env['dashboard.widget'].create({
            'board_id': cls.board.id, 'name': 'Dated', 'kind': 'tile',
            'model_id': cls.amount_model.id, 'domain': "[('x_name', 'like', 'R ')]",
            'date_field_id': cls.amount_field('x_day').id})

    def value(self, period='custom', board=None, **dates):
        payload = self.env['dashboard.board'].with_user(self.reader_group).load_board(
            (board or self.board).id, period, [], **dates)
        widget = payload['widgets'][0]
        self.assertFalse(widget['error'], widget['error'])
        return widget['value'], widget['subtitle'], payload

    def test_the_bounds_include_the_whole_last_day(self):
        start, end = range_bounds(date(2026, 2, 1), date(2026, 2, 28))
        self.assertEqual((start.isoformat(), end.isoformat()),
                         ('2026-02-01T00:00:00', '2026-03-01T00:00:00'))
        self.assertEqual(range_bounds(None, None), (None, None))

    def test_the_dashboard_s_own_dates(self):
        value, subtitle, payload = self.value()
        self.assertEqual(value, 2)
        self.assertEqual((payload['date_from'], payload['date_to']),
                         ('2026-02-01', '2026-02-28'))
        self.assertIn('02/01/2026', subtitle)
        self.assertIn('02/28/2026', subtitle)

    def test_the_reader_s_own_dates(self):
        value, _subtitle, payload = self.value(date_from='2026-01-01',
                                               date_to='2026-03-31')
        self.assertEqual(value, 4)
        self.assertEqual(payload['date_from'], '2026-01-01')
        # The dashboard keeps its own dates for everybody else.
        self.assertEqual(str(self.board.date_from), '2026-02-01')

    def test_one_open_bound(self):
        value, subtitle, _payload = self.value(date_from='2026-02-28', date_to='')
        self.assertEqual(value, 2)
        self.assertIn('from', subtitle)
        value, subtitle, _payload = self.value(date_from='', date_to='2026-01-31')
        self.assertEqual(value, 1)
        self.assertIn('until', subtitle)

    def test_no_dates_at_all_is_unbounded_and_says_so(self):
        """M6: an empty range is what 1.0.0 did - everything - but now the
        widget says the range is not set instead of pretending."""
        value, subtitle, _payload = self.value(date_from='', date_to='')
        self.assertEqual(value, 5)
        self.assertIn('custom range not set', subtitle)

    def test_a_first_date_after_the_second_is_refused(self):
        with self.assertRaises(UserError):
            self.value(date_from='2026-03-01', date_to='2026-02-01')
        with self.assertRaises(ValidationError):
            self.board.write({'date_from': '2026-03-01', 'date_to': '2026-02-01'})

    def test_a_date_that_is_not_a_date_is_refused(self):
        for bad in ('2026-02-30', 'yesterday', '2026-2-1', 20260201):
            with self.subTest(bad=bad), self.assertRaises(UserError):
                self.value(date_from=bad)

    def test_other_periods_ignore_the_dates(self):
        value, _subtitle, _payload = self.value(period='all')
        self.assertEqual(value, 5)

    def test_a_widget_s_own_range_overrides_the_dashboard(self):
        own = self.tile.copy({'name': 'Own range', 'period_mode': 'range',
                              'date_from': '2026-03-01', 'date_to': False})
        figures = own.with_user(self.reader_group).with_context(
            dashboard_designer_range=('2026-01-01', '2026-01-31'))._render_one('custom')
        self.assertEqual(figures['value'], 1)
        self.assertIn('from', figures['subtitle'])

    def test_a_widget_may_ignore_the_period_with_a_date_field(self):
        ignoring = self.tile.copy({'name': 'Ignoring', 'period_mode': 'ignore'})
        figures = ignoring.with_user(self.reader_group)._render_one('this_month')
        self.assertEqual(figures['value'], 5)
        self.assertEqual(figures['subtitle'], 'Number of records')

    def test_a_widget_pinned_to_its_own_preset(self):
        pinned = self.tile.copy({'name': 'Pinned', 'period_mode': 'preset',
                                 'period': 'last_year'})
        figures = pinned.with_user(self.reader_group).with_context(
            dashboard_designer_range=('2026-01-01', '2026-12-31'))._render_one('custom')
        self.assertIn('Last Year', figures['subtitle'])

    def test_a_preset_mode_needs_a_period(self):
        with self.assertRaises(ValidationError):
            self.tile.copy({'name': 'No preset', 'period_mode': 'preset',
                            'period': False})

    def test_a_widget_range_backwards_is_refused(self):
        with self.assertRaises(ValidationError):
            self.tile.copy({'name': 'Backwards', 'period_mode': 'range',
                            'date_from': '2026-03-01', 'date_to': '2026-02-01'})

    def test_a_1_0_0_pinned_custom_period_is_an_empty_own_range(self):
        """1.0.0 callers set `period` alone: the mode follows it (M6)."""
        legacy = self.env['dashboard.widget'].create({
            'board_id': self.board.id, 'name': 'Legacy custom', 'kind': 'tile',
            'model_id': self.amount_model.id, 'domain': "[('x_name', 'like', 'R ')]",
            'date_field_id': self.amount_field('x_day').id, 'period': 'custom'})
        self.assertEqual(legacy.period_mode, 'range')
        figures = legacy.with_user(self.reader_group)._render_one('all')
        self.assertEqual(figures['value'], 5)
        self.assertIn('custom range not set', figures['subtitle'])
        preset = self.env['dashboard.widget'].create({
            'board_id': self.board.id, 'name': 'Legacy preset', 'kind': 'tile',
            'model_id': self.amount_model.id,
            'date_field_id': self.amount_field('x_day').id, 'period': 'this_year'})
        self.assertEqual(preset.period_mode, 'preset')

    def test_choosing_follow_clears_a_pinned_period(self):
        pinned = self.tile.copy({'name': 'Was pinned', 'period': 'last_year'})
        pinned.write({'period_mode': 'follow'})
        self.assertFalse(pinned.period)

    def test_a_date_and_time_range_in_a_zone_far_from_utc(self):
        self.reader_group.tz = 'Asia/Kolkata'
        widget = self.env['dashboard.widget'].create({
            'board_id': self.board.id, 'name': 'Created', 'kind': 'tile',
            'model_id': self.partner_model,
            'date_field_id': self._field('res.partner', 'create_date').id,
            'period_mode': 'range', 'date_from': '2026-03-01', 'date_to': '2026-03-01'})
        domain, _resolved = widget.with_user(self.reader_group)._period_domain('all')
        self.assertEqual(domain, [('create_date', '>=', '2026-02-28 18:30:00'),
                                  ('create_date', '<', '2026-03-01 18:30:00')])

    def test_the_click_through_and_export_follow_the_reader_s_dates(self):
        action = self.tile.with_user(self.reader_group).action_open_records(
            'custom', [], date_from='2026-01-01', date_to='2026-01-31')
        self.assertEqual(self.env['x_dd_amount'].search_count(action['domain']), 1)
        action = self.tile.with_user(self.reader_group).action_open_records('custom')
        self.assertEqual(self.env['x_dd_amount'].search_count(action['domain']), 2)

    def test_the_dates_survive_an_export_and_import(self):
        definition = self.board.with_user(self.owner).export_definition()
        self.assertEqual((definition['date_from'], definition['date_to']),
                         ('2026-02-01', '2026-02-28'))
        report = self.env['dashboard.board'].with_user(self.owner).import_definitions(
            definition)
        board = self.env['dashboard.board'].browse(report['board_ids'])
        self.assertEqual((str(board.date_from), str(board.date_to)),
                         ('2026-02-01', '2026-02-28'))
