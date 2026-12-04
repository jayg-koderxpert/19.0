"""1.1.15: distinct counts, calculated measures, % of total and running
totals, pivot tables, combo charts, slicers and cross-filtering, data alerts
and scheduled reports.

Every figure is checked against what the records say, read as the person the
figure is for.
"""

import base64
import io
import json
from datetime import datetime

from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import AmountsFixture, DashboardCase


@tagged('post_install', '-at_install')
class TestBI(AmountsFixture, DashboardCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.setup_amounts()
        cls.amount_model = cls.env['ir.model']._get_id('x_dd_amount')
        cls.board = cls.env['dashboard.board'].create({
            'name': 'BI', 'user_id': cls.owner.id, 'period': 'all'})
        # kind a: 100 x2, 300 x5 (EUR); kind b: 600 x1 (USD), 50 x4 (EUR);
        # no kind: 0 x0 (EUR)
        cls.rows = cls.amounts([
            {'name': 'A', 'amount': 100, 'quantity': 2, 'kind': 'a'},
            {'name': 'B', 'amount': 600, 'quantity': 1, 'kind': 'b', 'currency': cls.usd},
            {'name': 'C', 'amount': 300, 'quantity': 5, 'kind': 'a'},
            {'name': 'D', 'amount': 50, 'quantity': 4, 'kind': 'b'},
            {'name': 'E', 'amount': 0, 'quantity': 0},
        ])

    def widget(self, **values):
        base = {'board_id': self.board.id, 'name': values.pop('name', 'W'),
                'model_id': self.amount_model, 'kind': 'tile'}
        base.update(values)
        return self.env['dashboard.widget'].create(base)

    def field(self, name, model='x_dd_amount'):
        return self.env['ir.model.fields']._get(model, name).id

    def figures(self, widget, user=None, **context):
        result = widget.with_user(user or self.reader_group).with_context(**context)._render_one('all')
        self.assertFalse(result.get('error'), result.get('error'))
        json.dumps(result)
        return result

    def chart(self, **values):
        values.setdefault('kind', 'bar')
        values.setdefault('group_field_id', self.field('x_kind'))
        return self.widget(**values)

    def by_label(self, figures, index=0):
        return dict(zip(figures['labels'], figures['series'][index]['data']))

    # --- distinct counts ----------------------------------------------------------

    def test_a_distinct_count(self):
        tile = self.widget(measure='count_distinct', measure_field_id=self.field('x_currency_id'))
        self.assertEqual(self.figures(tile)['value'], 2)
        chart = self.chart(measure='count_distinct', measure_field_id=self.field('x_currency_id'))
        self.assertEqual(self.by_label(self.figures(chart)), {'b': 2, 'a': 1, 'None': 1})
        self.assertIn('Distinct count', self.figures(tile)['subtitle'])

    def test_a_distinct_count_never_adds_series_up(self):
        """Values of several series do not add up to a distinct count: the
        series past the shown ones are left out and said, not summed."""
        chart = self.chart(measure='count_distinct', measure_field_id=self.field('x_name'))
        self.assertFalse(chart._measure().additive)

    # --- calculated measures -----------------------------------------------------------

    def test_a_calculated_measure(self):
        tile = self.widget(measure='formula', measure_formula='sum(x_amount) / sum(x_quantity)')
        self.assertAlmostEqual(self.figures(tile)['value'], 1050 / 12)
        chart = self.chart(measure='formula', measure_formula='sum(x_amount) / count()')
        figures = self.figures(chart)
        self.assertEqual(figures['labels'], ['b', 'a', 'None'], "largest first, sorted after reading")
        self.assertEqual(figures['series'][0]['data'], [325, 200, 0])
        self.assertIn('sum(x_amount) / count()', figures['subtitle'])

    def test_a_calculated_measure_by_zero_has_no_value(self):
        chart = self.chart(measure='formula', measure_formula='sum(x_amount) / sum(x_quantity)')
        self.assertIsNone(self.by_label(self.figures(chart))['None'])

    def test_a_calculated_pie_folds_others_exactly(self):
        pie = self.chart(kind='pie', limit=1, measure='formula',
                         measure_formula='sum(x_amount) - sum(x_quantity)')
        figures = self.figures(pie)
        self.assertEqual(figures['labels'], ['b', 'Others'])
        self.assertEqual(figures['series'][0]['data'], [645, 393])

    def test_calculated_measures_are_refused_in_words(self):
        for formula, words in (('sum(x_name)', 'reads numbers'),
                               ('x_amount > 1', 'made of aggregates'),
                               ('median(x_amount)', 'not an aggregate'),
                               ('count(x_amount)', 'takes no field'),
                               ('sum(x_currency_id.rounding)', "widget's own model"),
                               ('', 'needs its formula')):
            with self.subTest(formula=formula), self.assertRaises(ValidationError) as caught:
                self.widget(measure='formula', measure_formula=formula)
            self.assertIn(words, str(caught.exception))
        with self.assertRaises(ValidationError):
            self.widget(formula='sum(x_amount) > 1')     # an aggregate in a filter

    # --- % of total, running total ------------------------------------------------------

    def test_percent_of_total_counts_the_groups_not_shown(self):
        chart = self.chart(measure='sum', measure_field_id=self.field('x_amount'),
                           show_as='percent', limit=1)
        figures = self.figures(chart)
        self.assertEqual(figures['show_as'], 'percent')
        self.assertAlmostEqual(figures['series'][0]['data'][0], 650 / 1050 * 100)

    def test_a_running_total_along_the_axis(self):
        chart = self.chart(measure='sum', measure_field_id=self.field('x_amount'),
                           show_as='running', sort_order='label_asc')
        figures = self.figures(chart)
        self.assertEqual(figures['labels'], ['a', 'b', 'None'])
        self.assertEqual(figures['series'][0]['data'], [400, 1050, 1050])

    def test_show_values_as_is_for_counts_and_sums(self):
        with self.assertRaises(ValidationError):
            self.chart(measure='avg', measure_field_id=self.field('x_amount'), show_as='percent')
        with self.assertRaises(ValidationError):
            self.chart(kind='pie', show_as='running')
        with self.assertRaises(ValidationError):
            self.widget(show_as='percent')

    # --- pivot tables -------------------------------------------------------------------

    def pivot(self, **values):
        values.setdefault('measure', 'sum')
        values.setdefault('measure_field_id', self.field('x_amount'))
        return self.chart(
            kind='pivot', sub_group_model_id=self.env['ir.model']._get_id('res.currency'),
            sub_group_path='x_currency_id',
            sub_group_field_id=self.field('name', 'res.currency'), **values)

    def test_a_pivot_table_with_its_totals(self):
        figures = self.figures(self.pivot())
        pivot = figures['pivot']
        self.assertEqual([column['label'] for column in pivot['columns']], ['EUR', 'USD'])
        rows = {row['label']: (row['cells'], row['total']) for row in pivot['rows']}
        self.assertEqual(rows['a'], ([400, None], 400))
        self.assertEqual(rows['b'], ([50, 600], 650))
        self.assertEqual([column['total'] for column in pivot['columns']], [450, 600])
        self.assertEqual(pivot['total'], 1050)

    def test_a_pivot_s_totals_are_read_not_added(self):
        """An average's total is the average of the records, not of the cells."""
        pivot = self.figures(self.pivot(measure='avg'))['pivot']
        rows = {row['label']: row['total'] for row in pivot['rows']}
        self.assertEqual(rows['b'], 325)
        self.assertEqual(pivot['total'], 210)

    def test_a_pivot_cell_opens_exactly_its_records(self):
        widget = self.pivot(measure='count', measure_field_id=False)
        figures = self.figures(widget)
        Amount = self.env['x_dd_amount'].with_user(self.reader_group)
        for row in figures['pivot']['rows']:
            for index, column in enumerate(figures['pivot']['columns']):
                with self.subTest(row=row['label'], column=column['label']):
                    action = widget.with_user(self.reader_group).action_open_records(
                        segment={'key': row['key'], 'series_key': column['key']})
                    self.assertEqual(Amount.search_count(action['domain']), row['cells'][index] or 0)

    def test_a_pivot_as_percent_and_exported(self):
        widget = self.pivot(show_as='percent')
        pivot = self.figures(widget)['pivot']
        self.assertEqual(pivot['total'], 100.0)
        headings, rows = widget.with_user(self.reader_group)._export_table('all', [])
        self.assertEqual(headings, ['Kind', 'EUR', 'USD', 'Total'])
        self.assertEqual(rows[-1][0], 'Total')

    # --- combo charts -------------------------------------------------------------------

    def test_a_combo_chart_draws_a_line_measure(self):
        combo = self.chart(kind='combo', measure='sum', measure_field_id=self.field('x_amount'),
                           line_measure='formula', line_measure_formula='sum(x_quantity)')
        figures = self.figures(combo)
        self.assertEqual([entry.get('type') for entry in figures['series']], ['bar', 'line'])
        line = dict(zip(figures['labels'], figures['series'][1]['data']))
        self.assertEqual(line, {'b': 5, 'a': 7, 'None': 0})
        with self.assertRaises(ValidationError):
            self.chart(kind='combo', line_measure='sum')      # a sum of what?

    # --- slicers and cross-filtering ----------------------------------------------------

    def test_a_slicer_lists_values_and_filters_the_others(self):
        slicer = self.chart(kind='slicer')
        values = self.figures(slicer)['values']
        self.assertEqual({value['label']: value['count'] for value in values},
                         {'a': 2, 'b': 2, 'None': 1})
        tile = self.widget(measure='sum', measure_field_id=self.field('x_amount'))
        selections = self.board._clean_selections([{'widget_id': slicer.id, 'keys': ['b']}])
        self.assertEqual(self.figures(tile, dashboard_designer_selections=selections)['value'], 650)
        # The slicer itself still lists every value.
        self.assertEqual(len(self.figures(
            slicer, dashboard_designer_selections=selections)['values']), 3)

    def test_a_clicked_bar_filters_the_rest_and_a_click_opens_only_those(self):
        chart = self.chart()
        tile = self.widget()
        figures = self.figures(chart)
        key = figures['keys'][figures['labels'].index('a')]
        selections = self.board._clean_selections([{'widget_id': chart.id, 'keys': [key]}])
        self.assertEqual(self.figures(tile, dashboard_designer_selections=selections)['value'], 2)
        action = tile.with_user(self.reader_group).action_open_records(selections=selections)
        self.assertEqual(self.env['x_dd_amount'].search_count(action['domain']), 2)

    def test_a_selection_fits_other_models_by_field_or_says_so(self):
        """A selection on res.partner's country narrows a widget on another
        model with a country field, and says it does not apply elsewhere."""
        countries = self.env['dashboard.widget'].create({
            'board_id': self.board.id, 'name': 'By country', 'kind': 'slicer',
            'model_id': self.partner_model,
            'group_field_id': self.field('country_id', 'res.partner')})
        on_states = self.env['dashboard.widget'].create({
            'board_id': self.board.id, 'name': 'States', 'kind': 'tile',
            'model_id': self.env['ir.model']._get_id('res.country.state')})
        belgium = self.env.ref('base.be')
        selections = self.board._clean_selections([{'widget_id': countries.id, 'keys': [belgium.id]}])
        states = self.figures(on_states, dashboard_designer_selections=selections)
        self.assertEqual(states['value'],
                         self.env['res.country.state'].search_count([('country_id', '=', belgium.id)]))
        amounts = self.figures(self.widget(), dashboard_designer_selections=selections)
        self.assertEqual(amounts['not_filtered'], ['By country: Belgium'])
        self.assertEqual(amounts['value'], 5)

    def test_selections_are_checked(self):
        chart = self.chart()
        tile = self.widget()
        clean = self.board._clean_selections([
            {'widget_id': chart.id, 'keys': [{'others': True}]},     # not a plain key
            {'widget_id': 999999, 'keys': ['a']},                    # not on this board
            {'widget_id': chart.id, 'keys': ['a'] * 200},            # too many
            'nonsense',
        ])
        self.assertEqual(clean, [])
        # A key that does not fit the field is left out, not an error.
        bad = self.board._clean_selections([{'widget_id': chart.id, 'keys': [12345]}])
        self.assertEqual(self.figures(tile, dashboard_designer_selections=bad)['value'], 5)

    # --- data alerts ----------------------------------------------------------------------

    def alert(self, user=None, **values):
        tile = values.pop('widget', None) or self.widget(measure='sum',
                                                         measure_field_id=self.field('x_amount'))
        return self.env['dashboard.alert'].with_user(user or self.reader_group).create({
            'widget_id': tile.id, 'operator': '>', 'threshold': 1000, **values})

    def notified(self, user):
        return self.env['mail.message'].sudo().search_count([
            ('partner_ids', 'in', user.partner_id.ids), ('subject', 'like', 'Alert:')])

    def test_an_alert_tells_once_then_re_arms(self):
        alert = self.alert()
        self.assertTrue(alert._check())
        self.assertEqual((alert.state, alert.last_value, self.notified(self.reader_group)),
                         ('met', 1050, 1))
        alert._check()                                # still above: not told again
        self.assertEqual(self.notified(self.reader_group), 1)
        alert.threshold = 5000
        self.assertFalse(alert._check())
        self.assertEqual(alert.state, 'waiting')
        alert.threshold = 1000
        alert._check()                                # crossed again: told again
        self.assertEqual(self.notified(self.reader_group), 2)

    def test_an_alert_reads_the_figure_as_its_person(self):
        self.env['ir.rule'].create({
            'name': 'dd: EUR only', 'model_id': self.amount_model,
            'domain_force': "[('x_currency_id.name', '=', 'EUR')]",
            'groups': [(6, 0, [self.g_sales.id])]})
        alert = self.alert()
        alert._check()
        self.assertEqual((alert.last_value, alert.state), (450, 'waiting'))

    def test_alerts_are_personal(self):
        with self.assertRaises(ValidationError):
            self.alert(user_id=self.owner.id)
        with self.assertRaises(ValidationError):
            self.alert(widget=self.chart())           # one figure only
        mine = self.alert()
        self.assertFalse(self.env['dashboard.alert'].with_user(self.owner).search(
            [('id', '=', mine.id)]))

    def test_the_alert_job_checks_what_is_due(self):
        alert = self.alert()
        alert.sudo().next_check = datetime(2020, 1, 1)
        self.env['dashboard.alert']._cron_check()
        self.assertEqual(alert.state, 'met')
        self.assertGreater(alert.next_check, datetime(2020, 1, 2))

    # --- scheduled reports ----------------------------------------------------------------

    def test_a_scheduled_report_emails_a_workbook_read_as_each_recipient(self):
        import openpyxl                                       # noqa: PLC0415
        self.widget(name='Total', measure='sum', measure_field_id=self.field('x_amount'))
        self.pivot(name='Grid')
        self.env['ir.rule'].create({
            'name': 'dd: EUR only', 'model_id': self.amount_model,
            'domain_force': "[('x_currency_id.name', '=', 'EUR')]",
            'groups': [(6, 0, [self.g_sales.id])]})
        schedule = self.env['dashboard.schedule'].with_user(self.owner).create({
            'board_id': self.board.id, 'user_ids': [(6, 0, (self.owner | self.reader_group).ids)],
            'frequency': 'weekly'})
        before = self.env['mail.mail'].sudo().search([]).ids
        self.assertTrue(schedule._send(), schedule.last_error)
        mails = self.env['mail.mail'].sudo().search([('id', 'not in', before)])
        self.assertEqual(len(mails), 2)
        totals = {}
        for mail in mails:
            attachment = mail.attachment_ids
            self.assertTrue(attachment.name.endswith('.xlsx'))
            book = openpyxl.load_workbook(io.BytesIO(base64.b64decode(attachment.datas)))
            self.assertEqual(book.sheetnames, ['Total', 'Grid'])
            totals[mail.email_to] = book['Total'].cell(row=2, column=2).value
        self.assertEqual(sorted(totals.values()), [450, 1050], "each read with their own rights")

    def test_only_editors_email_others(self):
        Schedule = self.env['dashboard.schedule']
        mine = Schedule.with_user(self.reader_group).create({'board_id': self.board.id})
        self.assertEqual(mine.user_ids, self.reader_group)
        with self.assertRaises(ValidationError):
            Schedule.with_user(self.reader_group).create({
                'board_id': self.board.id, 'user_ids': [(6, 0, [self.owner.id])]})

    def test_the_next_run(self):
        schedule = self.env['dashboard.schedule'].create({
            'board_id': self.board.id, 'frequency': 'weekly', 'weekday': '0', 'hour': 7,
            'tz': 'UTC'})
        # Wednesday 2026-11-25 10:00 UTC: next Monday 07:00.
        self.assertEqual(schedule._next_after(datetime(2026, 11, 25, 10)), datetime(2026, 11, 30, 7))
        schedule.write({'frequency': 'monthly', 'month_day': 1})
        self.assertEqual(schedule._next_after(datetime(2026, 11, 25, 10)), datetime(2026, 12, 1, 7))
        schedule.write({'frequency': 'daily', 'tz': 'Asia/Kolkata'})
        # 07:00 in Kolkata is 01:30 UTC.
        self.assertEqual(schedule._next_after(datetime(2026, 11, 25, 10)), datetime(2026, 11, 26, 1, 30))

    # --- dot columns, range charts, reference lines (1.1.16) ----------------------------

    def test_a_dot_column_chart_reads_like_a_bar_chart_with_a_headline(self):
        bars = self.figures(self.chart(measure='sum', measure_field_id=self.field('x_amount')))
        dots = self.figures(self.chart(kind='dot_column', measure='sum',
                                       measure_field_id=self.field('x_amount')))
        self.assertEqual((dots['labels'], dots['series']), (bars['labels'], bars['series']))
        self.assertEqual(dots['headline'], {'value': 1050})

    def test_a_range_chart_reads_lowest_average_highest(self):
        widget = self.chart(kind='range', measure_field_id=self.field('x_amount'),
                            reference_line=True, reference_value=500)
        figures = self.figures(widget)
        by = {label: (figures['series'][0]['low'][index], figures['series'][0]['data'][index],
                      figures['series'][0]['high'][index])
              for index, label in enumerate(figures['labels'])}
        self.assertEqual(by['a'], (100, 200, 300))
        self.assertEqual(by['b'], (50, 325, 600))
        self.assertEqual(figures['headline'], {'value': 210})
        self.assertEqual(figures['reference'], 500)
        self.assertIn('Average of Amount', figures['subtitle'])
        headings, rows = widget.with_user(self.reader_group)._export_table('all', [])
        self.assertEqual(headings[1:4], ['W: lowest', 'W: average', 'W: highest'])

    def test_a_range_chart_split_by_currency(self):
        figures = self.figures(self.chart(
            kind='range', measure_field_id=self.field('x_amount'),
            sub_group_model_id=self.env['ir.model']._get_id('res.currency'), sub_group_path='x_currency_id',
            sub_group_field_id=self.field('name', 'res.currency')))
        series = {entry['label']: entry for entry in figures['series']}
        b = figures['labels'].index('b')
        self.assertEqual((series['USD']['low'][b], series['USD']['high'][b]), (600, 600))
        self.assertEqual((series['EUR']['low'][b], series['EUR']['high'][b]), (50, 50))

    def test_a_range_chart_needs_a_number_field_and_no_show_as(self):
        with self.assertRaises(ValidationError):
            self.chart(kind='range')
        with self.assertRaises(ValidationError):
            self.chart(kind='range', measure='sum', measure_field_id=self.field('x_amount'),
                       show_as='percent')

    def test_no_reference_line_where_there_is_no_value_axis(self):
        pie = self.figures(self.chart(kind='pie', reference_line=True, reference_value=2))
        self.assertIsNone(pie['reference'])

