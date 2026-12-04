"""One failing or slow widget never breaks the others (S4, S13, B10)."""

from unittest.mock import patch

from odoo.tests import tagged
from odoo.tools import mute_logger

from odoo.addons.kx_dashboard_designer.models import dashboard_widget

from .common import DashboardCase

Widget = dashboard_widget.DashboardWidget


@tagged('post_install', '-at_install')
class TestIsolation(DashboardCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.board = cls.env['dashboard.board'].create({
            'name': 'Isolation', 'user_id': cls.owner.id})
        cls.first, cls.middle, cls.last = cls.env['dashboard.widget'].create([{
            'board_id': cls.board.id, 'name': name, 'kind': 'tile',
            'model_id': cls.partner_model, 'domain': "[('name', 'like', 'DDX ')]",
        } for name in ('First', 'Middle', 'Last')])

    def _patched(self, behaviour):
        """Make only the middle widget's figures misbehave."""
        original = Widget._figures
        middle_id = self.middle.id

        def figures(widget, period, filter_ids):
            if widget.id == middle_id:
                return behaviour(widget)
            return original(widget, period, filter_ids)
        return patch.object(Widget, '_figures', figures)

    def _timeout(self):
        self.env.cr.execute("SHOW statement_timeout")
        return self.env.cr.fetchone()[0]

    def test_a_database_error_stays_on_its_own_card(self):
        """A DataError aborts the transaction it runs in. In its savepoint, the
        widgets after it still render and the transaction stays usable."""
        def broken(widget):
            widget.env.cr.execute("SELECT 'not a date'::date")

        with self._patched(broken), mute_logger(
                'odoo.addons.kx_dashboard_designer.models.dashboard_widget',
                'odoo.sql_db'):
            payload = self.env['dashboard.board'].with_user(
                self.reader_group).load_board(self.board.id)
        by_name = {entry['name']: entry for entry in payload['widgets']}
        self.assertEqual(by_name['First']['value'], 3)
        self.assertEqual(by_name['Last']['value'], 3)
        self.assertTrue(by_name['Middle']['error'])
        self.env.cr.execute("SELECT 1")
        self.assertEqual(self.env.cr.fetchone()[0], 1)

    def test_a_slow_widget_is_stopped_and_the_timeout_is_put_back(self):
        before = self._timeout()

        def slow(widget):
            widget.env.cr.execute("SELECT pg_sleep(0.3)")
            return {'value': 1}

        with self._patched(slow), \
                patch.object(dashboard_widget, 'WIDGET_TIMEOUT_MS', 50), \
                mute_logger('odoo.sql_db'):
            payload = self.env['dashboard.board'].with_user(
                self.reader_group).load_board(self.board.id)
        by_name = {entry['name']: entry for entry in payload['widgets']}
        self.assertIn('longer than', by_name['Middle']['error'])
        self.assertEqual(by_name['First']['value'], 3)
        self.assertEqual(by_name['Last']['value'], 3)
        self.assertEqual(self._timeout(), before,
                         "SET LOCAL survives a released savepoint; the previous "
                         "timeout must be restored explicitly")

    def test_the_timeout_is_in_force_while_a_widget_runs(self):
        seen = {}

        def spy(widget):
            seen['timeout'] = self._timeout()
            return {'value': 0}

        with self._patched(spy):
            self.middle._render_one()
        self.assertEqual(seen['timeout'], '15s')
        self.assertNotEqual(self._timeout(), '15s')

    def test_an_unexpected_error_shows_a_reference_and_no_internals(self):
        """S13: the details go to the log, the card gets a reference."""
        def explode(widget):
            raise RuntimeError('relation "secret_table" does not exist; '
                               'SELECT password FROM res_users')

        with self._patched(explode), self.assertLogs(
                'odoo.addons.kx_dashboard_designer.models.dashboard_widget',
                level='INFO') as logs:
            rendered = self.middle.with_user(self.reader_group)._render_one()
        self.assertIn('error reference', rendered['error'])
        self.assertNotIn('secret_table', rendered['error'])
        self.assertNotIn('SELECT', rendered['error'])
        reference = rendered['error'].split('error reference ')[1].rstrip(').')
        self.assertTrue(any(reference in line for line in logs.output))
        self.assertTrue(any('secret_table' in line for line in logs.output))

    def test_a_user_error_keeps_its_own_words(self):
        """Access, validation and user errors are for the reader to read."""
        widget = self.env['dashboard.widget'].create({
            'board_id': self.board.id, 'name': 'Empty list', 'kind': 'list',
            'model_id': self.partner_model})
        self.assertIn('at least one column', widget._render_one()['error'])

    def test_an_unknown_period_is_refused_in_words(self):
        widget = self.env['dashboard.widget'].create({
            'board_id': self.board.id, 'name': 'Dated', 'kind': 'tile',
            'model_id': self.partner_model,
            'date_field_id': self._field('res.partner', 'create_date').id})
        self.assertIn('not a period', widget._render_one(period='whenever')['error'])
