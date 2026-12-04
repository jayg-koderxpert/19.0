"""Domains, the model policy, field pointers and icons (S7, S9, S10, S11)."""

import json

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged

from odoo.addons.kx_dashboard_designer.models import domain_tools

from .common import DashboardCase


@tagged('post_install', '-at_install')
class TestDomains(DashboardCase):

    def widget(self, user=None, **values):
        Widget = self.env['dashboard.widget'].with_user(user or self.owner)
        return Widget.create({
            'board_id': self.d2.id, 'name': values.pop('name', 'W'),
            'model_id': self.partner_model, **values,
        })

    def test_the_helper_knows_company_ids_and_context_today(self):
        """S9: domains copied from Odoo's own filters work unchanged."""
        widget = self.widget(kind='tile', domain=(
            "['|', ('company_id', '=', False), ('company_id', 'in', company_ids), "
            "('create_date', '>=', context_today().strftime('%Y-%m-%d'))]"))
        rendered = widget._render_one()
        self.assertFalse(rendered['error'], rendered['error'])
        self.assertGreaterEqual(rendered['value'], 3)

    def test_relativedelta_and_user_are_available(self):
        widget = self.widget(kind='tile', domain=(
            "[('create_date', '>=', (context_today() - relativedelta(days=1))"
            ".strftime('%Y-%m-%d')), ('create_uid', '!=', user.id + 100000)]"))
        self.assertFalse(widget._render_one()['error'])

    def test_an_unknown_field_is_refused_when_saved_with_its_name(self):
        with self.assertRaises(ValidationError) as caught:
            self.widget(kind='tile', domain="[('not_a_real_field', '=', 1)]")
        self.assertIn('not_a_real_field', str(caught.exception))
        with self.assertRaises(ValidationError):
            self.env['dashboard.filter'].with_user(self.owner).create({
                'board_id': self.d2.id, 'name': 'Broken',
                'model_name': 'res.partner',
                'domain': "[('not_a_real_field', '=', 1)]",
            })

    def test_code_in_a_domain_is_refused_and_never_run(self):
        for text in ("__import__('os').system('true')",
                     "[('name', '=', open('/etc/passwd').read())]"):
            with self.subTest(text=text):
                with self.assertRaises(ValidationError):
                    self.widget(kind='tile', domain=text)

    def test_one_safe_eval_in_the_whole_module(self):
        """The grep gate, as a test: safe_eval appears in one helper only."""
        import os
        root = os.path.dirname(os.path.dirname(__file__))
        hits = []
        for folder, _dirs, files in os.walk(root):
            if '/tests' in folder or '/migrations' in folder:
                continue
            for name in files:
                if name.endswith('.py'):
                    path = os.path.join(folder, name)
                    with open(path, encoding='utf-8') as handle:
                        for line in handle:
                            if 'safe_eval(' in line and 'import' not in line \
                                    and not line.strip().startswith(('#', '"""')):
                                hits.append(path)
        self.assertEqual([os.path.basename(path) for path in hits],
                         ['domain_tools.py'])

    # --- readers and domain text -----------------------------------------

    def test_a_reader_cannot_write_domain_text(self):
        Filter = self.env['dashboard.filter'].with_user(self.reader_group)
        with self.assertRaises(AccessError):
            Filter.create({'board_id': self.d1.id, 'name': 'Mine',
                           'user_id': self.reader_group.id,
                           'domain': "[('id', '>', 0)]"})
        with self.assertRaises(AccessError):
            self.d1_personal_filter.with_user(self.reader_group).write(
                {'domain': "[('id', '>', 0)]"})
        with self.assertRaises(UserError):
            Filter.save_personal(self.d1.id, 'Text', "[('id', '>', 0)]",
                                 'res.partner')

    def test_conditions_build_the_expected_domain(self):
        """[changed in 1.1.0 step C] "between" on a date-and-time field covers
        whole days in the reader's zone (UTC here): up to the end of the last
        day, not midnight at its start."""
        Filter = self.env['dashboard.filter'].with_user(self.reader_group)
        country = self.env.ref('base.be')
        domain = Filter.build_domain('res.partner', [
            {'field': 'name', 'operator': 'contains', 'value': 'DDX'},
            {'field': 'type', 'operator': 'is_not', 'value': 'invoice'},
            {'field': 'country_id', 'operator': 'is', 'value': country.id},
            {'field': 'active', 'operator': 'is', 'value': True},
            {'field': 'partner_latitude', 'operator': '>=', 'value': 2},
            {'field': 'create_date', 'operator': 'between',
             'value': ['2026-01-01', '2026-12-31']},
            {'field': 'parent_id', 'operator': 'set'},
        ])
        self.assertEqual(domain, [
            ('name', 'ilike', 'DDX'),
            ('type', '!=', 'invoice'),
            ('country_id', '=', country.id),
            ('active', '=', True),
            ('partner_latitude', '>=', 2.0),
            ('create_date', '>=', '2026-01-01 00:00:00'),
            ('create_date', '<', '2027-01-01 00:00:00'),
            ('parent_id', '!=', False),
        ])

    def test_bad_conditions_are_refused(self):
        Filter = self.env['dashboard.filter'].with_user(self.reader_group)
        bad = [
            {'field': 'display_name', 'operator': 'is', 'value': 'x'},   # not stored
            {'field': 'type', 'operator': 'contains', 'value': 'x'},     # wrong op
            {'field': 'type', 'operator': 'is', 'value': 'nonsense'},    # not a choice
            {'field': 'country_id', 'operator': 'is', 'value': '1'},     # not an id
            {'field': 'partner_latitude', 'operator': '>', 'value': 'x'},
            {'field': 'create_date', 'operator': 'between', 'value': ['2026-12-31', '2026-01-01']},
            {'field': 'create_date', 'operator': 'before', 'value': 'soon'},
            {'field': 'no_such_field', 'operator': 'is', 'value': 1},
            'not a condition',
        ]
        for condition in bad:
            with self.subTest(condition=condition):
                with self.assertRaises(ValidationError):
                    Filter.build_domain('res.partner', [condition])
        with self.assertRaises(ValidationError):
            Filter.build_domain('res.partner', [
                {'field': 'name', 'operator': 'is', 'value': 'x'}] * 11)

    def test_a_saved_personal_filter_narrows_the_widget(self):
        tile = self.d1.widget_ids.filtered(lambda w: w.kind == 'tile')
        as_reader = tile.with_user(self.reader_group)
        everything = as_reader._render_one()['value']
        narrowed = as_reader._render_one(
            filter_ids=[self.d1_personal_filter.id])['value']
        self.assertEqual(everything, 3)
        self.assertEqual(narrowed, 2)

    def test_a_personal_filter_must_be_about_a_model_the_dashboard_shows(self):
        with self.assertRaises(UserError):
            self.env['dashboard.filter'].with_user(self.reader_group).save_personal(
                self.d1.id, 'Probe', [{'field': 'login', 'operator': 'is',
                                       'value': 'admin'}], 'res.users')

    def test_a_reader_keeps_at_most_twenty_filters_per_dashboard(self):
        Filter = self.env['dashboard.filter'].with_user(self.reader_user)
        for index in range(20):
            Filter.save_personal(self.d1.id, 'F%s' % index, [])
        with self.assertRaises(UserError):
            Filter.save_personal(self.d1.id, 'One too many', [])

    def test_a_legacy_text_filter_still_applies(self):
        """M7: personal filters saved by 1.0.0 carry domain text and keep
        working, through the same helper."""
        legacy = self.env['dashboard.filter'].create({
            'board_id': self.d1.id, 'name': 'Legacy',
            'user_id': self.reader_group.id, 'model_name': 'res.partner',
            'domain': "[('type', '=', 'invoice')]",
        })
        tile = self.d1.widget_ids.filtered(lambda w: w.kind == 'tile')
        self.assertEqual(tile.with_user(self.reader_group)._render_one(
            filter_ids=[legacy.id])['value'], 1)
        legacy.with_user(self.reader_group).name = 'Legacy, renamed'


@tagged('post_install', '-at_install')
class TestModelPolicy(DashboardCase):

    def widget(self, model, user=None, **values):
        return self.env['dashboard.widget'].with_user(user or self.owner).create({
            'board_id': self.d2.id, 'name': values.pop('name', model),
            'model_id': self.env['ir.model']._get_id(model), **values,
        })

    def test_the_policy_refuses_technical_and_sensitive_models_on_create(self):
        refused = ['ir.config_parameter', 'res.users.log', 'bus.bus',
                   'res.users.apikeys', 'res.device', 'ir.attachment']
        transient = next(name for name, model in self.env.registry.items()
                         if model._transient)
        refused.append(transient)
        for model in refused:
            if model not in self.env:
                continue
            with self.subTest(model=model):
                with self.assertRaises(ValidationError):
                    self.widget(model)

    def test_the_policy_refuses_on_write(self):
        widget = self.widget('res.partner')
        with self.assertRaises(ValidationError):
            widget.write({'model_id': self.env['ir.model']._get_id(
                'ir.config_parameter')})

    def test_the_policy_refuses_on_import(self):
        definition = {'version': 2, 'name': 'Policy import', 'widgets': [{
            'name': 'Secrets', 'kind': 'tile', 'model': 'ir.config_parameter'}]}
        report = self.env['dashboard.board'].with_user(self.owner).import_definitions(
            definition)
        self.assertEqual(report['dashboards'][0]['widgets'], 0)
        self.assertIn('Secrets', report['skipped'][0])
        self.assertIn('policy', report['skipped'][0])

    def test_the_patterns(self):
        """The deny-list itself, independent of what is installed here."""
        def denied(name):
            import fnmatch
            return name not in domain_tools.MAIL_ALLOWED and any(
                fnmatch.fnmatchcase(name, pattern)
                for pattern in domain_tools.DENIED_PATTERNS)
        for name in ('mail.mail', 'mail.notification', 'bus.bus', 'ir.cron',
                     'res.users.apikeys', 'res.device.log', 'auth_totp.device',
                     'iap.account', 'web_tour.tour', 'base_import.import',
                     'res.users.log'):
            self.assertTrue(denied(name), name)
        for name in ('mail.activity', 'mail.message', 'res.partner',
                     'sale.order', 'x_report_builder_7', 'res.users'):
            self.assertFalse(denied(name), name)

    def test_this_module_s_own_models_and_abstract_ones_are_refused(self):
        self.assertTrue(domain_tools.policy_refusal(self.env, 'dashboard.board'))
        abstract = next(name for name, model in self.env.registry.items()
                        if model._abstract)
        self.assertTrue(domain_tools.policy_refusal(self.env, abstract))

    def test_ordinary_and_manual_models_are_allowed(self):
        self.widget('res.partner')
        self.widget('res.country')
        manual = self.env['ir.model'].create({
            'name': 'DD manual', 'model': 'x_dd_manual', 'state': 'manual'})
        self.widget(manual.model)
        if 'mail.activity' in self.env:
            self.widget('mail.activity')

    def test_an_administrator_s_exception_opens_a_model(self):
        with self.assertRaises(ValidationError):
            self.widget('ir.config_parameter')
        with self.assertRaises(AccessError):
            self.env['dashboard.model.policy'].with_user(self.owner).create(
                {'model_name': 'ir.config_parameter'})
        self.env['dashboard.model.policy'].with_user(self.dd_admin).create(
            {'model_name': 'ir.config_parameter', 'note': 'test'})
        self.widget('ir.config_parameter')

    def test_the_picker_offers_allowed_models_only(self):
        domain = self.d2.widget_ids[0].with_user(self.owner).model_domain
        names = set(self.env['ir.model'].search(domain).mapped('model'))
        self.assertIn('res.partner', names)
        self.assertNotIn('ir.config_parameter', names)
        self.assertNotIn('dashboard.board', names)

    def test_a_widget_on_a_refused_model_renders_the_refusal(self):
        """M8: kept, and says why instead of showing figures."""
        widget = self.env['dashboard.widget'].create({
            'board_id': self.d2.id, 'name': 'Old', 'kind': 'tile',
            'model_id': self.env['ir.model']._get_id('ir.config_parameter'),
        })
        rendered = widget.with_user(self.env.ref('base.user_admin'))._render_one()
        self.assertIn('policy', rendered['error'])
        self.assertNotIn('value', rendered)


@tagged('post_install', '-at_install')
class TestFieldPointersAndIcons(DashboardCase):

    def widget(self, **values):
        return self.env['dashboard.widget'].with_user(self.owner).create({
            'board_id': self.d2.id, 'name': values.pop('name', 'W'),
            'model_id': self.partner_model, **values,
        })

    def test_a_measure_field_from_another_model_is_refused(self):
        with self.assertRaises(ValidationError):
            self.widget(kind='tile', measure='sum', measure_field_id=self._field(
                'res.country', 'phone_code').id)

    def test_a_text_field_cannot_be_measured(self):
        with self.assertRaises(ValidationError):
            self.widget(kind='tile', measure='sum',
                        measure_field_id=self._field('res.partner', 'name').id)

    def test_a_non_stored_field_cannot_be_grouped(self):
        with self.assertRaises(ValidationError):
            self.widget(kind='bar', group_field_id=self._field(
                'res.partner', 'display_name').id)

    def test_split_by_and_date_need_their_types(self):
        with self.assertRaises(ValidationError):
            # A date is no series (1.1.10: text is - a category's name).
            self.widget(kind='bar', group_field_id=self._field('res.partner', 'type').id,
                        sub_group_field_id=self._field('res.partner', 'create_date').id)
        with self.assertRaises(ValidationError):
            self.widget(kind='tile', date_field_id=self._field('res.partner', 'name').id)

    def test_a_list_column_must_belong_to_the_widget_s_model(self):
        with self.assertRaises(ValidationError):
            self.widget(kind='list', column_ids=[(0, 0, {
                'field_id': self._field('res.country', 'name').id})])

    def test_valid_pointers_pass(self):
        self.widget(kind='bar', group_field_id=self._field('res.partner', 'type').id,
                    sub_group_field_id=self._field('res.partner', 'country_id').id,
                    date_field_id=self._field('res.partner', 'create_date').id,
                    measure='avg',
                    measure_field_id=self._field('res.partner', 'partner_latitude').id)

    def test_an_icon_is_a_font_awesome_name_and_nothing_else(self):
        self.widget(kind='tile', icon='fa-users')
        for icon in ('fa-x d-none position-fixed', 'fa fa-users', 'btn',
                     'fa-"><script>', 'FA-USERS'):
            with self.subTest(icon=icon):
                with self.assertRaises(ValidationError):
                    self.widget(kind='tile', icon=icon)

    def test_a_bad_icon_already_stored_is_not_drawn(self):
        widget = self.widget(kind='tile', icon='fa-users')
        self.env.cr.execute("UPDATE dashboard_widget SET icon = %s WHERE id = %s",
                            ('fa-x position-fixed', widget.id))
        widget.invalidate_recordset()
        self.assertEqual(widget._render_one()['icon'], '')

    def test_a_json_payload_in_a_condition_value_is_just_text(self):
        domain = self.env['dashboard.filter'].build_domain('res.partner', [
            {'field': 'name', 'operator': 'is', 'value': json.dumps(
                ['|', ('id', '>', 0)])}])
        self.assertEqual(len(domain), 1)
        self.assertIsInstance(domain[0][2], str)
