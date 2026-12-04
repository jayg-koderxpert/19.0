"""The widget form's model and field pickers (orchestrator decision 1).

Ordinary employees - designers who are not administrators among them - cannot
read ir.model or ir.model.fields, and the access rules must not be widened. The
pickers are server methods instead: models the policy allows *and* the user may
read, fields through fields_get as the user.
"""

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from odoo.addons.kx_dashboard_designer.models import domain_tools

from .common import DashboardCase


@tagged('post_install', '-at_install')
class TestPickers(DashboardCase):

    def models(self, user):
        return {entry['model']: entry
                for entry in self.env['dashboard.widget'].with_user(user).picker_models()}

    def fields(self, user, model, role):
        return {entry['name']: entry for entry in self.env['dashboard.widget'].with_user(
            user).picker_fields(model, role)}

    def test_a_non_admin_designer_gets_models_without_reading_ir_model(self):
        with self.assertRaises(AccessError):
            self.env['ir.model'].with_user(self.owner).search_read([], ['model'])
        models = self.models(self.owner)
        self.assertIn('res.partner', models)
        self.assertIn('res.country', models)
        partner = models['res.partner']
        self.assertEqual(partner['id'], self.partner_model)
        self.assertIn('res.partner', partner['label'])

    def test_the_policy_s_refusals_are_not_offered(self):
        models = self.models(self.owner)
        for name in ('ir.config_parameter', 'res.users.log', 'bus.bus',
                     'dashboard.board', 'dashboard.widget'):
            self.assertNotIn(name, models)
        self.assertFalse([name for name in models
                          if self.env[name]._transient or self.env[name]._abstract])

    def test_a_model_the_designer_cannot_read_is_not_offered(self):
        unreadable = [name for name in domain_tools.allowed_model_names(self.env)
                      if not domain_tools.may_read_model(
                          self.env(user=self.owner), name)]
        self.assertTrue(unreadable, "the fixture needs one model employees cannot read")
        models = self.models(self.owner)
        for name in unreadable:
            self.assertNotIn(name, models)
        # A Settings administrator reads more, and is offered more.
        self.assertIn(unreadable[0], self.models(self.env.ref('base.user_admin')))

    def test_the_admin_exception_adds_a_model_to_the_picker(self):
        self.assertNotIn('ir.config_parameter', self.models(self.dd_admin))
        self.env['dashboard.model.policy'].with_user(self.dd_admin).create(
            {'model_name': 'ir.config_parameter'})
        # Allowed now, but still offered only to who may read it.
        self.assertNotIn('ir.config_parameter', self.models(self.owner))
        self.assertIn('ir.config_parameter',
                      self.models(self.env.ref('base.user_admin')))

    def test_readers_get_no_picker(self):
        for user in (self.reader_group, self.outsider):
            with self.assertRaises(AccessError):
                self.env['dashboard.widget'].with_user(user).picker_models()
            with self.assertRaises(AccessError):
                self.env['dashboard.widget'].with_user(user).picker_fields(
                    'res.partner', 'group')

    def test_each_role_offers_its_own_types(self):
        measure = self.fields(self.owner, 'res.partner', 'measure')
        self.assertIn('partner_latitude', measure)
        self.assertNotIn('name', measure)
        self.assertTrue(all(entry['type'] in ('integer', 'float', 'monetary')
                            for entry in measure.values()))
        group = self.fields(self.owner, 'res.partner', 'group')
        self.assertIn('type', group)
        self.assertIn('country_id', group)
        self.assertNotIn('category_id', group)          # many2many
        date = self.fields(self.owner, 'res.partner', 'date')
        self.assertIn('create_date', date)
        self.assertTrue(all(entry['type'] in ('date', 'datetime')
                            for entry in date.values()))
        split = self.fields(self.owner, 'res.partner', 'split')
        self.assertIn('type', split)
        self.assertIn('name', split, "text splits too (1.1.10)")
        self.assertNotIn('create_date', split)
        column = self.fields(self.owner, 'res.partner', 'column')
        self.assertIn('email', column)
        self.assertNotIn('child_ids', column)           # one2many

    def test_ids_are_the_ir_model_fields_ids(self):
        group = self.fields(self.owner, 'res.partner', 'group')
        self.assertEqual(group['type']['id'], self._field('res.partner', 'type').id)

    def test_only_stored_fields_are_offered(self):
        column = self.fields(self.owner, 'res.partner', 'column')
        self.assertNotIn('display_name', column)
        self.assertNotIn('commercial_company_name', {
            name for name, field in self.env['res.partner']._fields.items()
            if not field.store} & set(column))

    def test_a_field_restricted_to_a_group_is_not_offered(self):
        restricted = [name for name, field in self.env['res.users']._fields.items()
                      if field.groups and field.store]
        self.assertTrue(restricted)
        column = self.fields(self.owner, 'res.users', 'column')
        for name in restricted:
            self.assertNotIn(name, column)

    def test_a_refused_model_has_no_fields_to_offer(self):
        with self.assertRaises(ValidationError):
            self.fields(self.owner, 'ir.config_parameter', 'column')
        with self.assertRaises(ValidationError):
            self.fields(self.owner, 'decimal.precision', 'column')

    def test_an_unknown_role_is_refused(self):
        with self.assertRaises(UserError):
            self.fields(self.owner, 'res.partner', 'everything')

    def test_no_model_means_no_fields(self):
        self.assertEqual(self.env['dashboard.widget'].with_user(
            self.owner).picker_fields(False, 'group'), [])

    def test_the_model_domain_matches_the_picker(self):
        domain = self.d2.widget_ids[0].with_user(self.owner).model_domain
        offered = {entry['id'] for entry in self.env['dashboard.widget'].with_user(
            self.owner).picker_models()}
        self.assertEqual(set(domain[0][2]), offered)
