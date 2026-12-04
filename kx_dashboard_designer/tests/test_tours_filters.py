"""Browser tours for the step-C screens, one per role, each run as that user.

Filter groups and defaults, conditions on exposed fields (a record searched as
the reader), saving, renaming and deleting one's own filters, offering one to
everyone (editors only), drill-down with its breadcrumb and the last level's
click-through, defining filterable fields and drill levels as a designer, and
"Open with" as an administrator.
"""

import json

from odoo.fields import Command
from odoo.tests import HttpCase, tagged

from .common import DashboardFixture

POSITIONS = {
    'Contacts': (0, 0, 3, 4),
    'By type': (3, 0, 6, 7),
    'Countries': (9, 0, 3, 4),
    'Contact list': (0, 7, 12, 6),
}


@tagged('post_install', '-at_install')
class TestFilterTours(DashboardFixture, HttpCase):

    browser_size = '1920x1080'

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.setup_dashboard_fixture()
        env = cls.env
        belgium, france = env.ref('base.be'), env.ref('base.fr')
        alpha, beta, gamma = cls.partners
        alpha.country_id = belgium
        beta.country_id = belgium
        gamma.country_id = france
        for board in (cls.d1, cls.d2):
            for widget in board.widget_ids:
                column, row, width, height = POSITIONS[widget.name]
                widget.write({'column': column, 'row': row, 'width': width,
                              'height': height})
        partner_type = cls._field('res.partner', 'type')
        country = cls._field('res.partner', 'country_id')
        Field = env['dashboard.filter.field']
        Field.create({'board_id': cls.d1.id, 'name': 'Country', 'mapping_ids': [
            Command.create({'model_id': cls.partner_model, 'field_id': country.id})]})
        Field.create({'board_id': cls.d2.id, 'name': 'Kind', 'mapping_ids': [
            Command.create({'model_id': cls.partner_model,
                            'field_id': partner_type.id})]})
        Filter = env['dashboard.filter']
        Filter.create([{
            'board_id': cls.d1.id, 'name': 'Contacts', 'filter_group': 'Kind',
            'default_active': True, 'model_name': 'res.partner',
            'domain': "[('type', '=', 'contact')]", 'sequence': 1,
        }, {
            'board_id': cls.d1.id, 'name': 'Invoice addresses', 'filter_group': 'Kind',
            'model_name': 'res.partner', 'domain': "[('type', '=', 'invoice')]",
            'sequence': 2,
        }, {
            'board_id': cls.d2.id, 'name': 'Countries only',
            'model_name': 'res.country', 'domain': "[('code', '!=', False)]",
        }])
        cls.d1.widget_ids.filtered(lambda w: w.name == 'By type').write({
            'drill_ids': [Command.create({'group_field_id': country.id})]})
        # The shared filter of the step A fixture is not part of these tours.
        cls.d1_shared_filter.unlink()
        cls.contacts_action = env['ir.actions.act_window'].create({
            'name': 'DD contacts board', 'res_model': 'res.partner',
            'view_mode': 'kanban,list,form'})

    def test_reader_tour(self):
        self.start_tour('/odoo', 'dashboard_designer_c_reader_tour', login='dd_reader_group')
        mine = self.env['dashboard.filter'].search([('user_id', '=', self.reader_group.id)])
        self.assertEqual(mine.mapped('name'), ['My contact people'])

    def test_reader_user_tour(self):
        self.start_tour('/odoo', 'dashboard_designer_c_reader_user_tour', login='dd_reader_user')

    def test_outsider_tour(self):
        self.start_tour('/odoo', 'dashboard_designer_c_outsider_tour', login='dd_outsider')

    def test_owner_tour(self):
        self.start_tour('/odoo', 'dashboard_designer_c_owner_tour', login='dd_designer_owner')
        exposed = self.d2.filter_field_ids.filtered(lambda f: f.name == 'Type')
        self.assertEqual(exposed.mapping_ids.field_id.name, 'type')
        bar = self.d2.widget_ids.filtered(lambda w: w.name == 'By type')
        self.assertEqual(bar.drill_ids.group_field_id.name, 'country_id')
        shared = self.d2.filter_ids.filtered(lambda f: f.name == 'Only contacts')
        self.assertFalse(shared.user_id)
        self.assertEqual(shared.filter_group, 'Kind')
        self.assertTrue(shared.default_active)
        self.assertEqual(json.loads(shared.conditions), [
            {'field_ref': exposed.id, 'operator': 'is', 'value': 'contact'}])

    def test_editor_tour(self):
        self.start_tour('/odoo', 'dashboard_designer_c_editor_tour', login='dd_designer_editor')
        shared = self.d1.filter_ids.filtered(lambda f: f.name == 'Invoices for all')
        self.assertTrue(shared)
        self.assertFalse(shared.user_id)

    def test_designer_other_tour(self):
        self.start_tour('/odoo', 'dashboard_designer_c_designer_other_tour',
                        login='dd_designer_other')
        mine = self.d2.filter_ids.filtered(lambda f: f.name == 'Mine on D2')
        self.assertEqual(mine.user_id, self.other_designer)

    def test_admin_tour(self):
        self.start_tour('/odoo', 'dashboard_designer_c_admin_tour', login='dd_admin')
        tile = self.d2.widget_ids.filtered(lambda w: w.name == 'Contacts')
        self.assertEqual(tile.open_action_id, self.contacts_action)
