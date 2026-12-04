"""The 1.0.0 surface the wallboard module relies on (spec section 8)."""

from odoo.tests import tagged

from .common import DashboardCase

#: Every key 1.0.0 returned. 1.1.0 may add keys, never drop one.
BOARD_KEYS_100 = {'id', 'name', 'note', 'period', 'periods', 'refresh_interval',
                  'can_design', 'filters', 'widgets'}
WIDGET_KEYS_100 = {'id', 'name', 'kind', 'colour', 'icon', 'column', 'row',
                   'width', 'height', 'click_through', 'model', 'subtitle',
                   'error'}


@tagged('post_install', '-at_install')
class TestCompatibility(DashboardCase):

    def test_load_board_keeps_its_positional_signature(self):
        Board = self.env['dashboard.board'].with_user(self.reader_group)
        Board.load_board(self.d1.id)
        Board.load_board(self.d1.id, 'this_month', [])
        Board.load_board(self.d1.id, 'this_month', [self.d1_shared_filter.id])

    def test_the_payload_is_a_superset_of_1_0_0(self):
        payload = self.env['dashboard.board'].with_user(
            self.reader_group).load_board(self.d1.id)
        self.assertLessEqual(BOARD_KEYS_100, set(payload))
        for widget in payload['widgets']:
            self.assertLessEqual(WIDGET_KEYS_100, set(widget))

    def test_render_one_and_subtitle_keep_their_signatures(self):
        widget = self.d1_widget.with_user(self.reader_group)
        rendered = widget._render_one('this_month', [])
        self.assertFalse(rendered['error'], rendered['error'])
        self.assertTrue(widget._subtitle('this_month'))
        self.assertTrue(widget._render(period='all', filter_ids=[]))

    def test_load_widget_and_click_through_still_work(self):
        Board = self.env['dashboard.board'].with_user(self.reader_user)
        self.assertEqual(Board.load_widget(self.d1_widget.id)['id'], self.d1_widget.id)
        action = self.d1_widget.with_user(self.reader_user).action_open_records()
        self.assertEqual(action['res_model'], 'res.partner')

    def test_the_view_anchors_the_wallboard_inherits_are_still_there(self):
        board_form = self.env.ref('kx_dashboard_designer.dashboard_board_view_form')
        arch = board_form.arch_db
        self.assertIn('name="action_open"', arch)
        self.assertIn('name="refresh_interval"', arch)
        widget_form = self.env.ref('kx_dashboard_designer.dashboard_widget_view_form')
        self.assertIn('name="model_id"', widget_form.arch_db)
