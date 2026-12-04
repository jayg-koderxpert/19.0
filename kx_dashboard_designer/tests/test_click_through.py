"""Clicking one bar, point or slice opens that segment's records (spec 4.6).

For every key type the records the click opens are exactly the records the
segment counted: ``search_count`` of the returned domain equals the bar. Keys
come back from the browser, so every one is checked against its field's type
before it becomes a condition.
"""

from odoo.exceptions import AccessError, UserError
from odoo.fields import Command
from odoo.tests import tagged

from .common import AmountsFixture, DashboardCase


@tagged('post_install', '-at_install')
class TestClickThrough(AmountsFixture, DashboardCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.board = cls.env['dashboard.board'].create({
            'name': 'Click', 'user_id': cls.owner.id})
        cls.be = cls.env.ref('base.be')
        cls.fr = cls.env.ref('base.fr')
        cls.env['res.partner'].create([
            {'name': 'DDC 1', 'type': 'contact', 'country_id': cls.be.id,
             'is_company': True, 'ref': 'R1', 'color': 1},
            {'name': 'DDC 2', 'type': 'contact', 'country_id': cls.be.id,
             'ref': 'R1', 'color': 2},
            {'name': 'DDC 3', 'type': 'invoice', 'country_id': cls.fr.id,
             'ref': 'R2', 'color': 2},
            {'name': 'DDC 4', 'type': 'delivery', 'color': 3},
            {'name': 'DDC 5', 'type': 'other', 'color': 4},
        ])

    def chart(self, group, kind='bar', **values):
        return self.env['dashboard.widget'].create({
            'board_id': self.board.id, 'name': values.pop('name', 'Chart'),
            'kind': kind, 'model_id': self.partner_model,
            'domain': values.pop('domain', "[('name', 'like', 'DDC ')]"),
            'group_field_id': self._field('res.partner', group).id, **values})

    def opened(self, widget, segment, user=None):
        action = widget.with_user(user or self.reader_group).action_open_records(
            segment=segment)
        return action, self.env['res.partner'].with_user(
            user or self.reader_group).search_count(action['domain'])

    def assert_every_segment_matches(self, widget, user=None):
        figures = widget.with_user(user or self.reader_group)._render_one()
        self.assertFalse(figures['error'], figures['error'])
        for key, value in zip(figures['keys'], figures['series'][0]['data']):
            with self.subTest(key=key):
                _action, count = self.opened(widget, {'key': key}, user)
                self.assertEqual(count, value)
        return figures

    # --- every key type -------------------------------------------------

    def test_a_many2one_segment(self):
        figures = self.assert_every_segment_matches(self.chart('country_id'))
        self.assertIn(self.be.id, figures['keys'])
        self.assertIn(None, figures['keys'], "DDC 4 and 5 have no country")

    def test_a_selection_segment(self):
        self.assert_every_segment_matches(self.chart('type'))

    def test_a_boolean_segment(self):
        figures = self.assert_every_segment_matches(self.chart('is_company'))
        self.assertEqual(set(figures['keys']), {True, False})

    def test_a_char_segment(self):
        figures = self.assert_every_segment_matches(self.chart('ref'))
        self.assertIn('R1', figures['keys'])

    def test_an_integer_segment(self):
        self.assert_every_segment_matches(self.chart('color'))

    def test_a_date_bucket_in_a_zone_far_from_utc(self):
        """Grouping and the click use the same zone: a partner created just
        after midnight in Kolkata is on that day's bar, and opens from it."""
        self.reader_group.tz = 'Asia/Kolkata'
        self.env.cr.execute("""
            UPDATE res_partner SET create_date = CASE name
                WHEN 'DDC 1' THEN TIMESTAMP '2026-03-01 18:45:00'  -- 2 March 00:15 IST
                WHEN 'DDC 2' THEN TIMESTAMP '2026-03-01 18:15:00'  -- 1 March 23:45 IST
                ELSE TIMESTAMP '2026-03-05 10:00:00' END
             WHERE name LIKE 'DDC %%'
        """)
        self.env['res.partner'].invalidate_model(['create_date'])
        widget = self.chart('create_date', group_interval='day')
        figures = self.assert_every_segment_matches(widget)
        counts = dict(zip(figures['keys'], figures['series'][0]['data']))
        self.assertEqual(counts, {'2026-03-01 00:00:00': 1, '2026-03-02 00:00:00': 1,
                                  '2026-03-05 00:00:00': 3})
        action, count = self.opened(widget, {'key': '2026-03-02 00:00:00'})
        self.assertEqual(count, 1)
        self.assertIn(('create_date', '>=', '2026-03-01 18:30:00'), action['domain'])
        self.assertIn(('create_date', '<', '2026-03-02 18:30:00'), action['domain'])

    def test_a_month_bucket_on_a_date_field(self):
        self.setup_amounts()
        self.amounts([{'name': 'M a', 'day': '2026-01-31'},
                      {'name': 'M b', 'day': '2026-02-01'},
                      {'name': 'M c', 'day': '2026-02-28'}])
        widget = self.env['dashboard.widget'].create({
            'board_id': self.board.id, 'name': 'Months', 'kind': 'line',
            'model_id': self.amount_model.id, 'domain': "[('x_name', 'like', 'M ')]",
            'group_field_id': self.amount_field('x_day').id,
            'group_interval': 'month'})
        figures = widget.with_user(self.reader_group)._render_one()
        self.assertEqual(figures['keys'], ['2026-01-01', '2026-02-01'])
        action = widget.with_user(self.reader_group).action_open_records(
            segment={'key': '2026-02-01'})
        self.assertEqual(self.env['x_dd_amount'].search_count(action['domain']), 2)

    def test_the_none_segment(self):
        widget = self.chart('country_id')
        _action, count = self.opened(widget, {'key': None})
        self.assertEqual(count, 2)

    # --- Others -----------------------------------------------------------

    def test_the_others_slice_opens_what_the_pie_does_not_name(self):
        pie = self.chart('color', kind='pie', limit=2)
        figures = pie.with_user(self.reader_group)._render_one()
        self.assertEqual(figures['keys'][-1], {'others': True})
        others = figures['series'][0]['data'][-1]
        _action, count = self.opened(pie, {'key': {'others': True}})
        self.assertEqual(count, others)
        self.assertEqual(sum(figures['series'][0]['data']), 5)

    def test_others_includes_records_with_no_value(self):
        pie = self.chart('country_id', kind='pie', limit=1)
        figures = pie.with_user(self.reader_group)._render_one()
        shown = figures['keys'][0]
        _action, count = self.opened(pie, {'key': {'others': True}})
        self.assertEqual(count, 5 - figures['series'][0]['data'][0])
        self.assertTrue(shown is None or isinstance(shown, int))

    def test_a_split_series_and_its_others(self):
        countries = self.env['res.country'].search([], limit=12)
        self.env['res.partner'].create([
            {'name': 'DDS %02d' % index, 'type': 'contact', 'country_id': country.id}
            for index, country in enumerate(countries)])
        split = self.chart('type', domain="[('name', 'like', 'DDS ')]",
                           sub_group_field_id=self._field('res.partner', 'country_id').id)
        figures = split.with_user(self.reader_group)._render_one()
        self.assertEqual(figures['series_keys'][-1], {'others': True})
        contact = figures['keys'].index('contact')
        for position, series_key in enumerate(figures['series_keys']):
            with self.subTest(series=series_key):
                _action, count = self.opened(split, {'key': 'contact',
                                                     'series_key': series_key})
                self.assertEqual(count, figures['series'][position]['data'][contact])

    # --- what opens ---------------------------------------------------------

    def test_one_record_opens_its_form(self):
        action, count = self.opened(self.chart('type'), {'key': 'invoice'})
        self.assertEqual(count, 1)
        self.assertEqual(action['views'], [[False, 'form']])
        self.assertTrue(action['res_id'])
        action, _count = self.opened(self.chart('type'), {'key': 'contact'})
        self.assertNotIn('res_id', action)
        self.assertEqual(action['views'][0], [False, 'list'])

    def test_the_breadcrumb_names_the_widget_and_the_segment(self):
        action, _count = self.opened(self.chart('type', name='By type'),
                                     {'key': 'contact'})
        self.assertEqual(action['name'], 'By type - Contact')
        action, _count = self.opened(self.chart('country_id', name='By country'),
                                     {'key': self.be.id})
        self.assertEqual(action['name'], 'By country - %s' % self.be.display_name)

    def test_the_segment_is_read_as_the_reader(self):
        """A record rule the reader is under applies to what the click opens."""
        rule = self.env['ir.rule'].create({
            'name': 'DD only Belgium', 'model_id': self.partner_model,
            'domain_force': "[('country_id.code', '=', 'BE')]",
            'groups': [Command.link(self.g_sales.id)]})
        widget = self.chart('type')
        _action, count = self.opened(widget, {'key': 'contact'})
        self.assertEqual(count, 2)
        _action, count = self.opened(widget, {'key': 'invoice'})
        self.assertEqual(count, 0)
        rule.unlink()

    # --- tampering ---------------------------------------------------------

    def test_a_key_of_the_wrong_type_is_refused(self):
        cases = [
            ('country_id', {'key': str(self.be.id)}),
            ('country_id', {'key': True}),
            ('type', {'key': 'not-a-choice'}),
            ('type', {'key': 1}),
            ('is_company', {'key': 'yes'}),
            ('color', {'key': '2'}),
            ('create_date', {'key': '2026-03-01'}),
            ('create_date', {'key': "2026-03-01 00:00:00' OR 1=1"}),
            ('type', {'key': {'others': False}}),
            ('type', {'key': {'others': True, 'x': 1}}),
            ('type', {'key': 'contact', 'domain': [('id', '>', 0)]}),
            ('type', {'series_key': 'contact'}),
            ('type', {}),
            ('type', 'contact'),
        ]
        for group, segment in cases:
            with self.subTest(group=group, segment=segment):
                with self.assertRaises(UserError):
                    self.chart(group).with_user(self.reader_group).action_open_records(
                        segment=segment)

    def test_a_tile_has_no_segments(self):
        tile = self.env['dashboard.widget'].create({
            'board_id': self.board.id, 'name': 'Tile', 'kind': 'tile',
            'model_id': self.partner_model})
        with self.assertRaises(UserError):
            tile.with_user(self.reader_group).action_open_records(
                segment={'key': 'contact'})
        tile.with_user(self.reader_group).action_open_records()

    def test_an_outsider_cannot_click_through_d1(self):
        bar = self.d1.widget_ids.filtered(lambda w: w.kind == 'bar')
        with self.assertRaises(AccessError):
            bar.with_user(self.outsider).action_open_records(segment={'key': 'contact'})

    def test_the_period_and_filters_still_apply_to_a_segment(self):
        widget = self.chart('type', date_field_id=self._field(
            'res.partner', 'create_date').id, period='last_year')
        action, count = self.opened(widget, {'key': 'contact'})
        self.assertEqual(count, 0)
        self.assertTrue([term for term in action['domain']
                         if isinstance(term, tuple) and term[0] == 'create_date'])
