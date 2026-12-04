"""KPI completeness and the presentation options (spec 4.5, 4.7).

Target and direction, "new" and "no change", an average over nothing; decimals,
the company currency, the legend, the refresh override, the sort order, the
hour interval, list paging, the empty chart and the mixed-currency warning.
"""

from datetime import datetime

from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.exceptions import ValidationError
from odoo.fields import Command
from odoo.tests import tagged

from .common import AmountsFixture, DashboardCase


@tagged('post_install', '-at_install')
class TestDisplay(AmountsFixture, DashboardCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.setup_amounts()
        cls.board = cls.env['dashboard.board'].create({
            'name': 'Display', 'user_id': cls.owner.id})
        today = fields.Date.context_today(cls.env.user)
        cls.this_month = today.replace(day=1)
        cls.last_month = cls.this_month - relativedelta(months=1)

    def widget(self, **values):
        return self.env['dashboard.widget'].with_user(self.owner).create({
            'board_id': self.board.id, 'name': values.pop('name', 'W'),
            'model_id': values.pop('model_id', self.amount_model.id), **values})

    def kpi(self, **values):
        return self.widget(kind='kpi', compare=True, period='this_month',
                           date_field_id=self.amount_field('x_day').id,
                           domain="[('x_name', 'like', 'K ')]", **values)

    # --- KPI ---------------------------------------------------------------

    def test_a_target_as_a_number(self):
        self.amounts([{'name': 'K a', 'day': self.this_month}])
        figures = self.kpi(target_display='number', target_value=10)._render_one()
        self.assertEqual(figures['target'], 10)
        self.assertEqual(figures['target_display'], 'number')
        self.assertNotIn('progress', figures)

    def test_a_target_as_progress(self):
        self.amounts([{'name': 'K a', 'day': self.this_month}] * 3)
        figures = self.kpi(target_display='progress', target_value=4)._render_one()
        self.assertAlmostEqual(figures['progress'], 75)

    def test_a_target_of_zero_draws_no_progress_bar(self):
        self.amounts([{'name': 'K a', 'day': self.this_month}])
        figures = self.kpi(target_display='progress', target_value=0)._render_one()
        self.assertEqual(figures['target'], 0)
        self.assertNotIn('progress', figures)

    def test_no_target_by_default(self):
        figures = self.kpi()._render_one()
        self.assertNotIn('target', figures)

    def test_a_rise_is_good_when_higher_is_better(self):
        self.amounts([{'name': 'K a', 'day': self.last_month}]
                     + [{'name': 'K b', 'day': self.this_month}] * 2)
        figures = self.kpi()._render_one()
        self.assertEqual((figures['value'], figures['previous']), (2, 1))
        self.assertEqual(figures['change'], 100)
        self.assertEqual(figures['trend'], 'up')
        self.assertIs(figures['trend_good'], True)

    def test_a_rise_is_bad_when_lower_is_better(self):
        self.amounts([{'name': 'K a', 'day': self.last_month}]
                     + [{'name': 'K b', 'day': self.this_month}] * 2)
        figures = self.kpi(higher_is_better=False)._render_one()
        self.assertEqual(figures['trend'], 'up')
        self.assertIs(figures['trend_good'], False)
        self.amounts([{'name': 'K c', 'day': self.last_month}] * 3)
        figures = self.kpi(higher_is_better=False)._render_one()
        self.assertEqual(figures['trend'], 'down')
        self.assertIs(figures['trend_good'], True)

    def test_nothing_before_and_something_now_is_new(self):
        self.amounts([{'name': 'K a', 'day': self.this_month}])
        figures = self.kpi()._render_one()
        self.assertEqual(figures['previous'], 0)
        self.assertIsNone(figures['change'])
        self.assertEqual(figures['trend'], 'new')
        self.assertIsNone(figures['trend_good'])

    def test_nothing_before_and_nothing_now_is_no_change(self):
        figures = self.kpi()._render_one()
        self.assertEqual((figures['value'], figures['previous']), (0, 0))
        self.assertEqual(figures['trend'], 'same')

    def test_an_average_over_nothing_is_nothing_not_zero(self):
        """[changed in 1.1.0] 1.0.0 showed 0; the card now shows a dash."""
        quantity = self.amount_field('x_quantity').id
        for measure in ('avg', 'min', 'max'):
            figures = self.widget(kind='tile', measure=measure,
                                  measure_field_id=quantity,
                                  domain="[('x_name', '=', 'nobody')]")._render_one()
            self.assertIsNone(figures['value'], measure)
            self.assertFalse(figures['error'])
        figures = self.widget(kind='tile', measure='sum', measure_field_id=quantity,
                              domain="[('x_name', '=', 'nobody')]")._render_one()
        self.assertEqual(figures['value'], 0)

    def test_an_average_with_records_is_still_a_number(self):
        self.amounts([{'name': 'K a', 'quantity': 2}, {'name': 'K b', 'quantity': 4}])
        figures = self.widget(kind='tile', measure='avg',
                              measure_field_id=self.amount_field('x_quantity').id,
                              domain="[('x_name', 'like', 'K ')]")._render_one()
        self.assertEqual(figures['value'], 3)

    # --- Decimals, unit, legend, refresh ------------------------------------

    def test_the_display_options_travel_with_the_figures(self):
        figures = self.widget(kind='tile', decimals='3', legend='hide',
                              refresh_interval='300')._render_one()
        self.assertEqual(figures['decimals'], 3)
        self.assertEqual(figures['legend'], 'hide')
        self.assertEqual(figures['refresh'], 300)
        self.assertFalse(figures['currency'])

    def test_automatic_decimals_and_an_inherited_refresh_are_none(self):
        figures = self.widget(kind='tile')._render_one()
        self.assertIsNone(figures['decimals'])
        self.assertIsNone(figures['refresh'])
        self.assertEqual(figures['legend'], 'auto')

    def test_the_company_currency_on_a_monetary_measure(self):
        """[changed in 1.1.0 step D3] the records are in the company's
        currency here; records in another one are labelled with theirs."""
        self.amounts([{'name': 'K a', 'amount': 12.5,
                       'currency': self.env.company.currency_id}])
        figures = self.widget(kind='tile', measure='sum', unit='currency',
                              measure_field_id=self.amount_field('x_amount').id,
                              domain="[('x_name', 'like', 'K ')]")._render_one()
        currency = self.env.company.currency_id
        self.assertEqual(figures['currency']['symbol'], currency.symbol)
        self.assertEqual(figures['currency']['position'], currency.position)
        self.assertEqual(figures['currency']['digits'], currency.decimal_places)
        self.assertEqual(figures['value'], 12.5)

    def test_a_currency_needs_a_monetary_measure(self):
        with self.assertRaises(ValidationError):
            self.widget(kind='tile', unit='currency')
        with self.assertRaises(ValidationError):
            self.widget(kind='tile', unit='currency', measure='sum',
                        measure_field_id=self.amount_field('x_quantity').id)

    def test_two_currencies_added_together_are_flagged(self):
        self.amounts([{'name': 'K a', 'amount': 10, 'currency': self.eur},
                      {'name': 'K b', 'amount': 5, 'currency': self.usd}])
        amount = self.amount_field('x_amount').id
        tile = self.widget(kind='tile', measure='sum', measure_field_id=amount,
                           domain="[('x_name', 'like', 'K ')]")._render_one()
        self.assertTrue(tile['currency_mixed'])
        bar = self.widget(kind='bar', measure='sum', measure_field_id=amount,
                          group_field_id=self.amount_field('x_name').id,
                          domain="[('x_name', 'like', 'K ')]")._render_one()
        self.assertTrue(bar['currency_mixed'], "each bar has one currency, the "
                        "chart has two")

    def other_currency(self):
        """A currency that is not the company's, active, with a symbol of
        its own to tell it apart."""
        company = self.env.company.currency_id
        other = self.usd if company != self.usd else self.eur
        other.active = True
        self.assertNotEqual(other.symbol, company.symbol)
        return other

    def money(self, kind, **values):
        values.setdefault('group_field_id', self.amount_field('x_name').id
                          if kind not in ('tile', 'kpi') else False)
        return self.widget(kind=kind, measure='sum', unit='currency',
                           measure_field_id=self.amount_field('x_amount').id,
                           domain="[('x_name', 'like', 'K ')]", **values)

    def test_records_all_in_another_currency_are_labelled_with_it(self):
        """D2 O-1: a company in one currency, every order in another - the
        sum is in the orders' currency, not the company's."""
        other = self.other_currency()
        self.amounts([{'name': 'K a', 'amount': 1000, 'currency': other},
                      {'name': 'K b', 'amount': 500, 'currency': other}])
        for kind in ('tile', 'kpi', 'bar', 'pie'):
            figures = self.money(kind)._render_one()
            self.assertFalse(figures['error'], figures['error'])
            self.assertEqual(figures['currency'], {
                'symbol': other.symbol, 'position': other.position,
                'digits': other.decimal_places}, kind)
            self.assertNotIn('currency_mixed', figures, kind)

    def test_a_split_chart_in_another_currency_is_labelled_with_it(self):
        other = self.other_currency()
        self.amounts([{'name': 'K a', 'amount': 10, 'currency': other},
                      {'name': 'K b', 'amount': 5, 'currency': other}])
        figures = self.money(
            'bar', sub_group_field_id=self.amount_field('x_currency_id').id,
        )._render_one()
        self.assertFalse(figures['error'], figures['error'])
        self.assertEqual(len(figures['series']), 1)
        self.assertEqual(figures['currency']['symbol'], other.symbol)
        self.assertNotIn('currency_mixed', figures)

    def test_mixed_currencies_keep_the_company_label_and_warn(self):
        other = self.other_currency()
        self.amounts([{'name': 'K a', 'amount': 10, 'currency': other},
                      {'name': 'K b', 'amount': 5,
                       'currency': self.env.company.currency_id}])
        company = self.env.company.currency_id
        for kind in ('tile', 'bar'):
            figures = self.money(kind)._render_one()
            self.assertTrue(figures['currency_mixed'], kind)
            self.assertEqual(figures['currency']['symbol'], company.symbol, kind)

    def test_nothing_read_keeps_the_company_currency(self):
        figures = self.money('tile')._render_one()
        self.assertEqual(figures['value'], 0)
        self.assertEqual(figures['currency']['symbol'],
                         self.env.company.currency_id.symbol)

    def test_without_the_unit_no_currency_is_added(self):
        other = self.other_currency()
        self.amounts([{'name': 'K a', 'amount': 10, 'currency': other}])
        figures = self.widget(kind='tile', measure='sum',
                              measure_field_id=self.amount_field('x_amount').id,
                              domain="[('x_name', 'like', 'K ')]")._render_one()
        self.assertFalse(figures['currency'])

    def test_one_currency_is_not_flagged(self):
        self.amounts([{'name': 'K a', 'amount': 10}, {'name': 'K b', 'amount': 5}])
        tile = self.widget(kind='tile', measure='sum',
                           measure_field_id=self.amount_field('x_amount').id,
                           domain="[('x_name', 'like', 'K ')]")._render_one()
        self.assertNotIn('currency_mixed', tile)

    # --- Sort ---------------------------------------------------------------

    def partner_bar(self, **values):
        values.setdefault('group_field_id', self._field('res.partner', 'name').id)
        values.setdefault('domain', "[('name', 'like', 'DDX ')]")
        return self.widget(kind='bar', model_id=self.partner_model, **values)

    def test_the_sort_options(self):
        self.env['res.partner'].create({'name': 'DDX Alpha', 'type': 'contact'})
        # DDX Alpha x2, DDX Beta, DDX Gamma
        self.assertEqual(self.partner_bar()._render_one()['labels'][0], 'DDX Alpha')
        self.assertEqual(self.partner_bar(sort_order='value_desc')._render_one()
                         ['labels'][0], 'DDX Alpha')
        self.assertEqual(self.partner_bar(sort_order='value_asc')._render_one()
                         ['labels'][-1], 'DDX Alpha')
        self.assertEqual(self.partner_bar(sort_order='label_asc')._render_one()
                         ['labels'], ['DDX Alpha', 'DDX Beta', 'DDX Gamma'])
        self.assertEqual(self.partner_bar(sort_order='label_desc')._render_one()
                         ['labels'], ['DDX Gamma', 'DDX Beta', 'DDX Alpha'])

    def test_a_date_axis_sorts_by_time_unless_told_otherwise(self):
        self.amounts([{'name': 'K a', 'day': self.this_month},
                      {'name': 'K b', 'day': self.last_month},
                      {'name': 'K c', 'day': self.last_month}])
        day = self.amount_field('x_day').id
        auto = self.widget(kind='bar', group_field_id=day,
                           domain="[('x_name', 'like', 'K ')]")._render_one()
        self.assertEqual(auto['keys'], [fields.Date.to_string(self.last_month),
                                        fields.Date.to_string(self.this_month)])
        by_value = self.widget(kind='bar', group_field_id=day, sort_order='value_asc',
                               domain="[('x_name', 'like', 'K ')]")._render_one()
        self.assertEqual(by_value['series'][0]['data'], [1, 2])

    # --- Hour, keys, empty --------------------------------------------------

    def test_an_hourly_axis_on_a_date_and_time(self):
        """[changed in 1.1.0 step D1] the label was ISO text ("2026-10-21
        14:00"); it is now the hour in the reader's language format - the key
        stays ISO, so clicks and exports are unchanged."""
        figures = self.partner_bar(group_field_id=self._field(
            'res.partner', 'create_date').id, group_interval='hour').with_context(
            lang='en_US')._render_one()
        self.assertFalse(figures['error'])
        self.assertEqual(figures['key_interval'], 'hour')
        self.assertRegex(figures['keys'][0], r'^\d{4}-\d\d-\d\d \d\d:00:00$')
        start = datetime.strptime(figures['keys'][0], '%Y-%m-%d %H:%M:%S')
        self.assertEqual(figures['labels'][0], start.strftime('%m/%d/%Y %I:00 %p'))

    def test_hours_on_a_date_without_a_time_are_refused(self):
        with self.assertRaises(ValidationError):
            self.widget(kind='bar', group_field_id=self.amount_field('x_day').id,
                        group_interval='hour')

    def test_keys_are_raw_values_and_iso_dates(self):
        self.amounts([{'name': 'K a', 'day': self.this_month}])
        figures = self.widget(kind='bar', group_field_id=self.amount_field('x_day').id,
                              group_interval='month',
                              domain="[('x_name', 'like', 'K ')]")._render_one()
        self.assertEqual(figures['keys'], [fields.Date.to_string(self.this_month)])
        self.assertEqual(figures['key_interval'], 'month')
        by_type = self.partner_bar(group_field_id=self._field(
            'res.partner', 'type').id)._render_one()
        self.assertEqual(set(by_type['keys']), {'contact', 'invoice'})
        self.assertFalse(by_type['key_interval'])

    def test_an_empty_chart_says_so(self):
        figures = self.widget(kind='pie', group_field_id=self.amount_field('x_kind').id,
                              domain="[('x_name', '=', 'nobody')]")._render_one()
        self.assertTrue(figures['empty'])
        self.assertEqual(figures['labels'], [])
        figures = self.partner_bar()._render_one()
        self.assertFalse(figures['empty'])

    def test_two_groups_with_the_same_name_stay_two_bars(self):
        first, twin = self.env['res.partner'].create([
            {'name': 'DDX Martin', 'is_company': True},
            {'name': 'DDX Martin', 'is_company': True}])
        self.env['res.partner'].create([
            {'name': 'DDX Twin 1', 'parent_id': first.id},
            {'name': 'DDX Twin 2', 'parent_id': twin.id}])
        figures = self.partner_bar(group_field_id=self._field(
            'res.partner', 'parent_id').id,
            domain="[('name', 'like', 'DDX Twin')]")._render_one()
        self.assertEqual(sorted(figures['labels']), ['DDX Martin', 'DDX Martin (2)'])
        self.assertEqual(sorted(figures['keys']), sorted([first.id, twin.id]))

    def test_a_boolean_group_reads_yes_and_no(self):
        self.env['res.partner'].create({'name': 'DDX Corp', 'is_company': True})
        figures = self.partner_bar(group_field_id=self._field(
            'res.partner', 'is_company').id)._render_one()
        self.assertEqual(dict(zip(figures['keys'], figures['labels'])),
                         {True: 'Yes', False: 'No'})

    # --- List paging ----------------------------------------------------------

    def listing(self, **values):
        return self.widget(kind='list', model_id=self.partner_model,
                           domain="[('name', 'like', 'DDL ')]", column_ids=[
                               Command.create({'field_id': self._field(
                                   'res.partner', 'name').id})], **values)

    def test_a_list_pages(self):
        self.env['res.partner'].create([{'name': 'DDL %02d' % index}
                                        for index in range(12)])
        widget = self.listing(page_size=5, list_order_field_id=self._field(
            'res.partner', 'name').id)
        first = widget._render_one()
        self.assertEqual((first['page'], first['page_size'], first['total']), (0, 5, 12))
        self.assertEqual([row[0] for row in first['rows']],
                         ['DDL %02d' % index for index in range(5)])
        second = widget._render_one(page=1)
        self.assertEqual([row[0] for row in second['rows']],
                         ['DDL %02d' % index for index in range(5, 10)])
        last = widget._render_one(page=99)
        self.assertEqual(last['page'], 2)
        self.assertEqual(len(last['rows']), 2)

    def test_the_sort_column_and_direction(self):
        self.env['res.partner'].create([{'name': 'DDL %02d' % index}
                                        for index in range(3)])
        widget = self.listing(list_order_field_id=self._field('res.partner', 'name').id,
                              list_order_desc=True)
        self.assertEqual([row[0] for row in widget._render_one()['rows']],
                         ['DDL 02', 'DDL 01', 'DDL 00'])

    def test_the_page_size_is_five_to_fifty(self):
        with self.assertRaises(ValidationError):
            self.listing(page_size=4)
        with self.assertRaises(ValidationError):
            self.listing(page_size=51)
        self.listing(page_size=5)
        self.listing(page_size=50)

    def test_a_page_size_stored_outside_the_range_is_clamped(self):
        widget = self.listing()
        self.env.cr.execute("UPDATE dashboard_widget SET page_size = 500 WHERE id = %s",
                            [widget.id])
        widget.invalidate_recordset(['page_size'])
        self.env['res.partner'].create([{'name': 'DDL %02d' % index}
                                        for index in range(60)])
        self.assertEqual(len(widget._render_one()['rows']), 50)

    def test_a_1_0_0_caller_sizes_a_list_with_its_limit(self):
        self.assertEqual(self.listing(limit=20).page_size, 20)
        self.assertEqual(self.listing(limit=200).page_size, 50)
        self.assertEqual(self.listing(limit=2).page_size, 5)

    def test_a_widget_the_reader_cannot_page_past_still_answers(self):
        widget = self.listing()
        figures = self.env['dashboard.board'].with_user(self.reader_group).load_widget(
            widget.id, page=3)
        self.assertEqual(figures['page'], 0)
        self.assertEqual(figures['rows'], [])

    # --- Export and import carry the new options -----------------------------

    def test_the_options_survive_an_export_and_import(self):
        self.widget(kind='kpi', name='Round trip', decimals='2', legend='show',
                    refresh_interval='60', target_display='progress',
                    target_value=7, higher_is_better=False, sort_order='label_asc',
                    period_mode='range', date_from='2026-01-01',
                    date_to='2026-03-31',
                    date_field_id=self.amount_field('x_day').id)
        definition = self.board.with_user(self.owner).export_definition()
        report = self.env['dashboard.board'].with_user(self.owner).import_definitions(
            definition)
        copy = self.env['dashboard.board'].browse(report['board_ids']).widget_ids
        self.assertEqual(len(copy), 1)
        self.assertEqual(
            [copy.decimals, copy.legend, copy.refresh_interval, copy.target_display,
             copy.target_value, copy.higher_is_better, copy.sort_order,
             copy.period_mode, str(copy.date_from), str(copy.date_to)],
            ['2', 'show', '60', 'progress', 7, False, 'label_asc', 'range',
             '2026-01-01', '2026-03-31'])
