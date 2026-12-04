"""What step D2's screenshots found, fixed in 1.1.0 step D3.

* D2-1: a drill-down level is drawn as the kind configured for it, and going
  back up draws the parent's kind again. The server already sent each level's
  kind; the chart kept the type it was created with.
* D2-2: a scatter chart draws its points. Chart.js gives a scatter chart a
  numeric horizontal axis, where the groups' names had no position.
* O-2: the widget form asks for an Interval only for a date group-by.

The canvas is checked in the browser (tours here, Hoot in
``static/tests/dashboard_designer_charts.test.js``); the figures each level
sends, and the field type the form reads, are checked in Python.
"""

from odoo.fields import Command
from odoo.tests import HttpCase, TransactionCase, tagged

from .common import AmountsFixture, DashboardFixture

POSITIONS = {
    'Amounts by year': (0, 0, 6, 7), 'Amounts scatter': (6, 0, 6, 7),
    'Contacts': (0, 7, 3, 4), 'By type': (3, 7, 6, 7),
    'Countries': (9, 7, 3, 4), 'Contact list': (0, 14, 12, 6),
}


class ChartKindsFixture(AmountsFixture, DashboardFixture):

    @classmethod
    def setup_chart_kinds(cls):
        env = cls.env
        cls.setup_amounts()
        cls.amounts([
            {'name': 'DK Alpha', 'amount': 100, 'day': '2026-03-10'},
            {'name': 'DK Beta', 'amount': 250, 'day': '2026-03-20'},
            {'name': 'DK Gamma', 'amount': 40, 'day': '2026-10-05'},
            {'name': 'DK Delta', 'amount': 75, 'day': '2025-06-01'},
        ])
        field = cls.amount_field
        domain = "[('x_name', 'like', 'DK ')]"
        Widget = env['dashboard.widget']
        cls.by_year = Widget.create({
            'board_id': cls.d1.id, 'name': 'Amounts by year', 'kind': 'bar',
            'model_id': cls.amount_model.id, 'domain': domain,
            'measure': 'sum', 'measure_field_id': field('x_amount').id,
            'group_field_id': field('x_day').id, 'group_interval': 'year',
            'drill_ids': [
                Command.create({'group_field_id': field('x_day').id,
                                'group_interval': 'month', 'kind': 'line',
                                'sequence': 1}),
                Command.create({'group_field_id': field('x_day').id,
                                'group_interval': 'day', 'kind': 'pie',
                                'sequence': 2}),
            ],
        })
        cls.scatter = Widget.create({
            'board_id': cls.d1.id, 'name': 'Amounts scatter', 'kind': 'scatter',
            'model_id': cls.amount_model.id, 'domain': domain,
            'measure': 'sum', 'measure_field_id': field('x_amount').id,
            'group_field_id': field('x_name').id,
        })


@tagged('post_install', '-at_install')
class TestChartKinds(ChartKindsFixture, TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.setup_dashboard_fixture()
        cls.setup_chart_kinds()

    def drilled(self, path, user=None):
        widget = self.by_year.with_user(user or self.reader_group).with_context(
            dashboard_designer_drill=path)
        figures = widget._render_one()
        self.assertFalse(figures['error'], figures['error'])
        return figures

    def test_each_drill_level_sends_its_own_kind(self):
        top = self.drilled(None)
        self.assertEqual((top['kind'], top['labels']), ('bar', ['2025', '2026']))
        year = top['keys'][1]
        month = self.drilled([{'key': year}])
        self.assertEqual(month['kind'], 'line')
        self.assertEqual(len(month['labels']), 2)
        day = self.drilled([{'key': year}, {'key': month['keys'][0]}])
        self.assertEqual(day['kind'], 'pie')
        self.assertEqual(day['series'][0]['data'], [100, 250])
        self.assertEqual(self.drilled(None)['kind'], 'bar')

    def test_a_level_without_a_kind_is_drawn_like_the_widget(self):
        self.by_year.drill_ids[0].kind = False
        month = self.drilled([{'key': self.drilled(None)['keys'][1]}])
        self.assertEqual(month['kind'], 'bar')

    def test_a_scatter_chart_sends_one_figure_per_group(self):
        figures = self.scatter.with_user(self.reader_group)._render_one()
        self.assertEqual(figures['kind'], 'scatter')
        self.assertEqual(sorted(figures['labels']),
                         ['DK Alpha', 'DK Beta', 'DK Delta', 'DK Gamma'])
        self.assertEqual(sorted(figures['series'][0]['data']), [40, 75, 100, 250])

    def test_a_stacked_column_chart_reads_what_a_bar_chart_reads(self):
        """Stacking is drawing only: the same groups, series and figures."""
        bar = self.by_year.with_user(self.reader_group)._render_one()
        self.by_year.kind = 'stacked_bar'
        stacked = self.by_year.with_user(self.reader_group)._render_one()
        self.assertEqual(stacked['kind'], 'stacked_bar')
        for key in ('labels', 'keys', 'series'):
            self.assertEqual(stacked[key], bar[key], key)
        self.assertIn(('stacked_bar', 'Stacked Column Chart'),
                      self.env['dashboard.widget']._fields['kind'].selection)

    def test_the_form_knows_whether_the_group_by_is_a_date(self):
        """The Interval field shows only for a date or datetime group-by; the
        type is read as the designer, who cannot read ir.model.fields."""
        owner = self.env['dashboard.widget'].with_user(self.owner)
        self.assertEqual(owner.browse(self.by_year.id).group_field_type, 'date')
        self.assertEqual(owner.browse(self.scatter.id).group_field_type, 'char')
        created = self._field('res.partner', 'create_date')
        draft = owner.new({'group_field_id': created.id})
        self.assertEqual(draft.group_field_type, 'datetime')
        self.assertFalse(owner.new({}).group_field_type)


@tagged('post_install', '-at_install')
class TestChartKindsTours(ChartKindsFixture, HttpCase):

    browser_size = '1920x1080'

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.setup_dashboard_fixture()
        cls.setup_chart_kinds()
        for widget in cls.d1.widget_ids:
            column, row, width, height = POSITIONS[widget.name]
            widget.write({'column': column, 'row': row, 'width': width,
                          'height': height})

    def test_a_reader_sees_each_level_in_its_kind_and_scatter_points(self):
        self.start_tour('/odoo', 'dashboard_designer_d3_chart_kinds_tour',
                        login='dd_reader_group')

    def test_a_designer_is_asked_for_an_interval_only_for_a_date(self):
        self.start_tour('/odoo', 'dashboard_designer_d3_interval_tour',
                        login='dd_designer_owner')
        self.assertEqual(self.scatter.group_field_id.name, 'x_name',
                         "the form was closed without saving")
