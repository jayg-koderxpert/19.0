"""Browser tours for the step-B screens, one per role, each run as that user.

Switcher and My Dashboards, Between Two Dates, the clicked-segment
click-through, the Add-widget dialog with the model picker and the live
preview for a designer who is not an administrator, Arrange with Discard and
Save, editing a widget from its card, the import screen, the Sharing page's
warnings, and the phone layout.
"""

from odoo.fields import Command
from odoo.tests import HttpCase, tagged

from .common import DashboardFixture

#: Where the fixture's widgets sit, so a drag has somewhere to go and a
#: Discard has somewhere to come back to.
POSITIONS = {
    'Contacts': (0, 0, 3, 4),
    'By type': (3, 0, 6, 7),
    'Countries': (9, 0, 3, 4),
    'Contact list': (0, 7, 12, 6),
    'Dated contacts': (0, 4, 3, 3),
}


class Phase1TourCase(DashboardFixture, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.setup_dashboard_fixture()
        for board in (cls.d1, cls.d2):
            cls.env['dashboard.widget'].create({
                'board_id': board.id, 'name': 'Dated contacts', 'kind': 'tile',
                'model_id': cls.partner_model, 'domain': "[('name', 'like', 'DDX ')]",
                'date_field_id': cls._field('res.partner', 'create_date').id,
            })
            for widget in board.widget_ids:
                column, row, width, height = POSITIONS[widget.name]
                widget.write({'column': column, 'row': row, 'width': width,
                              'height': height})
        # An editor who has since lost the Designer role.
        cls.lapsed = cls._make_user('dd_lapsed', [cls.designer_group])
        cls.d1.editor_ids = [Command.link(cls.lapsed.id)]
        cls.lapsed.group_ids = [Command.link(cls.env.ref('base.group_user').id),
                                Command.unlink(cls.designer_group.id)]


@tagged('post_install', '-at_install')
class TestPhase1Tours(Phase1TourCase):

    browser_size = '1920x1080'

    def test_reader_tour(self):
        self.start_tour('/odoo', 'dashboard_designer_b_reader_tour', login='dd_reader_group')

    def test_outsider_tour(self):
        self.start_tour('/odoo', 'dashboard_designer_b_outsider_tour', login='dd_outsider')

    def test_owner_tour(self):
        self.start_tour('/odoo', 'dashboard_designer_b_owner_tour', login='dd_designer_owner')
        tile = self.env['dashboard.widget'].search([('name', '=', 'Tour tile renamed')])
        self.assertEqual(tile.board_id, self.d2)
        self.assertEqual(tile.model_name, 'res.country')
        self.assertEqual(tile.measure, 'sum')
        self.assertEqual(tile.measure_field_id.name, 'phone_code')
        self.assertEqual(tile.icon, 'fa-globe')
        contacts = self.d2.widget_ids.filtered(lambda w: w.name == 'Contacts')
        self.assertGreaterEqual(contacts.row, 10, "the saved drag")
        self.assertFalse(self.d2.layout_compact, "turned off in the tour, saved with the layout")
        self.assertEqual(self.d2.layout_revision, 2)
        imported = self.env['dashboard.board'].search([('name', '=', 'Tour import')])
        self.assertEqual(imported.user_id, self.owner)
        self.assertEqual(imported.audience_user_ids, self.owner)
        self.assertEqual(len(imported.widget_ids), 1)

    def test_editor_tour(self):
        self.start_tour('/odoo', 'dashboard_designer_b_editor_tour', login='dd_designer_editor')
        self.assertTrue(self.d1.widget_ids.filtered(
            lambda w: w.name == 'Contacts edited'))

    def test_admin_tour(self):
        self.start_tour(
            '/odoo/action-kx_dashboard_designer.dashboard_board_action/%s' % self.d1.id,
            'dashboard_designer_b_admin_tour', login='dd_admin')


@tagged('post_install', '-at_install')
class TestPhoneTour(Phase1TourCase):

    browser_size = '375x667'

    def test_phone_tour(self):
        self.start_tour('/odoo/action-kx_dashboard_designer.action_my_dashboards',
                        'dashboard_designer_b_phone_tour', login='dd_designer_owner')
