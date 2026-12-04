"""The live preview in the widget form (spec 4.8): the same checks as a save,
figures read as the user, and nothing ever written."""

from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import DashboardCase


@tagged('post_install', '-at_install')
class TestPreview(DashboardCase):

    def preview(self, user=None, **values):
        values.setdefault('board_id', self.d1.id)
        values.setdefault('name', 'Preview')
        values.setdefault('model_id', self.partner_model)
        return self.env['dashboard.widget'].with_user(user or self.owner).preview_widget(
            values)

    def counts(self):
        return (self.env['dashboard.widget'].with_context(active_test=False).search_count([]),
                self.env['dashboard.widget.column'].search_count([]))

    def test_a_preview_draws_the_figures_and_writes_nothing(self):
        before = self.counts()
        figures = self.preview(kind='bar', domain="[('name', 'like', 'DDX ')]",
                               group_field_id=self._field('res.partner', 'type').id)
        self.assertFalse(figures['error'], figures['error'])
        self.assertEqual(dict(zip(figures['labels'], figures['series'][0]['data'])),
                         {'Contact': 2, 'Invoice': 1})
        self.assertTrue(figures['preview'])
        self.assertFalse(figures['id'])
        self.assertNotIn('domain', figures)
        self.assertEqual(self.counts(), before)

    def test_a_list_preview_with_its_columns(self):
        before = self.counts()
        figures = self.preview(kind='list', domain="[('name', 'like', 'DDX ')]",
                               page_size=5, columns=[
                                   {'field_id': self._field('res.partner', 'name').id,
                                    'label': 'Who', 'sequence': 1}])
        self.assertFalse(figures['error'], figures['error'])
        self.assertEqual(figures['columns'][0]['label'], 'Who')
        self.assertEqual(len(figures['rows']), 3)
        self.assertEqual(self.counts(), before)

    def test_the_preview_reads_as_the_user(self):
        """Two designers, one under a record rule: two different numbers."""
        self.env['ir.rule'].create({
            'name': 'DD contacts only', 'model_id': self.partner_model,
            'domain_force': "[('type', '=', 'contact')]",
            'groups': [(4, self.g_sales.id)]})
        self.owner.group_ids = [(4, self.g_sales.id)]
        tile = {'kind': 'tile', 'domain': "[('name', 'like', 'DDX ')]",
                'board_id': self.d2.id}
        self.assertEqual(self.preview(self.owner, **tile)['value'], 2)
        self.assertEqual(self.preview(self.env.ref('base.user_admin'), **tile)['value'], 3)

    def test_a_model_the_user_cannot_read_says_so_in_the_frame(self):
        figures = self.preview(model_id=self.env['ir.model']._get_id('decimal.precision'),
                               kind='tile')
        self.assertIn('do not have access', figures['error'])

    def test_the_model_policy_applies_to_a_preview(self):
        figures = self.preview(model_id=self.env['ir.model']._get_id(
            'ir.config_parameter'), kind='tile')
        self.assertIn('policy', figures['error'])

    def test_the_save_checks_apply_and_come_back_in_words(self):
        cases = [
            ({'kind': 'bar'}, 'group by'),
            ({'kind': 'tile', 'icon': 'fa-x d-none'}, 'Font Awesome'),
            ({'kind': 'tile', 'measure': 'sum'}, 'needs a field'),
            ({'kind': 'tile', 'domain': "[('nope', '=', 1)]"}, 'nope'),
            ({'kind': 'tile', 'domain': "__import__('os')"}, 'could not be read'),
            ({'kind': 'tile', 'unit': 'currency'}, 'currency'),
            ({'kind': 'tile', 'measure_field_id': self._field('res.country', 'code').id,
              'measure': 'sum'}, 'belongs to'),
            ({'kind': 'list', 'page_size': 2}, 'Rows Per Page'),
        ]
        for values, words in cases:
            with self.subTest(values=values):
                figures = self.preview(**values)
                self.assertIn(words, figures['error'] or '')

    def test_a_list_without_columns_says_where_to_add_them(self):
        """[added in 1.1.0 step D4] Switching a widget to List in the form used
        to show "... is a list, so it needs at least one column." with the
        Columns tab far below and not named. The preview now says where."""
        before = self.counts()
        words = 'Add at least one column on the Columns tab below.'
        figures = self.preview(kind='list', domain="[('name', 'like', 'DDX ')]")
        self.assertIn(words, figures['error'])
        # A line whose field is not chosen yet is no column.
        figures = self.preview(kind='list', columns=[{'field_id': False, 'label': 'Who'}])
        self.assertIn(words, figures['error'])
        # Nothing to say about columns before there is a model.
        figures = self.preview(kind='list', model_id=False)
        self.assertIn('Choose a model', figures['error'])
        # One column is enough.
        figures = self.preview(kind='list', columns=[
            {'field_id': self._field('res.partner', 'name').id}])
        self.assertFalse(figures['error'], figures['error'])
        self.assertEqual(self.counts(), before)
        # On the dashboard, whose readers have no Columns tab, the words stay.
        widget = self.env['dashboard.widget'].create({
            'board_id': self.d1.id, 'name': 'No columns', 'kind': 'list',
            'model_id': self.partner_model})
        error = widget.with_user(self.owner)._render_one()['error']
        self.assertIn('is a list, so it needs at least one column', error)
        self.assertNotIn('Columns tab', error)

    def test_no_model_yet_asks_for_one(self):
        figures = self.preview(model_id=False, kind='tile')
        self.assertIn('Choose a model', figures['error'])

    def test_readers_get_no_preview(self):
        with self.assertRaises(AccessError):
            self.preview(self.reader_group, kind='tile')

    def test_a_dashboard_the_designer_cannot_open_is_refused(self):
        with self.assertRaises(AccessError):
            self.preview(self.other_designer, kind='tile', board_id=self.d1.id)

    def test_unknown_keys_are_ignored(self):
        before = self.counts()
        figures = self.preview(kind='tile', domain="[('name', 'like', 'DDX ')]",
                               menu_published=True, user_id=self.outsider.id,
                               write_uid=1)
        self.assertEqual(figures['value'], 3)
        self.assertEqual(self.counts(), before)
        self.assertFalse(self.d1.menu_published)

    def test_the_preview_follows_the_dashboard_s_custom_dates(self):
        self.d2.write({'period': 'custom', 'date_from': '2000-01-01',
                       'date_to': '2000-01-31'})
        figures = self.preview(kind='tile', board_id=self.d2.id,
                               domain="[('name', 'like', 'DDX ')]",
                               date_field_id=self._field('res.partner', 'create_date').id)
        self.assertEqual(figures['value'], 0)
        self.assertIn('2000', figures['subtitle'])
