"""Data Conditions (1.1.14): formulas, and conditions on related models.

A formula is read by the module's own parser and compiled to SQL handed to
the ORM - never evaluated as Python - so every figure, series, comparison and
click of the widget keeps only the records it is true for, with the reader's
access rights and record rules, related models' included.
"""

import json

from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import AmountsFixture, DashboardCase
from ..models import formula as formula_tools


@tagged('post_install', '-at_install')
class TestFormula(AmountsFixture, DashboardCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.setup_amounts()
        cls.amount_ir_model = cls.env['ir.model']._get_id('x_dd_amount')
        cls.board = cls.env['dashboard.board'].create({
            'name': 'Formula', 'user_id': cls.owner.id})
        cls.rows = cls.amounts([
            {'name': 'A', 'amount': 100, 'quantity': 2, 'kind': 'a', 'day': '2026-01-10'},
            {'name': 'B', 'amount': 600, 'quantity': 1, 'kind': 'b', 'day': '2026-02-10',
             'currency': cls.usd},
            {'name': 'C', 'amount': 300, 'quantity': 5, 'kind': 'a', 'day': '2026-03-10'},
            {'name': 'D', 'amount': 0, 'quantity': 0},
        ])

    def widget(self, formula=False, kind='tile', **values):
        return self.env['dashboard.widget'].create({
            'board_id': self.board.id, 'name': values.pop('name', 'F'), 'kind': kind,
            'model_id': self.amount_ir_model, 'formula': formula, **values})

    def kept(self, formula, user=None):
        Amount = self.env['x_dd_amount'].with_user(user) if user else self.env['x_dd_amount']
        return sorted(Amount.search(
            formula_tools.formula_domain(self.env, 'x_dd_amount', formula)).mapped('x_name'))

    # --- what a formula keeps ---------------------------------------------------

    def test_arithmetic_comparisons_and_logic(self):
        cases = {
            "x_amount * x_quantity > 500": ['B', 'C'],
            "x_amount / x_quantity > 100": ['B'],             # D: 0 / 0 is no value
            "x_kind == 'a' or x_day >= '2026-02-01'": ['A', 'B', 'C'],
            "not (x_quantity > 1)": ['B', 'D'],
            "x_kind != 'a'": ['B', 'D'],                       # no kind is not 'a'
            "-x_amount < -200": ['B', 'C'],
            "(x_amount + 100) * 2 >= 800": ['B', 'C'],
            "x_amount - x_quantity * 100 > 0": ['B'],
            "x_day < '2026-02-01' AND x_amount > 50": ['A'],
            "x_kind == 'a' && !(x_quantity == 5)": ['A'],
        }
        for formula, expected in cases.items():
            with self.subTest(formula=formula):
                self.assertEqual(self.kept(formula), expected)

    def test_fields_of_a_related_model_and_record_ids(self):
        self.assertEqual(self.kept("x_currency_id.name == 'USD'"), ['B'])
        self.assertEqual(self.kept("x_currency_id == %d" % self.usd.id), ['B'])
        self.assertEqual(self.kept("x_currency_id.rounding > 0 and x_amount >= 300"), ['B', 'C'])

    def test_a_related_model_s_record_rules_hold_inside_a_formula(self):
        """A reader who cannot see the USD currency cannot filter on it either."""
        self.env['ir.rule'].create({
            'name': 'dd: EUR only', 'model_id': self.env['ir.model']._get_id('res.currency'),
            'domain_force': "[('name', '=', 'EUR')]", 'groups': [(6, 0, [self.g_sales.id])]})
        self.assertEqual(self.kept("x_currency_id.name == 'USD'"), ['B'])
        self.assertEqual(self.kept("x_currency_id.name == 'USD'", self.reader_group), [])
        self.assertEqual(self.kept("x_currency_id.name == 'EUR'", self.reader_group),
                         ['A', 'C', 'D'])

    def test_what_is_refused_and_how_it_is_said(self):
        refused = {
            "x_amount >": "expected",
            "__import__('os').system('ls')": "cannot be read",
            "x_amount > 1; DROP TABLE x_dd_amount": "cannot be read",
            "x_name > 5": "compares text with a number",
            "x_name * 2 > 1": "numbers only",
            "x_amount": "must say which records to keep",
            "1 < 2 < 3": "cannot be chained",
            "x_nothing > 1": "has no field",
            "x_kind.x_name == 'a'": "not a many-to-one",
            "x_day > 'tomorrow'": "is not a date",
            "x_amount > 'abc'": "is text",
            "(x_amount > 1": "parenthesis",
            "x_currency_id == 'USD'": "is text",
        }
        for formula, words in refused.items():
            with self.subTest(formula=formula):
                with self.assertRaises(ValidationError) as caught:
                    self.widget(formula)
                self.assertIn(words, str(caught.exception))
        # Nothing at all, or only spaces: no condition.
        self.assertEqual(formula_tools.formula_domain(self.env, 'x_dd_amount', '   '), [])

    def test_written_back_with_only_the_parentheses_it_needs(self):
        for text, tidy in (
                ("(x_amount*x_quantity)>500 and (x_kind=='a')", "x_amount * x_quantity > 500 and x_kind == 'a'"),
                ("x_amount - (x_quantity - 1) > 0", "x_amount - (x_quantity - 1) > 0"),
                ("(x_kind == 'a' or x_kind == 'b') and not x_quantity > 1",
                 "(x_kind == 'a' or x_kind == 'b') and not x_quantity > 1")):
            with self.subTest(text=text):
                self.assertEqual(formula_tools.describe(formula_tools.parse(text, self.env)), tidy)

    # --- applied to every figure --------------------------------------------------

    def test_a_tile_counts_and_sums_only_what_the_formula_keeps(self):
        tile = self.widget("x_amount * x_quantity > 500")
        self.assertEqual(tile.with_user(self.reader_group)._render_one()['value'], 2)
        total = self.widget("x_amount * x_quantity > 500", measure='sum',
                            measure_field_id=self.amount_field('x_amount').id)
        self.assertEqual(total.with_user(self.reader_group)._render_one()['value'], 900)

    def test_rules_and_formula_together(self):
        tile = self.widget("x_amount > 50", domain="[('x_kind', '=', 'a')]")
        self.assertEqual(tile.with_user(self.reader_group)._render_one()['value'], 2)
        self.assertIn("2 of the 2 records", tile.conditions_preview)
        self.assertIn("Formula: x_amount > 50", tile.conditions_preview)

    def test_a_chart_its_split_and_its_clicks(self):
        chart = self.widget("x_amount >= 100", kind='bar',
                            group_field_id=self.amount_field('x_kind').id,
                            sub_group_model_id=self.env['ir.model']._get_id('res.currency'),
                            sub_group_path='x_currency_id',
                            sub_group_field_id=self.env['ir.model.fields']._get('res.currency', 'name').id)
        figures = chart.with_user(self.reader_group)._render_one()
        self.assertFalse(figures['error'], figures['error'])
        json.dumps(figures)     # what the browser receives: no SQL in it
        by_series = {entry['label']: dict(zip(figures['labels'], entry['data']))
                     for entry in figures['series']}
        self.assertEqual(by_series['EUR'], {'a': 2, 'b': 0})
        self.assertEqual(by_series['USD'], {'a': 0, 'b': 1})
        Amount = self.env['x_dd_amount'].with_user(self.reader_group)
        for position, series_key in enumerate(figures['series_keys']):
            for index, key in enumerate(figures['keys']):
                with self.subTest(series=series_key, key=key):
                    action = chart.with_user(self.reader_group).action_open_records(
                        segment={'key': key, 'series_key': series_key})
                    json.dumps(action['domain'])
                    self.assertEqual(Amount.search_count(action['domain']),
                                     figures['series'][position]['data'][index])

    def test_the_preview_shows_a_broken_formula_in_words(self):
        result = self.env['dashboard.widget'].with_user(self.owner).preview_widget({
            'name': 'P', 'kind': 'tile', 'model_id': self.amount_ir_model,
            'formula': "x_amount >"})
        self.assertIn("expected", result['error'])
        result = self.env['dashboard.widget'].with_user(self.owner).preview_widget({
            'name': 'P', 'kind': 'tile', 'model_id': self.amount_ir_model,
            'formula': "x_amount >= 300"})
        self.assertFalse(result['error'], result['error'])
        self.assertEqual(result['value'], 2)

    def test_export_and_import_keep_the_formula(self):
        widget = self.widget("x_amount * x_quantity > 500")
        entry = widget._export_definition()
        self.assertEqual(entry['formula'], "x_amount * x_quantity > 500")
        values = self.env['dashboard.widget']._import_values(entry, self.board)
        self.assertEqual(values['formula'], "x_amount * x_quantity > 500")

    # --- the "Add a condition on" picker --------------------------------------------

    def test_conditions_reach_related_models_through_every_kind_of_relation(self):
        entries = self.env['dashboard.widget'].with_user(self.owner).picker_condition_models(
            'res.partner')
        self.assertEqual((entries[0]['model'], entries[0]['path']), ('res.partner', ''))
        routes = {(entry['model'], entry['path']): entry for entry in entries}
        country = routes[('res.country', 'country_id')]
        self.assertEqual(country['rule'], ['country_id.name', 'ilike', ''])
        self.assertIn(('res.partner.category', 'category_id'), routes,
                      "a many-to-many field leads to its model too")
        # Every rule the picker offers is a valid condition on the model.
        Partner = self.env['res.partner'].with_user(self.owner)
        for entry in entries:
            with self.subTest(route=entry['path']):
                Partner.search_count([tuple(entry['rule'])])
