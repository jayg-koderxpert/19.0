"""Ownership, sharing and roles (S1, S2, S12, S14; spec 4.1).

Every check goes through the ORM *as the user*, because that is what an RPC
call does: a rule that only the screen respects is not a rule.
"""

from odoo.exceptions import AccessError, ValidationError
from odoo.fields import Command
from odoo.tests import tagged

from .common import DashboardCase

READ_OK = ('reader_group', 'reader_user', 'owner', 'editor', 'dd_admin')
READ_REFUSED = ('outsider', 'other_designer', 'company_b_user')
WRITE_OK = ('owner', 'editor', 'dd_admin')
WRITE_REFUSED = ('reader_group', 'reader_user', 'outsider', 'other_designer',
                 'company_b_user', 'portal')


@tagged('post_install', '-at_install')
class TestSharingMatrix(DashboardCase):
    """The role x operation matrix of TEST_PLAN_OUTLINE 2.1, on D1."""

    def _children(self, user):
        return [
            self.d1.with_user(user),
            self.d1_widget.with_user(user),
            self.d1_column.with_user(user),
            self.d1_shared_filter.with_user(user),
        ]

    # --- read ------------------------------------------------------------

    def test_the_audience_reads_d1_and_every_child(self):
        for role in READ_OK:
            user = getattr(self, role)
            for record in self._children(user):
                with self.subTest(role=role, model=record._name):
                    record.read(['display_name'])

    def test_outsiders_read_neither_d1_nor_its_children(self):
        for role in READ_REFUSED + ('portal',):
            user = getattr(self, role)
            for record in self._children(user):
                with self.subTest(role=role, model=record._name):
                    with self.assertRaises(AccessError):
                        record.read(['display_name'])

    def test_search_read_by_rpc_leaks_nothing_of_d1(self):
        """S1: the leak the audit found. search_read on each table as an
        outsider used to return every dashboard, widget domain and filter
        domain of the company."""
        for model, record in (('dashboard.board', self.d1),
                              ('dashboard.widget', self.d1_widget),
                              ('dashboard.widget.column', self.d1_column),
                              ('dashboard.filter', self.d1_shared_filter)):
            with self.subTest(model=model):
                rows = self.env[model].with_user(self.outsider).search_read([], [])
                ids = [row['id'] for row in rows]
                self.assertNotIn(record.id, ids)
        widgets = self.env['dashboard.widget'].with_user(self.outsider).search(
            [('board_id', '=', self.d1.id)])
        self.assertFalse(widgets)

    def test_the_open_dashboard_is_read_by_everyone_in_the_company(self):
        for role in ('outsider', 'reader_group', 'other_designer'):
            with self.subTest(role=role):
                self.d2.with_user(getattr(self, role)).read(['name'])

    def test_the_company_rule_wins_over_the_audience(self):
        """Edge 3: an open dashboard in another company does not open."""
        with self.assertRaises(AccessError):
            self.d2.with_user(self.company_b_user).read(['name'])
        self.d3.with_user(self.company_b_user).read(['name'])
        with self.assertRaises(AccessError):
            self.d3.with_user(self.outsider).read(['name'])

    def test_a_reader_by_group_and_a_reader_by_name_both_open_d1(self):
        for user in (self.reader_group, self.reader_user):
            payload = self.env['dashboard.board'].with_user(user).load_board(
                self.d1.id)
            self.assertEqual(payload['id'], self.d1.id)
            self.assertFalse(payload['can_edit'])
            self.assertTrue(payload['widgets'])

    def test_d4_opens_for_its_named_user_only(self):
        self.d4.with_user(self.reader_user).read(['name'])
        for user in (self.reader_group, self.outsider):
            with self.assertRaises(AccessError):
                self.d4.with_user(user).read(['name'])

    # --- write -----------------------------------------------------------

    def test_owner_editor_and_admin_change_d1_and_its_children(self):
        for role in WRITE_OK:
            user = getattr(self, role)
            with self.subTest(role=role):
                self.d1.with_user(user).write({'note': 'by %s' % role})
                self.d1_widget.with_user(user).write({'name': 'Contacts %s' % role})
                self.d1_column.with_user(user).write({'label': role})
                self.d1_shared_filter.with_user(user).write({'name': 'F %s' % role})
                self.env['dashboard.widget'].with_user(user).create({
                    'board_id': self.d1.id, 'name': 'New by %s' % role,
                    'model_id': self.partner_model,
                })

    def test_nobody_else_changes_d1_or_its_children(self):
        for role in WRITE_REFUSED:
            user = getattr(self, role)
            with self.subTest(role=role):
                with self.assertRaises(AccessError):
                    self.d1.with_user(user).write({'note': 'x'})
                with self.assertRaises(AccessError):
                    self.d1_widget.with_user(user).write({'name': 'x'})
                with self.assertRaises(AccessError):
                    self.d1_column.with_user(user).write({'label': 'x'})
                with self.assertRaises(AccessError):
                    self.d1_shared_filter.with_user(user).write({'name': 'x'})
                with self.assertRaises(AccessError):
                    self.env['dashboard.widget'].with_user(user).create({
                        'board_id': self.d1.id, 'name': 'x',
                        'model_id': self.partner_model,
                    })

    def test_a_refusal_does_not_name_a_dashboard_the_user_cannot_read(self):
        with self.assertRaises(AccessError) as caught:
            self.d1.with_user(self.other_designer).write({'note': 'x'})
        self.assertNotIn(self.d1.name, str(caught.exception))
        with self.assertRaises(AccessError) as caught:
            self.d2.with_user(self.other_designer).write({'note': 'x'})
        self.assertIn(self.d2.name, str(caught.exception))

    def test_an_unrelated_designer_cannot_touch_d1_s_widgets(self):
        """B13: the role alone is not enough - ownership is checked too."""
        with self.assertRaises(AccessError):
            self.d1_widget.with_user(self.other_designer).unlink()
        with self.assertRaises(AccessError):
            self.env['dashboard.board'].with_user(self.other_designer).save_layout(
                self.d1.id, [{'id': self.d1_widget.id, 'column': 6}])

    # --- delete ----------------------------------------------------------

    def test_the_owner_deletes(self):
        self.d1.with_user(self.owner).unlink()
        self.assertFalse(self.d1.exists())

    def test_an_administrator_deletes(self):
        self.d1.with_user(self.dd_admin).unlink()
        self.assertFalse(self.d1.exists())

    def test_an_editor_archives_but_does_not_delete(self):
        """Deliberate deviation from the extraction spec (spec 4.1.2)."""
        with self.assertRaises(AccessError):
            self.d1.with_user(self.editor).unlink()
        self.d1.with_user(self.editor).active = False
        self.assertFalse(self.d1.active)

    def test_no_reader_deletes(self):
        for role in ('reader_group', 'reader_user', 'outsider', 'other_designer',
                     'company_b_user', 'portal'):
            with self.subTest(role=role):
                with self.assertRaises(AccessError):
                    self.d1.with_user(getattr(self, role)).unlink()

    # --- owner and editors -----------------------------------------------

    def test_the_owner_and_admin_change_editors(self):
        self.d1.with_user(self.owner).editor_ids = [
            Command.link(self.other_designer.id)]
        self.assertIn(self.other_designer, self.d1.editor_ids)
        self.d1.with_user(self.dd_admin).editor_ids = [
            Command.unlink(self.other_designer.id)]
        self.assertNotIn(self.other_designer, self.d1.editor_ids)

    def test_an_editor_cannot_change_editors_or_the_owner(self):
        with self.assertRaises(AccessError):
            self.d1.with_user(self.editor).editor_ids = [
                Command.link(self.other_designer.id)]
        with self.assertRaises(AccessError):
            self.d1.with_user(self.editor).user_id = self.editor

    def test_the_editor_constraint_refuses_a_non_designer(self):
        with self.assertRaises(ValidationError):
            self.d1.with_user(self.owner).editor_ids = [
                Command.link(self.reader_user.id)]

    def test_an_editor_who_loses_the_role_loses_write_access(self):
        """Edge 2: kept in the list, ignored by the rule."""
        self.editor.group_ids = [Command.link(self.env.ref('base.group_user').id),
                                 Command.unlink(self.designer_group.id)]
        self.assertIn(self.editor, self.d1.editor_ids)
        with self.assertRaises(AccessError):
            self.d1.with_user(self.editor).write({'note': 'still mine?'})

    def test_a_transfer_needs_a_designer_and_keeps_the_old_owner_as_editor(self):
        with self.assertRaises(ValidationError):
            self.d2.with_user(self.owner).user_id = self.reader_user
        self.d2.with_user(self.owner).user_id = self.other_designer
        self.assertEqual(self.d2.user_id, self.other_designer)
        self.assertIn(self.owner, self.d2.editor_ids)
        # The new owner may now delete it; the old one, an editor, may not.
        with self.assertRaises(AccessError):
            self.d2.with_user(self.owner).unlink()
        self.d2.with_user(self.other_designer).unlink()

    def test_an_administrator_transfers_any_dashboard(self):
        self.d1.with_user(self.dd_admin).user_id = self.other_designer
        self.assertEqual(self.d1.user_id, self.other_designer)

    def test_an_archived_owner_leaves_the_dashboard_readable_and_admin_only(self):
        """Edge 1."""
        owner_only = self.env['dashboard.board'].create({
            'name': 'Owner only', 'user_id': self.other_designer.id})
        self.other_designer.active = False
        self.env['dashboard.board'].with_user(self.reader_group).load_board(
            owner_only.id)
        with self.assertRaises(AccessError):
            owner_only.with_user(self.owner).write({'note': 'x'})
        owner_only.with_user(self.dd_admin).write({'note': 'admin fixes it'})
        found = self.env['dashboard.board'].with_user(self.dd_admin).search(
            [('owner_active', '=', False)])
        self.assertIn(owner_only, found)

    def test_a_designer_creates_for_themselves_only(self):
        board = self.env['dashboard.board'].with_user(self.other_designer).create(
            {'name': 'Mine', 'user_id': self.owner.id})
        self.assertEqual(board.user_id, self.other_designer)

    # --- copy ------------------------------------------------------------

    def test_a_copy_belongs_to_the_copier_without_menu_or_personal_filters(self):
        """S12 and edge 6."""
        self.d1.action_publish_menu()
        copy = self.d1.with_user(self.editor).copy()
        self.assertEqual(copy.user_id, self.editor)
        self.assertIn('(copy)', copy.name)
        self.assertEqual(copy.group_ids, self.d1.group_ids)
        self.assertEqual(copy.audience_user_ids, self.d1.audience_user_ids)
        self.assertFalse(copy.menu_id)
        self.assertFalse(copy.menu_published)
        self.assertEqual(len(copy.widget_ids), len(self.d1.widget_ids))
        filters = copy.sudo().filter_ids
        self.assertEqual(filters.mapped('name'), [self.d1_shared_filter.name])
        self.assertFalse(filters.user_id)

    def test_an_administrator_copy_leaves_personal_filters_behind_too(self):
        copy = self.d1.with_user(self.dd_admin).copy()
        self.assertFalse(copy.sudo().filter_ids.filtered('user_id'))

    def test_an_unrelated_designer_cannot_duplicate_d1(self):
        with self.assertRaises(AccessError):
            self.d1.with_user(self.other_designer).copy()

    # --- personal filters ------------------------------------------------

    def test_a_personal_filter_is_its_owner_s_alone(self):
        Filter = self.env['dashboard.filter']
        self.assertIn(self.d1_personal_filter,
                      Filter.with_user(self.reader_group).search([]))
        for user in (self.reader_user, self.owner, self.editor):
            with self.subTest(user=user.login):
                self.assertNotIn(self.d1_personal_filter,
                                 Filter.with_user(user).search([]))
        with self.assertRaises(AccessError):
            self.d1_personal_filter.with_user(self.reader_user).unlink()

    def test_a_personal_filter_needs_a_readable_board(self):
        with self.assertRaises(AccessError):
            self.env['dashboard.filter'].with_user(self.outsider).save_personal(
                self.d1.id, 'Sneaky', [])
        with self.assertRaises(AccessError):
            self.env['dashboard.filter'].with_user(self.outsider).create({
                'board_id': self.d1.id, 'name': 'Sneaky',
                'user_id': self.outsider.id,
            })

    def test_a_reader_renames_and_deletes_their_own_filter(self):
        mine = self.d1_personal_filter.with_user(self.reader_group)
        mine.name = 'Renamed'
        mine.unlink()
        self.assertFalse(self.d1_personal_filter.exists())

    # --- compatibility of the entry point ---------------------------------

    def test_readable_still_returns_the_record_and_still_refuses(self):
        """spec 8: the wallboard module calls _readable()."""
        self.assertEqual(self.d1.with_user(self.reader_user)._readable(), self.d1)
        with self.assertRaises(AccessError) as caught:
            self.d1.with_user(self.outsider)._readable()
        self.assertIn('not shared with you', str(caught.exception))

    def test_the_summary_says_who_sees_it(self):
        self.assertIn('DD Sales', self.d1.audience_summary)
        self.assertEqual(self.d2.audience_summary, 'Everyone in the company')


@tagged('post_install', '-at_install')
class TestPortalAndTwoViewers(DashboardCase):
    """S14: the proofs the audit found missing."""

    def test_portal_gets_access_error_on_every_model(self):
        """B1: no portal or public row exists on any model of this module."""
        models = [name for name in self.env.registry
                  if name.startswith('dashboard.')]
        self.assertIn('dashboard.model.policy', models)
        for model in models:
            with self.subTest(model=model):
                with self.assertRaises(AccessError):
                    self.env[model].with_user(self.portal).search([])
        with self.assertRaises(AccessError):
            self.env['dashboard.board'].with_user(self.portal).load_board(self.d2.id)

    def test_two_viewers_with_different_rules_see_different_numbers(self):
        """B3: the same tile, read as each viewer."""
        belgium = self.env.ref('base.be')
        self.env['res.partner'].create([
            {'name': 'DDV One', 'country_id': belgium.id},
            {'name': 'DDV Two', 'country_id': belgium.id},
            {'name': 'DDV Three', 'country_id': self.env.ref('base.fr').id},
        ])
        viewer = self._make_user('dd_viewer_rule', [self.env.ref('base.group_user')])
        self.env['ir.rule'].create({
            'name': 'DD test: dd_viewer_rule sees Belgian contacts only',
            'model_id': self.partner_model,
            'domain_force': "[('country_id.code', '=', 'BE')] "
                            "if user.login == 'dd_viewer_rule' else []",
        })
        tile = self.env['dashboard.widget'].create({
            'board_id': self.d2.id, 'name': 'DDV contacts', 'kind': 'tile',
            'model_id': self.partner_model, 'domain': "[('name', 'like', 'DDV ')]",
        })
        admin = self.env.ref('base.user_admin')
        as_viewer = tile.with_user(viewer)._render_one()
        as_admin = tile.with_user(admin)._render_one()
        self.assertFalse(as_viewer['error'], as_viewer['error'])
        self.assertEqual(as_viewer['value'], 2)
        self.assertEqual(as_admin['value'], 3)

    def test_this_module_grants_nothing_outside_its_own_models(self):
        rows = self.env['ir.model.access'].search([
            ('id', 'in', self.env['ir.model.data'].search([
                ('module', '=', 'kx_dashboard_designer'),
                ('model', '=', 'ir.model.access'),
            ]).mapped('res_id')),
        ])
        self.assertTrue(rows)
        for row in rows:
            self.assertTrue(row.model_id.model.startswith('dashboard.'), row.name)
            self.assertTrue(row.group_id, "%s has no group" % row.name)
            self.assertNotIn(row.group_id, (self.env.ref('base.group_portal'),
                                            self.env.ref('base.group_public')))

    def test_the_designer_role_alone_is_not_administrator(self):
        self.assertFalse(self.owner.has_group(
            'kx_dashboard_designer.group_dashboard_admin'))
        self.assertTrue(self.dd_admin.has_group(
            'kx_dashboard_designer.group_dashboard_designer'))
        self.assertTrue(self.env.ref('base.user_admin').has_group(
            'kx_dashboard_designer.group_dashboard_admin'))

    def test_the_privilege_reads_business_dashboards(self):
        """Decision D5: label only, XML ids unchanged."""
        self.assertEqual(self.env.ref(
            'kx_dashboard_designer.privilege_dashboard_designer').name,
            'Business Dashboards')
        self.assertEqual(self.env.ref(
            'kx_dashboard_designer.module_category_dashboard_designer').name,
            'Business Dashboards')

    def test_load_board_refuses_with_a_sentence_not_a_traceback(self):
        with self.assertRaises(AccessError) as caught:
            self.env['dashboard.board'].with_user(self.outsider).load_board(
                self.d1.id)
        self.assertIn('not shared with you', str(caught.exception))
        with self.assertRaises(AccessError):
            self.env['dashboard.board'].with_user(self.outsider).load_widget(
                self.d1_widget.id)
