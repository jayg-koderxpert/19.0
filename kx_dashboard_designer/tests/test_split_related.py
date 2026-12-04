"""Split By on a related model (1.1.10).

A chart on one model split by a field of a model its records lead to through
many-to-one fields: contacts by type, split by their country's name, or by
the currency of their country (res.partner -> res.country -> res.currency).
Every split is an ORM group-by along the path, read as the reader; clicking a
series opens exactly the records it counted.
"""

from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import DashboardCase


@tagged('post_install', '-at_install')
class TestSplitRelated(DashboardCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.board = cls.env['dashboard.board'].create({
            'name': 'Split related', 'user_id': cls.owner.id})
        be, fr, us = (cls.env.ref('base.%s' % code) for code in ('be', 'fr', 'us'))
        cls.env['res.partner'].create([
            {'name': 'DSR 1', 'type': 'contact', 'country_id': be.id},
            {'name': 'DSR 2', 'type': 'contact', 'country_id': fr.id},
            {'name': 'DSR 3', 'type': 'contact', 'country_id': us.id},
            {'name': 'DSR 4', 'type': 'invoice', 'country_id': be.id},
            {'name': 'DSR 5', 'type': 'invoice'},
        ])
        cls.currency_model = cls.env['ir.model']._get_id('res.currency')
        cls.country_model = cls.env['ir.model']._get_id('res.country')

    def chart(self, split_model, path, split_field, **values):
        return self.env['dashboard.widget'].create({
            'board_id': self.board.id, 'name': values.pop('name', 'Split'),
            'kind': 'bar', 'model_id': self.partner_model,
            'domain': "[('name', 'like', 'DSR ')]",
            'group_field_id': self._field('res.partner', 'type').id,
            'sub_group_model_id': split_model,
            'sub_group_path': path,
            'sub_group_field_id': split_field.id, **values})

    def series(self, widget):
        figures = widget.with_user(self.reader_group)._render_one()
        self.assertFalse(figures['error'], figures['error'])
        return figures, {
            entry['label']: dict(zip(figures['labels'], entry['data']))
            for entry in figures['series']}

    # --- the picker ----------------------------------------------------------

    def test_the_picker_offers_the_model_then_the_models_it_leads_to(self):
        entries = self.env['dashboard.widget'].with_user(self.owner).picker_split_models(
            'res.partner')
        self.assertEqual((entries[0]['model'], entries[0]['path']), ('res.partner', ''),
                         "the widget's own model first")
        routes = {(entry['model'], entry['path']) for entry in entries}
        self.assertIn(('res.country', 'country_id'), routes)
        self.assertIn(('res.currency', 'country_id.currency_id'), routes,
                      "two steps away: the currency of the contact's country")
        depths = [entry['depth'] for entry in entries]
        self.assertEqual(depths, sorted(depths), "nearest first")
        self.assertLessEqual(max(depths), 3)
        country = next(entry for entry in entries
                       if entry['path'] == 'country_id.currency_id')
        self.assertIn('›', country['via'], "the route is shown, field by field")
        Widget = self.env['dashboard.widget']
        for entry in entries:
            with self.subTest(route=entry['path']):
                self.assertEqual(Widget._follow_split_path('res.partner', entry['path']),
                                 entry['model'], "every route leads where it says")
                self.assertFalse(entry['model'].startswith('ir.'),
                                 "only models the policy allows")

    def test_several_routes_to_one_model_are_each_offered(self):
        entries = self.env['dashboard.widget'].with_user(self.owner).picker_split_models(
            'res.partner')
        to_users = [entry for entry in entries if entry['model'] == 'res.users']
        self.assertGreater(len(to_users), 1, "salesperson, created by...: different splits")
        self.assertEqual(len({entry['path'] for entry in to_users}), len(to_users))
        self.assertTrue(to_users[-1]['path'].endswith(('create_uid', 'write_uid')),
                        "created / updated by come last")

    # --- the figures -----------------------------------------------------------

    def test_split_by_a_field_of_a_related_model(self):
        widget = self.chart(self.country_model, 'country_id',
                            self._field('res.country', 'name'))
        _figures, by_series = self.series(widget)
        self.assertEqual(by_series['Belgium'], {'Contact': 1, 'Invoice': 1})
        self.assertEqual(by_series['France']['Contact'], 1)
        self.assertEqual(by_series['None']['Invoice'], 1, "no country: its own series")

    def test_split_two_steps_away(self):
        widget = self.chart(self.currency_model, 'country_id.currency_id',
                            self._field('res.currency', 'name'))
        _figures, by_series = self.series(widget)
        self.assertEqual(by_series['EUR'], {'Contact': 2, 'Invoice': 1})
        self.assertEqual(by_series['USD']['Contact'], 1)

    def test_a_series_opens_exactly_the_records_it_counted(self):
        widget = self.chart(self.currency_model, 'country_id.currency_id',
                            self._field('res.currency', 'name'))
        figures = widget.with_user(self.reader_group)._render_one()
        Partner = self.env['res.partner'].with_user(self.reader_group)
        for position, series_key in enumerate(figures['series_keys']):
            for index, key in enumerate(figures['keys']):
                with self.subTest(series=series_key, key=key):
                    action = widget.with_user(self.reader_group).action_open_records(
                        segment={'key': key, 'series_key': series_key})
                    self.assertEqual(Partner.search_count(action['domain']),
                                     figures['series'][position]['data'][index])

    def test_the_old_split_on_the_widgets_own_model_still_works(self):
        widget = self.chart(self.partner_model, False, self._field('res.partner', 'country_id'))
        _figures, by_series = self.series(widget)
        self.assertEqual(by_series['Belgium']['Contact'], 1)

    # --- what is refused ---------------------------------------------------------

    def test_a_path_that_is_not_many_to_one_fields_is_refused(self):
        for path in ('name', 'country_id.name', 'child_ids', 'country_id..currency_id',
                     'a.b.c.d', 'country_id; drop table'):
            with self.subTest(path=path), self.assertRaises(ValidationError):
                self.chart(self.currency_model, path, self._field('res.currency', 'name'))

    def test_the_model_must_be_where_the_path_leads(self):
        with self.assertRaises(ValidationError):
            self.chart(self.country_model, 'country_id.currency_id',
                       self._field('res.country', 'name'))

    def test_the_split_field_must_belong_to_the_split_model(self):
        with self.assertRaises(ValidationError):
            self.chart(self.country_model, 'country_id', self._field('res.partner', 'type'))

    def test_a_path_needs_its_model(self):
        with self.assertRaises(ValidationError):
            self.chart(False, 'country_id', self._field('res.country', 'name'))

    # --- export and import ---------------------------------------------------------

    def test_export_and_import_keep_the_route(self):
        widget = self.chart(self.currency_model, 'country_id.currency_id',
                            self._field('res.currency', 'name'))
        entry = widget._export_definition()
        self.assertEqual((entry['sub_group_model'], entry['sub_group_path'],
                          entry['sub_group_field']),
                         ('res.currency', 'country_id.currency_id', 'name'))
        values = self.env['dashboard.widget']._import_values(entry, self.board)
        self.assertEqual(values['sub_group_model_id'], self.currency_model)
        self.assertEqual(values['sub_group_path'], 'country_id.currency_id')
        self.assertEqual(values['sub_group_field_id'], self._field('res.currency', 'name').id)
        # A route that leads elsewhere is refused, in words.
        with self.assertRaises(Exception):
            self.env['dashboard.widget']._import_values(
                dict(entry, sub_group_model='res.country'), self.board)
