"""The shared fixture of TEST_PLAN_OUTLINE.md section 1.

One user per role, and four dashboards:

* D1 - restricted: shared with the group G_sales and with dd_reader_user;
  owned by dd_designer_owner, edited by dd_designer_editor.
* D2 - open: both "Shared With" lists empty.
* D3 - open, but in company B.
* D4 - shared with named users only (the menu-refusal case).
"""

from odoo.fields import Command
from odoo.tests import TransactionCase

DESIGNER = 'kx_dashboard_designer.group_dashboard_designer'
ADMIN = 'kx_dashboard_designer.group_dashboard_admin'


class DashboardFixture:
    """Mixin building the fixture into ``cls``; used by unit and HTTP cases."""

    @classmethod
    def _field(cls, model, name):
        return cls.env['ir.model.fields']._get(model, name)

    @classmethod
    def _make_user(cls, login, groups, company=None, **extra):
        company = company or cls.company_a
        return cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': login.replace('_', ' ').title(),
            'login': login,
            'password': login,
            'email': '%s@example.com' % login,
            'company_id': company.id,
            'company_ids': [Command.set([company.id])],
            'group_ids': [Command.set([group.id for group in groups])],
            **extra,
        })

    @classmethod
    def setup_dashboard_fixture(cls):
        env = cls.env
        cls.company_a = env.company
        cls.company_b = env['res.company'].create({'name': 'DD Company B'})
        group_user = env.ref('base.group_user')
        cls.designer_group = env.ref(DESIGNER)
        cls.admin_group = env.ref(ADMIN)
        cls.g_sales = env['res.groups'].create({'name': 'DD Sales'})

        cls.reader_group = cls._make_user('dd_reader_group', [group_user, cls.g_sales])
        cls.reader_user = cls._make_user('dd_reader_user', [group_user])
        cls.outsider = cls._make_user('dd_outsider', [group_user])
        cls.owner = cls._make_user('dd_designer_owner', [cls.designer_group])
        cls.editor = cls._make_user('dd_designer_editor', [cls.designer_group])
        cls.other_designer = cls._make_user('dd_designer_other', [cls.designer_group])
        cls.dd_admin = cls._make_user('dd_admin', [cls.admin_group])
        cls.company_b_user = cls._make_user('dd_company_b', [group_user],
                                            company=cls.company_b)
        cls.portal = cls._make_user('dd_portal', [env.ref('base.group_portal')])

        cls.partner_model = env['ir.model']._get_id('res.partner')
        cls.country_model = env['ir.model']._get_id('res.country')
        Board = env['dashboard.board']
        cls.d1 = Board.create({
            'name': 'Fixture D1 Restricted',
            'user_id': cls.owner.id,
            'editor_ids': [Command.set([cls.editor.id])],
            'group_ids': [Command.set([cls.g_sales.id])],
            'audience_user_ids': [Command.set([cls.reader_user.id])],
            'company_id': cls.company_a.id,
        })
        cls.d2 = Board.create({
            'name': 'Fixture D2 Open', 'user_id': cls.owner.id,
            'company_id': cls.company_a.id,
        })
        cls.d3 = Board.create({
            'name': 'Fixture D3 Company B', 'user_id': cls.owner.id,
            'company_id': cls.company_b.id,
        })
        cls.d4 = Board.create({
            'name': 'Fixture D4 Users Only', 'user_id': cls.owner.id,
            'audience_user_ids': [Command.set([cls.reader_user.id])],
            'company_id': cls.company_a.id,
        })

        cls.partners = env['res.partner'].create([
            {'name': 'DDX Alpha', 'type': 'contact'},
            {'name': 'DDX Beta', 'type': 'invoice'},
            {'name': 'DDX Gamma', 'type': 'contact'},
        ])
        dd_domain = "[('name', 'like', 'DDX ')]"
        for board in (cls.d1, cls.d2, cls.d3):
            env['dashboard.widget'].create([{
                'board_id': board.id, 'name': 'Contacts', 'kind': 'tile',
                'model_id': cls.partner_model, 'domain': dd_domain,
            }, {
                'board_id': board.id, 'name': 'By type', 'kind': 'bar',
                'model_id': cls.partner_model, 'domain': dd_domain,
                'group_field_id': cls._field('res.partner', 'type').id,
            }, {
                'board_id': board.id, 'name': 'Countries', 'kind': 'kpi',
                'model_id': cls.country_model,
            }, {
                'board_id': board.id, 'name': 'Contact list', 'kind': 'list',
                'model_id': cls.partner_model, 'domain': dd_domain, 'limit': 5,
                'column_ids': [
                    Command.create({'field_id': cls._field('res.partner', 'name').id}),
                    Command.create({'field_id': cls._field('res.partner', 'type').id}),
                    Command.create({'field_id': cls._field('res.partner', 'email').id}),
                ],
            }])
        cls.d1_widget = cls.d1.widget_ids[0]
        cls.d1_column = cls.d1.widget_ids.column_ids[0]
        # Step C: readers filter on the fields a designer exposes. D1 offers
        # the contact type, which the fixture's personal filter is built on.
        cls.d1_type_field = env['dashboard.filter.field'].create({
            'board_id': cls.d1.id, 'name': 'Contact type',
            'mapping_ids': [Command.create({
                'model_id': cls.partner_model,
                'field_id': cls._field('res.partner', 'type').id})],
        })
        cls.d1_type_mapping = cls.d1_type_field.mapping_ids
        cls.d1_shared_filter = env['dashboard.filter'].create({
            'board_id': cls.d1.id, 'name': 'Contacts only',
            'model_name': 'res.partner', 'domain': "[('type', '=', 'contact')]",
        })
        cls.d1_personal_filter = env['dashboard.filter'].with_user(
            cls.reader_group).save_personal(cls.d1.id, 'My contacts', [
                {'field': 'type', 'operator': 'is', 'value': 'contact'}],
            'res.partner')
        cls.d1_personal_filter = env['dashboard.filter'].browse(
            cls.d1_personal_filter)


class DashboardCase(DashboardFixture, TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.setup_dashboard_fixture()


class AmountsFixture:
    """A manual model with a monetary amount, its currency and a date.

    A base + web install has no monetary field and no plain date field on a
    model employees read, and the currency and period options need both. A
    manual ``x_`` model is what a report builder generates, so it is also the
    honest case for the model policy.
    """

    @classmethod
    def setup_amounts(cls):
        env = cls.env
        cls.amount_model = env['ir.model'].create({
            'name': 'DD Amount', 'model': 'x_dd_amount', 'state': 'manual',
            'field_id': [
                Command.create({'name': 'x_name', 'ttype': 'char',
                                'state': 'manual', 'field_description': 'Name'}),
                Command.create({'name': 'x_currency_id', 'ttype': 'many2one',
                                'relation': 'res.currency', 'state': 'manual',
                                'field_description': 'Currency'}),
                Command.create({'name': 'x_amount', 'ttype': 'monetary',
                                'currency_field': 'x_currency_id',
                                'state': 'manual', 'field_description': 'Amount'}),
                Command.create({'name': 'x_quantity', 'ttype': 'float',
                                'state': 'manual', 'field_description': 'Quantity'}),
                Command.create({'name': 'x_day', 'ttype': 'date',
                                'state': 'manual', 'field_description': 'Day'}),
                Command.create({'name': 'x_kind', 'ttype': 'char',
                                'state': 'manual', 'field_description': 'Kind'}),
            ],
        })
        env['ir.model.access'].create({
            'name': 'dd amount read', 'model_id': cls.amount_model.id,
            'group_id': env.ref('base.group_user').id, 'perm_read': True})
        cls.eur = env.ref('base.EUR')
        cls.usd = env.ref('base.USD')

    @classmethod
    def amount_field(cls, name):
        return cls.env['ir.model.fields']._get('x_dd_amount', name)

    @classmethod
    def amounts(cls, rows):
        return cls.env['x_dd_amount'].create([
            {'x_name': row.get('name', 'A'), 'x_amount': row.get('amount', 0),
             'x_currency_id': row.get('currency', cls.eur).id,
             'x_quantity': row.get('quantity', 0), 'x_day': row.get('day'),
             'x_kind': row.get('kind')}
            for row in rows])
