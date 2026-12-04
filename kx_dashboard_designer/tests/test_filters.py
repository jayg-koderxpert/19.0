"""Dashboard filters (spec 5.1, TEST_PLAN_OUTLINE 2.8).

Groups (OR inside, AND across), filters on by default, filters about one model,
filterable fields mapped onto several models, the reader's ad-hoc conditions
and saved filters - every figure read as the reader, every condition checked on
the server, and every refusal proved.
"""

import json

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.fields import Command
from odoo.tests import tagged

from .common import DashboardCase


class FilterCase(DashboardCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.belgium, cls.france = env.ref('base.be'), env.ref('base.fr')
        alpha, beta, gamma = cls.partners
        alpha.country_id = cls.belgium
        beta.country_id = cls.belgium
        gamma.country_id = cls.france
        cls.tile = cls.d1.widget_ids.filtered(lambda w: w.name == 'Contacts')
        cls.bar = cls.d1.widget_ids.filtered(lambda w: w.name == 'By type')
        cls.listing = cls.d1.widget_ids.filtered(lambda w: w.name == 'Contact list')
        cls.countries = cls.d1.widget_ids.filtered(lambda w: w.name == 'Countries')
        cls.countries.domain = "[('code', 'in', ['BE', 'FR', 'DE'])]"
        Field = env['dashboard.filter.field']
        # Name: a text field on both models the dashboard reads.
        cls.name_field = Field.create({
            'board_id': cls.d1.id, 'name': 'Name', 'mapping_ids': [
                Command.create({'model_id': cls.partner_model,
                                'field_id': cls._field('res.partner', 'name').id}),
                Command.create({'model_id': cls.country_model,
                                'field_id': cls._field('res.country', 'name').id}),
            ]})
        # Country: on contacts only - the countries widget has no mapping.
        cls.country_field = Field.create({
            'board_id': cls.d1.id, 'name': 'Country', 'mapping_ids': [
                Command.create({'model_id': cls.partner_model,
                                'field_id': cls._field('res.partner', 'country_id').id}),
            ]})
        Filter = env['dashboard.filter']
        cls.f_contact = Filter.create({
            'board_id': cls.d1.id, 'name': 'Kind: contact', 'filter_group': 'Kind',
            'model_name': 'res.partner', 'domain': "[('type', '=', 'contact')]"})
        cls.f_invoice = Filter.create({
            'board_id': cls.d1.id, 'name': 'Kind: invoice', 'filter_group': 'Kind',
            'model_name': 'res.partner', 'domain': "[('type', '=', 'invoice')]"})
        cls.f_alpha = Filter.create({
            'board_id': cls.d1.id, 'name': 'Named Alpha',
            'model_name': 'res.partner', 'domain': "[('name', '=', 'DDX Alpha')]"})
        cls.f_belgium = Filter.create({
            'board_id': cls.d1.id, 'name': 'Belgium only', 'filter_group': 'Where',
            'domain': "[('country_id.code', '=', 'BE')]"})

    def value(self, widget, user=None, filter_ids=(), conditions=None, **kwargs):
        widget = widget.with_user(user or self.reader_group)
        if conditions is not None:
            widget = widget.with_context(dashboard_designer_conditions=conditions)
        rendered = widget._render_one(filter_ids=list(filter_ids), **kwargs)
        self.assertFalse(rendered['error'], rendered['error'])
        return rendered

    def load(self, user=None, board=None, **kwargs):
        return self.env['dashboard.board'].with_user(user or self.reader_group) \
            .load_board((board or self.d1).id, **kwargs)

    def widget_in(self, payload, widget):
        return next(entry for entry in payload['widgets'] if entry['id'] == widget.id)

    def cond(self, field, operator, value=None):
        return {'field_ref': field.id, 'operator': operator, 'value': value}


@tagged('post_install', '-at_install')
class TestFilterGroups(FilterCase):

    def test_two_filters_in_one_group_are_or(self):
        both = self.value(self.tile, filter_ids=[self.f_contact.id, self.f_invoice.id])
        self.assertEqual(both['value'], 3)
        self.assertEqual(self.value(self.tile, filter_ids=[self.f_contact.id])['value'], 2)

    def test_a_filter_outside_the_group_is_and(self):
        rendered = self.value(self.tile, filter_ids=[
            self.f_contact.id, self.f_invoice.id, self.f_alpha.id])
        self.assertEqual(rendered['value'], 1)

    def test_two_groups_are_and(self):
        rendered = self.value(self.tile, filter_ids=[self.f_contact.id, self.f_belgium.id])
        self.assertEqual(rendered['value'], 1, "contacts AND Belgium: Alpha")

    def test_a_group_that_cannot_apply_whole_is_not_applied_at_all(self):
        """Belgium or France must not become Belgium only."""
        f_country = self.env['dashboard.filter'].create({
            'board_id': self.d1.id, 'name': 'Country records', 'filter_group': 'Kind',
            'model_name': 'res.country', 'domain': "[('code', '=', 'BE')]"})
        rendered = self.value(self.tile, filter_ids=[self.f_contact.id, f_country.id])
        self.assertEqual(rendered['value'], 3)
        self.assertEqual(rendered['not_filtered'], ['Kind'])

    def test_on_by_default_applies_when_nothing_is_chosen(self):
        self.f_contact.default_active = True
        payload = self.load()
        self.assertEqual(payload['active_filter_ids'], [self.f_contact.id])
        self.assertEqual(self.widget_in(payload, self.tile)['value'], 2)
        chosen = self.load(filter_ids=[])
        self.assertEqual(chosen['active_filter_ids'], [])
        self.assertEqual(self.widget_in(chosen, self.tile)['value'], 3,
                         "a reader switches a default filter off for themselves")
        entry = next(f for f in payload['filters'] if f['id'] == self.f_contact.id)
        self.assertTrue(entry['default_active'])
        self.assertEqual(entry['group'], 'Kind')

    def test_the_wallboard_call_gets_the_defaults_too(self):
        """1.0.0 callers (the wallboard) pass no filters: the defaults apply."""
        self.f_alpha.default_active = True
        payload = self.env['dashboard.board'].with_user(self.reader_group) \
            .load_board(self.d1.id)
        self.assertEqual(self.widget_in(payload, self.tile)['value'], 1)

    def test_a_filter_about_countries_does_not_touch_contacts(self):
        f_country = self.env['dashboard.filter'].create({
            'board_id': self.d1.id, 'name': 'Belgium record',
            'model_name': 'res.country', 'domain': "[('code', '=', 'BE')]"})
        contacts = self.value(self.tile, filter_ids=[f_country.id])
        self.assertEqual(contacts['value'], 3)
        self.assertEqual(contacts['not_filtered'], ['Belgium record'])
        countries = self.value(self.countries, filter_ids=[f_country.id])
        self.assertEqual(countries['value'], 1)
        self.assertNotIn('not_filtered', countries)

    def test_an_unscoped_filter_is_skipped_where_its_field_is_missing(self):
        contacts = self.value(self.tile, filter_ids=[self.f_belgium.id])
        self.assertEqual(contacts['value'], 2)
        countries = self.value(self.countries, filter_ids=[self.f_belgium.id])
        self.assertEqual(countries['value'], 3, "res.country has no country_id")
        self.assertEqual(countries['not_filtered'], ['Where'])

    def test_another_dashboard_s_filter_and_another_reader_s_are_ignored(self):
        other = self.env['dashboard.filter'].create({
            'board_id': self.d2.id, 'name': 'D2 filter',
            'domain': "[('name', '=', 'nobody')]"})
        mine = self.value(self.tile, user=self.reader_user, filter_ids=[
            other.id, self.d1_personal_filter.id, 999999])
        self.assertEqual(mine['value'], 3)
        self.assertNotIn('not_filtered', mine)


@tagged('post_install', '-at_install')
class TestConditions(FilterCase):

    def test_a_condition_applies_through_each_model_s_mapping(self):
        condition = [self.cond(self.name_field, 'contains', 'Bel')]
        countries = self.value(self.countries, conditions=condition)
        self.assertEqual(countries['value'], 1, "Belgium, through res.country.name")
        contacts = self.value(self.tile, conditions=condition)
        self.assertEqual(contacts['value'], 0, "no DDX contact is called Bel...")
        alpha = self.value(self.tile, conditions=[self.cond(self.name_field, 'contains', 'Alpha')])
        self.assertEqual(alpha['value'], 1)

    def test_a_widget_without_a_mapping_says_the_condition_was_not_applied(self):
        condition = [self.cond(self.country_field, 'is', self.belgium.id)]
        contacts = self.value(self.tile, conditions=condition)
        self.assertEqual(contacts['value'], 2)
        countries = self.value(self.countries, conditions=condition)
        self.assertEqual(countries['value'], 3)
        self.assertEqual(countries['not_filtered'], ['Country is Belgium'])

    def test_conditions_and_filters_and_the_period_combine(self):
        payload = self.load(filter_ids=[self.f_contact.id], conditions=[
            self.cond(self.country_field, 'is', self.belgium.id)])
        self.assertEqual(self.widget_in(payload, self.tile)['value'], 1)
        self.assertEqual(payload['conditions'][0]['label'], 'Country is Belgium')
        self.assertEqual(payload['conditions'][0]['field_ref'], self.country_field.id)

    def test_values_are_coerced(self):
        Filter = self.env['dashboard.filter'].with_user(self.reader_group)
        latitude = self.env['dashboard.filter.field'].create({
            'board_id': self.d1.id, 'name': 'Latitude', 'mapping_ids': [Command.create({
                'model_id': self.partner_model,
                'field_id': self._field('res.partner', 'partner_latitude').id})]})
        result = Filter._normalise_conditions(self.d1, [
            self.cond(latitude, '>=', 2),
            self.cond(self.name_field, 'is', 'DDX Alpha'),
            {'field_ref': self.d1_type_field.id, 'operator': 'set'},
        ])
        self.assertEqual(result[0]['value'], 2.0)
        self.assertIsInstance(result[0]['value'], float)
        self.assertEqual(result[2], {'field_ref': self.d1_type_field.id,
                                     'operator': 'set', 'value': None})

    def test_a_field_of_another_dashboard_is_refused(self):
        foreign = self.env['dashboard.filter.field'].create({
            'board_id': self.d2.id, 'name': 'Name', 'mapping_ids': [Command.create({
                'model_id': self.partner_model,
                'field_id': self._field('res.partner', 'name').id})]})
        with self.assertRaises(UserError):
            self.load(conditions=[self.cond(foreign, 'contains', 'DDX')])
        with self.assertRaises(UserError):
            self.env['dashboard.filter'].with_user(self.reader_group).save_personal(
                self.d1.id, 'Foreign', [self.cond(foreign, 'contains', 'DDX')])

    def test_an_operator_outside_the_type_s_list_is_refused(self):
        for condition in (self.cond(self.d1_type_field, 'contains', 'contact'),
                          self.cond(self.name_field, '>', 'x'),
                          self.cond(self.country_field, 'between', [1, 2])):
            with self.subTest(condition=condition):
                with self.assertRaises(ValidationError):
                    self.load(conditions=[condition])

    def test_bad_values_are_refused(self):
        for condition in (self.cond(self.d1_type_field, 'is', 'nonsense'),
                          self.cond(self.country_field, 'is', '1'),
                          self.cond(self.country_field, 'is', True),
                          self.cond(self.name_field, 'is', ['a']),
                          self.cond(self.name_field, 'is', 'x' * 300)):
            with self.subTest(condition=condition):
                with self.assertRaises(ValidationError):
                    self.load(conditions=[condition])

    def test_domain_text_or_unknown_keys_never_get_in(self):
        for conditions in ("[('id', '>', 0)]",
                           [{'field_ref': self.name_field.id, 'operator': 'is',
                             'value': 'x', 'domain': "[('id', '>', 0)]"}],
                           [{'field_ref': str(self.name_field.id), 'operator': 'is',
                             'value': 'x'}],
                           ['not a condition']):
            with self.subTest(conditions=conditions):
                with self.assertRaises(UserError):
                    self.load(conditions=conditions)

    def test_eleven_conditions_are_refused(self):
        with self.assertRaises(ValidationError):
            self.load(conditions=[self.cond(self.name_field, 'contains', 'D')] * 11)

    def test_a_record_the_reader_cannot_see_is_not_a_value(self):
        """Many2one choices are the reader's: a company they are not in is
        neither offered nor accepted."""
        company = self.env['dashboard.filter.field'].create({
            'board_id': self.d1.id, 'name': 'Company', 'mapping_ids': [Command.create({
                'model_id': self.partner_model,
                'field_id': self._field('res.partner', 'company_id').id})]})
        with self.assertRaises(UserError):
            self.load(conditions=[self.cond(company, 'is', self.company_b.id)])
        self.load(conditions=[self.cond(company, 'is', self.company_a.id)])

    def test_a_condition_whose_field_was_removed_is_skipped_and_counted(self):
        condition = [self.cond(self.country_field, 'is', self.belgium.id)]
        self.country_field.unlink()
        payload = self.load(conditions=condition)
        self.assertEqual(payload['skipped_conditions'], 1)
        self.assertEqual(payload['conditions'], [])
        self.assertEqual(self.widget_in(payload, self.tile)['value'], 3)

    def test_the_reader_is_offered_exposed_fields_only(self):
        payload = self.load()
        offered = {entry['name']: entry for entry in payload['filter_fields']}
        self.assertEqual(set(offered), {'Contact type', 'Name', 'Country'})
        self.assertEqual(offered['Country']['type'], 'many2one')
        self.assertEqual(offered['Country']['relation'], 'res.country')
        self.assertEqual(offered['Country']['operators'], ['is', 'is_not', 'set'])
        self.assertIn(['contact', 'Contact'], offered['Contact type']['selection'])
        self.assertEqual(offered['Name']['models'], ['res.partner', 'res.country'])

    def test_a_value_one_model_does_not_take_is_not_applied_there(self):
        """One exposed field over two selections: a value valid on contacts
        but not on countries narrows the contacts and is named on the
        countries widget."""
        kind = self.env['dashboard.filter.field'].create({
            'board_id': self.d1.id, 'name': 'Kind', 'mapping_ids': [
                Command.create({'model_id': self.partner_model,
                                'field_id': self._field('res.partner', 'type').id}),
                Command.create({'model_id': self.country_model,
                                'field_id': self._field('res.country',
                                                        'name_position').id}),
            ]})
        condition = [self.cond(kind, 'is', 'contact')]
        self.assertEqual(self.value(self.tile, conditions=condition)['value'], 2)
        countries = self.value(self.countries, conditions=condition)
        self.assertEqual(countries['value'], 3)
        self.assertEqual(countries['not_filtered'], ['Kind is Contact'])

    def test_datetime_between_covers_whole_days_in_the_reader_s_zone(self):
        domain = self.env['dashboard.filter'].with_context(tz='Asia/Kolkata') \
            .build_domain('res.partner', [{
                'field': 'create_date', 'operator': 'between',
                'value': ['2026-01-01', '2026-01-31']}])
        self.assertEqual(domain, [('create_date', '>=', '2025-12-31 18:30:00'),
                                  ('create_date', '<', '2026-01-31 18:30:00')])


@tagged('post_install', '-at_install')
class TestSavedFilters(FilterCase):

    def test_a_reader_saves_conditions_on_exposed_fields(self):
        Filter = self.env['dashboard.filter'].with_user(self.reader_group)
        filter_id = Filter.save_personal(self.d1.id, 'Belgian contacts', [
            self.cond(self.country_field, 'is', self.belgium.id),
            self.cond(self.d1_type_field, 'is', 'contact')])
        record = Filter.browse(filter_id)
        self.assertEqual(record.user_id, self.reader_group)
        self.assertEqual(json.loads(record.conditions)[0]['field_ref'],
                         self.country_field.id)
        self.assertEqual(record.domain, '[]')
        self.assertEqual(self.value(self.tile, filter_ids=[filter_id])['value'], 1)
        self.assertEqual(record.conditions_summary,
                         'Country is Belgium, Contact type is Contact')

    def test_a_field_named_on_a_model_must_be_exposed_there(self):
        Filter = self.env['dashboard.filter'].with_user(self.reader_group)
        Filter.save_personal(self.d1.id, 'By name', [
            {'field': 'type', 'operator': 'is', 'value': 'contact'}], 'res.partner')
        with self.assertRaises(UserError):
            Filter.save_personal(self.d1.id, 'Not exposed', [
                {'field': 'email', 'operator': 'contains', 'value': '@'}],
                'res.partner')

    def test_a_saved_filter_is_its_owner_s_alone(self):
        filter_id = self.env['dashboard.filter'].with_user(self.reader_group) \
            .save_personal(self.d1.id, 'Mine only', [
                self.cond(self.country_field, 'is', self.belgium.id)])
        for user in (self.reader_user, self.owner, self.editor):
            with self.subTest(user=user.login):
                ids = [entry['id'] for entry in self.load(user=user)['filters']]
                self.assertNotIn(filter_id, ids)
        self.assertIn(filter_id, [entry['id'] for entry in self.load()['filters']])

    def test_a_reader_cannot_save_a_shared_filter(self):
        with self.assertRaises(AccessError):
            self.env['dashboard.filter'].with_user(self.reader_group).save_shared(
                self.d1.id, 'For everyone', [
                    self.cond(self.country_field, 'is', self.belgium.id)])
        with self.assertRaises(AccessError):
            self.env['dashboard.filter'].with_user(self.other_designer).save_shared(
                self.d2.id, 'Not mine', [])

    def test_an_editor_saves_a_shared_grouped_default_filter(self):
        filter_id = self.env['dashboard.filter'].with_user(self.editor).save_shared(
            self.d1.id, 'Belgium', [self.cond(self.country_field, 'is', self.belgium.id)],
            filter_group='Where', default_active=True)
        record = self.env['dashboard.filter'].browse(filter_id)
        self.assertFalse(record.user_id)
        self.assertEqual(record.filter_group, 'Where')
        payload = self.load(user=self.reader_user)
        self.assertIn(filter_id, payload['active_filter_ids'])
        self.assertEqual(self.widget_in(payload, self.tile)['value'], 2)
        self.assertEqual(self.widget_in(payload, self.countries)['not_filtered'],
                         ['Where'])

    def test_a_personal_filter_whose_field_was_removed_is_flagged_and_skipped(self):
        filter_id = self.env['dashboard.filter'].with_user(self.reader_group) \
            .save_personal(self.d1.id, 'Belgians', [
                self.cond(self.country_field, 'is', self.belgium.id)])
        self.country_field.unlink()
        payload = self.load(filter_ids=[filter_id])
        entry = next(f for f in payload['filters'] if f['id'] == filter_id)
        self.assertTrue(entry['broken'])
        self.assertEqual(self.widget_in(payload, self.tile)['value'], 3)
        self.assertEqual(self.widget_in(payload, self.tile)['not_filtered'], ['Belgians'])

    def test_a_filter_about_an_uninstalled_model_is_hidden(self):
        gone = self.env['dashboard.filter'].create({
            'board_id': self.d1.id, 'name': 'Gone', 'domain': '[]'})
        self.env.cr.execute("UPDATE dashboard_filter SET model_name = 'x_gone' "
                            "WHERE id = %s", [gone.id])
        gone.invalidate_recordset()
        self.assertNotIn(gone.id, [f['id'] for f in self.load()['filters']])

    def test_a_reader_cannot_write_conditions_on_a_field_not_offered(self):
        record = self.d1_personal_filter.with_user(self.reader_group)
        with self.assertRaises(UserError):
            record.write({'conditions': json.dumps([
                {'field_ref': 999999, 'operator': 'is', 'value': 'x'}])})
        record.write({'name': 'Renamed', 'conditions': json.dumps([
            self.cond(self.country_field, 'is', self.france.id)])})
        self.assertEqual(self.value(self.tile, filter_ids=[record.id])['value'], 1)

    def test_thirty_one_shared_filters_are_refused(self):
        Filter = self.env['dashboard.filter']
        existing = Filter.search_count([('board_id', '=', self.d1.id),
                                        ('user_id', '=', False)])
        Filter.create([{'board_id': self.d1.id, 'name': 'Many %s' % index}
                       for index in range(30 - existing)])
        with self.assertRaises(ValidationError):
            Filter.create({'board_id': self.d1.id, 'name': 'One too many'})


@tagged('post_install', '-at_install')
class TestFiltersEverywhere(FilterCase):
    """Filters and conditions reach the KPI previous figure and the
    click-through, as the reader."""

    def test_the_kpi_previous_figure_is_filtered_too(self):
        kpi = self.env['dashboard.widget'].create({
            'board_id': self.d1.id, 'name': 'Created', 'kind': 'kpi',
            'model_id': self.partner_model, 'domain': "[('name', 'like', 'DDX ')]",
            'date_field_id': self._field('res.partner', 'create_date').id,
            'compare': True})
        self.env.cr.execute(
            "UPDATE res_partner SET create_date = now() - interval '1 year' "
            "WHERE id IN %s", [tuple(self.partners.ids)])
        self.env['res.partner'].invalidate_model(['create_date'])
        everything = self.value(kpi, period='this_year')
        self.assertEqual(everything['previous'], 3)
        narrowed = self.value(kpi, period='this_year', filter_ids=[self.f_contact.id],
                              conditions=[self.cond(self.country_field, 'is',
                                                    self.belgium.id)])
        self.assertEqual(narrowed['previous'], 1, "Alpha only, last year")

    def test_the_click_through_carries_filters_and_conditions(self):
        action = self.bar.with_user(self.reader_group).action_open_records(
            None, [self.f_contact.id], segment={'key': 'contact'},
            conditions=[self.cond(self.country_field, 'is', self.belgium.id)])
        records = self.env['res.partner'].with_user(self.reader_group).search(
            action['domain'])
        self.assertEqual(records, self.partners[0])

    def test_a_tampered_condition_on_the_click_through_is_refused(self):
        for conditions in ([{'field_ref': 'x', 'operator': 'is', 'value': 1}],
                           [self.cond(self.country_field, 'contains', 'B')],
                           "[('id', '>', 0)]"):
            with self.subTest(conditions=conditions):
                with self.assertRaises(UserError):
                    self.tile.with_user(self.reader_group).action_open_records(
                        conditions=conditions)


@tagged('post_install', '-at_install')
class TestFilterFieldRights(FilterCase):
    """Who may expose fields - and the S10 checks on what is exposed."""

    def mapping(self, model, field):
        return Command.create({'model_id': self.env['ir.model']._get_id(model),
                               'field_id': self._field(model, field).id})

    def test_the_owner_and_editor_expose_fields_others_cannot(self):
        Field = self.env['dashboard.filter.field']
        for user in (self.owner, self.editor, self.dd_admin):
            with self.subTest(user=user.login):
                record = Field.with_user(user).create({
                    'board_id': self.d1.id, 'name': 'By %s' % user.login,
                    'mapping_ids': [self.mapping('res.partner', 'email')]})
                record.mapping_ids.write({'sequence': 5})
                record.unlink()
        for user in (self.other_designer, self.reader_group, self.outsider):
            with self.subTest(user=user.login):
                with self.assertRaises(AccessError):
                    Field.with_user(user).create({
                        'board_id': self.d1.id, 'name': 'Sneaky',
                        'mapping_ids': [self.mapping('res.partner', 'email')]})
                with self.assertRaises(AccessError):
                    self.name_field.with_user(user).write({'name': 'Renamed'})
                with self.assertRaises(AccessError):
                    self.name_field.mapping_ids[:1].with_user(user).unlink()

    def test_outsiders_and_portal_read_nothing_of_d1_s_filter_fields(self):
        for user in (self.outsider, self.company_b_user):
            with self.subTest(user=user.login):
                Field = self.env['dashboard.filter.field'].with_user(user)
                self.assertFalse(Field.search([('board_id', '=', self.d1.id)]))
                Mapping = self.env['dashboard.filter.field.mapping'].with_user(user)
                self.assertFalse(Mapping.search(
                    [('filter_field_id.board_id', '=', self.d1.id)]))
        with self.assertRaises(AccessError):
            self.env['dashboard.filter.field'].with_user(self.portal).search([])
        readers = self.env['dashboard.filter.field'].with_user(self.reader_user).search(
            [('board_id', '=', self.d1.id)])
        self.assertEqual(len(readers), 3)

    def test_a_mapping_must_fit_its_model_and_type(self):
        Field = self.env['dashboard.filter.field']
        bad = [
            [self.mapping('res.partner', 'name'), self.mapping('res.country', 'phone_code')],
            [self.mapping('res.partner', 'country_id'),
             self.mapping('res.country', 'currency_id')],
            [Command.create({'model_id': self.partner_model,
                             'field_id': self._field('res.country', 'name').id})],
            [self.mapping('res.partner', 'display_name')],
            [self.mapping('res.partner', 'child_ids')],
        ]
        for index, mappings in enumerate(bad):
            with self.subTest(index=index):
                with self.assertRaises(ValidationError):
                    with self.env.cr.savepoint():
                        Field.with_user(self.owner).create({
                            'board_id': self.d1.id, 'name': 'Bad %s' % index,
                            'mapping_ids': mappings})

    def test_numbers_of_different_kinds_share_one_field(self):
        record = self.env['dashboard.filter.field'].with_user(self.owner).create({
            'board_id': self.d1.id, 'name': 'A number', 'mapping_ids': [
                self.mapping('res.partner', 'partner_latitude'),
                self.mapping('res.country', 'phone_code')]})
        self.assertEqual(record.field_type, 'float')

    def test_the_model_policy_applies_to_mappings(self):
        with self.assertRaises(ValidationError):
            self.env['dashboard.filter.field'].with_user(self.owner).create({
                'board_id': self.d1.id, 'name': 'Secrets',
                'mapping_ids': [self.mapping('ir.config_parameter', 'key')]})

    def test_twenty_one_exposed_fields_are_refused(self):
        Field = self.env['dashboard.filter.field']
        existing = Field.search_count([('board_id', '=', self.d1.id)])
        Field.create([{'board_id': self.d1.id, 'name': 'F%s' % index,
                       'mapping_ids': [self.mapping('res.partner', 'name')]}
                      for index in range(20 - existing)])
        with self.assertRaises(ValidationError):
            Field.create({'board_id': self.d1.id, 'name': 'One too many',
                          'mapping_ids': [self.mapping('res.partner', 'name')]})


@tagged('post_install', '-at_install')
class TestFiltersTravel(FilterCase):
    """Copies and dashboard files keep filterable fields, groups, defaults
    and condition filters - pointing at their own fields."""

    def test_a_copy_points_its_condition_filters_at_its_own_fields(self):
        shared = self.env['dashboard.filter'].with_user(self.owner).save_shared(
            self.d1.id, 'Belgium', [self.cond(self.country_field, 'is', self.belgium.id)],
            filter_group='Where', default_active=True)
        copy = self.d1.with_user(self.owner).copy()
        self.assertEqual(copy.filter_field_ids.mapped('name'),
                         self.d1.filter_field_ids.mapped('name'))
        copied = copy.filter_ids.filtered(lambda f: f.name == 'Belgium')
        self.assertTrue(copied)
        ref = json.loads(copied.conditions)[0]['field_ref']
        self.assertIn(ref, copy.filter_field_ids.ids)
        self.assertNotEqual(ref, json.loads(
            self.env['dashboard.filter'].browse(shared).conditions)[0]['field_ref'])
        self.assertTrue(copied.default_active)
        self.assertEqual(copied.filter_group, 'Where')
        self.assertFalse(copy.filter_ids.filtered('user_id'))

    def test_a_dashboard_file_carries_filters_and_fields(self):
        self.env['dashboard.filter'].with_user(self.owner).save_shared(
            self.d1.id, 'Belgium', [self.cond(self.country_field, 'is', self.belgium.id)],
            filter_group='Where', default_active=True)
        definition = self.d1.with_user(self.owner).export_definition()
        names = [entry['name'] for entry in definition['filter_fields']]
        self.assertEqual(names, ['Contact type', 'Name', 'Country'])
        belgium = next(f for f in definition['filters'] if f['name'] == 'Belgium')
        self.assertEqual(belgium['conditions'], [{
            'filter_field': 'Country', 'operator': 'is', 'value': self.belgium.id}])
        self.assertEqual(belgium['group'], 'Where')
        self.assertTrue(belgium['default_active'])
        self.assertNotIn('My contacts', [f['name'] for f in definition['filters']],
                         "a personal filter is nobody else's")
        report = self.env['dashboard.board'].with_user(self.owner).import_definitions(
            {'version': 2, 'dashboards': [definition]})
        board = self.env['dashboard.board'].browse(report['board_ids'])
        self.assertEqual(board.filter_field_ids.mapped('name'), names)
        imported = board.filter_ids.filtered(lambda f: f.name == 'Belgium')
        self.assertEqual(json.loads(imported.conditions)[0]['field_ref'],
                         board.filter_field_ids.filtered(lambda f: f.name == 'Country').id)
        self.assertTrue(imported.default_active)

    def test_a_file_with_a_field_this_database_lacks_leaves_it_out(self):
        report = self.env['dashboard.board'].with_user(self.owner).import_definitions({
            'version': 2, 'dashboards': [{
                'name': 'From elsewhere', 'widgets': [],
                'filter_fields': [{'name': 'Region', 'mappings': [
                    {'model': 'res.partner', 'field': 'x_region'}]}],
                'filters': [{'name': 'North', 'conditions': [
                    {'filter_field': 'Region', 'operator': 'is', 'value': 'N'}]}],
            }]})
        board = self.env['dashboard.board'].browse(report['board_ids'])
        self.assertFalse(board.filter_field_ids)
        self.assertFalse(board.filter_ids)
        self.assertTrue(any('x_region' in line for line in report['warnings']))
