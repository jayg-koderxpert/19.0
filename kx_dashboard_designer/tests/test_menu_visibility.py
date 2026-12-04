"""A published menu is shown to exactly the people who may open the dashboard
(1.1.0 menu fix; replaces decision 3, "audience groups only").

Who may open a dashboard: its audience groups and named people, its owner and
editors, dashboard administrators - within its company. The menu carries the
audience groups, the Dashboard Administrator group and the dashboard's hidden
menu group (owner, editors, named people); for a dashboard of one company it
carries the menu group alone, which then lists everyone who may open it in
that company. "Everyone in the company" dashboards keep every internal user.

Visibility is asked the way the web client asks it: ``ir.ui.menu.load_menus``
as each user.
"""

from unittest.mock import patch

from odoo.exceptions import AccessError, ValidationError
from odoo.fields import Command
from odoo.tests import HttpCase, tagged

from .common import DashboardCase, DashboardFixture


class MenuCase(DashboardCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.admin = cls.env.ref('base.user_admin')
        cls.admin_role = cls.env.ref('kx_dashboard_designer.group_dashboard_admin')
        cls.group_user = cls.env.ref('base.group_user')
        # In DD Sales, but with access to company B only.
        cls.sales_b = cls._make_user('dd_sales_company_b', [cls.group_user, cls.g_sales],
                                     company=cls.company_b)

    def visible(self, user, board):
        """Whether ``user`` gets ``board``'s menu from load_menus."""
        if not board.menu_id:
            return False
        try:
            menus = self.env['ir.ui.menu'].with_user(user).load_menus(debug=False)
        except AccessError:
            # Portal users have no read access to ir.ui.menu at all.
            return False
        return board.menu_id.id in menus

    def assertVisibility(self, board, expected):
        for user, wanted in expected.items():
            with self.subTest(user=user.login, wanted=wanted):
                self.assertEqual(self.visible(user, board), wanted)


@tagged('post_install', '-at_install')
class TestMenuPerRole(MenuCase):
    """Every role of the fixture, on each kind of audience."""

    def test_a_company_dashboard_reaches_everyone_who_may_open_it_there(self):
        self.d1.action_publish_menu()
        self.assertEqual(self.d1.menu_id.group_ids, self.d1.menu_group_id)
        self.assertVisibility(self.d1, {
            self.admin: True,             # Settings administrator
            self.dd_admin: True,          # Dashboard administrator only
            self.owner: True,             # owner, not in DD Sales
            self.editor: True,            # editor, not in DD Sales
            self.reader_user: True,       # shared with by name
            self.reader_group: True,      # member of DD Sales
            self.outsider: False,         # no access
            self.other_designer: False,   # designer, not on this dashboard
            self.company_b_user: False,   # other company, not in the audience
            self.sales_b: False,          # in DD Sales, but no access to company A
            self.portal: False,
        })
        # The visibility is the read access, person by person.
        for user in (self.owner, self.editor, self.reader_user, self.reader_group,
                     self.dd_admin):
            self.assertTrue(self.d1.with_user(user).has_access('read'), user.login)
        for user in (self.outsider, self.other_designer):
            self.assertFalse(self.d1.with_user(user).has_access('read'), user.login)

    def test_a_dashboard_of_every_company_carries_the_groups_themselves(self):
        self.d1.company_id = False
        self.d1.action_publish_menu()
        self.assertEqual(self.d1.menu_id.group_ids,
                         self.g_sales | self.admin_role | self.d1.menu_group_id)
        self.assertEqual(self.d1.menu_group_id.user_ids,
                         self.owner | self.editor | self.reader_user)
        self.assertVisibility(self.d1, {
            self.admin: True, self.dd_admin: True, self.owner: True,
            self.editor: True, self.reader_user: True, self.reader_group: True,
            self.sales_b: True,           # no company on the dashboard
            self.outsider: False, self.other_designer: False,
            self.company_b_user: False, self.portal: False,
        })

    def test_a_dashboard_shared_with_people_only_reaches_those_people(self):
        self.d4.with_user(self.owner).action_publish_menu()
        self.assertVisibility(self.d4, {
            self.admin: True, self.dd_admin: True, self.owner: True,
            self.reader_user: True,
            self.reader_group: False, self.editor: False, self.outsider: False,
            self.company_b_user: False, self.portal: False,
        })

    def test_everyone_in_the_company_keeps_every_internal_user(self):
        """Unchanged behaviour: the menu is shown to base.group_user, users of
        other companies included (they get the warning's gap)."""
        self.d2.action_publish_menu()
        self.assertEqual(self.d2.menu_id.group_ids, self.group_user)
        self.assertVisibility(self.d2, {
            self.admin: True, self.owner: True, self.outsider: True,
            self.reader_group: True, self.company_b_user: True,
            self.portal: False,
        })
        self.assertTrue(self.d2.menu_visibility_warning)

    def test_the_menu_group_grants_nothing_but_the_menu(self):
        self.d1.action_publish_menu()
        group = self.d1.menu_group_id
        self.assertTrue(group)
        self.assertFalse(group.privilege_id, "no privilege: hidden on the user form")
        self.assertFalse(group.implied_ids)
        self.assertFalse(group.implied_by_ids)
        self.assertFalse(group.model_access)
        self.assertFalse(group.rule_groups)
        self.assertFalse(group.view_access)
        self.assertFalse(group.api_key_duration)
        self.assertEqual(group.menu_access, self.d1.menu_id)
        self.assertFalse(self.env['ir.rule'].search([('groups', 'in', group.ids)]))
        self.assertFalse(self.env['ir.model.access'].search([('group_id', '=', group.id)]))
        # Its members gain no read access by it: the outsider, slipped into
        # the group by hand, still cannot open the dashboard.
        self.env.cr.execute("INSERT INTO res_groups_users_rel (gid, uid) VALUES (%s, %s)",
                            (group.id, self.outsider.id))
        self.env.invalidate_all()
        self.env.registry.clear_cache()
        self.assertFalse(self.d1.with_user(self.outsider).has_access('read'))

    def test_the_user_form_does_not_list_the_menu_group(self):
        """Odoo 19's user form lists privileges by category; a group without a
        privilege appears only under Extra Rights, in developer mode (see
        web/static/src/webclient/res_user_group_ids_field)."""
        self.d1.action_publish_menu()
        group = self.d1.menu_group_id
        hierarchy = self.env['res.groups']._get_view_group_hierarchy()
        self.assertFalse(hierarchy['groups'][group.id]['privilege_id'])
        listed = {gid for privilege in hierarchy['privileges'].values()
                  for gid in privilege['group_ids']}
        self.assertNotIn(group.id, listed)

    def test_the_menu_group_is_not_an_audience(self):
        self.d1.action_publish_menu()
        group = self.d1.menu_group_id
        domain = [('dashboard_menu_board_ids', '=', False)]
        for user in (self.owner, self.other_designer, self.dd_admin):
            with self.subTest(user=user.login):
                offered = self.env['res.groups'].with_user(user).search(domain)
                self.assertNotIn(group, offered)
                self.assertIn(self.g_sales, offered)
        self.assertIn("dashboard_menu_board_ids", self.env['dashboard.board']._fields[
            'group_ids'].domain)
        with self.assertRaises(ValidationError):
            self.d2.with_user(self.owner).group_ids = [Command.link(group.id)]
        with self.assertRaises(ValidationError):
            self.d1.with_user(self.dd_admin).group_ids = [Command.link(group.id)]

    def test_portal_users_are_never_members(self):
        self.d4.audience_user_ids = [Command.link(self.portal.id)]
        self.d4.action_publish_menu()
        self.assertNotIn(self.portal, self.d4.menu_group_id.user_ids)
        self.assertFalse(self.visible(self.portal, self.d4))


@tagged('post_install', '-at_install')
class TestMenuSync(MenuCase):
    """The menu follows every change of who may open the dashboard."""

    def setUp(self):
        super().setUp()
        self.d1.action_publish_menu()

    # --- changes on the dashboard ---------------------------------------

    def test_a_new_owner_sees_it_and_the_old_one_stays_as_editor(self):
        self.assertFalse(self.visible(self.other_designer, self.d1))
        self.d1.with_user(self.dd_admin).user_id = self.other_designer
        self.assertTrue(self.visible(self.other_designer, self.d1))
        self.assertTrue(self.visible(self.owner, self.d1), "kept on as editor")

    def test_editors_added_and_removed(self):
        self.d1.with_user(self.owner).editor_ids = [Command.link(self.other_designer.id)]
        self.assertTrue(self.visible(self.other_designer, self.d1))
        self.d1.with_user(self.owner).editor_ids = [Command.unlink(self.editor.id)]
        self.assertFalse(self.visible(self.editor, self.d1))

    def test_people_added_and_removed(self):
        self.d1.with_user(self.editor).audience_user_ids = [Command.link(self.outsider.id)]
        self.assertTrue(self.visible(self.outsider, self.d1))
        self.d1.with_user(self.editor).audience_user_ids = [Command.unlink(self.outsider.id)]
        self.assertFalse(self.visible(self.outsider, self.d1))

    def test_groups_added_and_removed(self):
        crew = self.env['res.groups'].create({'name': 'DD Crew',
                                              'user_ids': [Command.set(self.outsider.ids)]})
        self.d1.with_user(self.owner).group_ids = [Command.link(crew.id)]
        self.assertTrue(self.visible(self.outsider, self.d1))
        self.d1.with_user(self.owner).group_ids = [Command.unlink(crew.id)]
        self.assertFalse(self.visible(self.outsider, self.d1))
        self.d1.with_user(self.owner).group_ids = [Command.clear()]
        self.assertFalse(self.visible(self.reader_group, self.d1))
        self.assertTrue(self.visible(self.reader_user, self.d1))
        self.assertTrue(self.d1.menu_published)

    def test_the_company_of_the_dashboard(self):
        self.assertFalse(self.visible(self.sales_b, self.d1))
        self.d1.company_id = self.company_b
        # Company A users cannot open a company B dashboard, owner included.
        for user in (self.reader_group, self.owner, self.reader_user):
            self.assertFalse(self.visible(user, self.d1), user.login)
            self.assertFalse(self.d1.with_user(user).has_access('read'), user.login)
        self.assertTrue(self.visible(self.sales_b, self.d1))
        self.d1.company_id = False
        for user in (self.reader_group, self.owner, self.reader_user, self.sales_b):
            self.assertTrue(self.visible(user, self.d1), user.login)
        self.assertEqual(self.d1.menu_id.group_ids,
                         self.g_sales | self.admin_role | self.d1.menu_group_id)

    def test_unpublish_removes_the_group_and_publish_builds_a_new_one(self):
        group = self.d1.menu_group_id
        self.d1.with_user(self.owner).action_unpublish_menu()
        self.assertFalse(group.exists())
        self.assertFalse(self.d1.menu_group_id)
        self.assertFalse(self.visible(self.owner, self.d1))
        self.d1.with_user(self.owner).action_publish_menu()
        self.assertTrue(self.d1.menu_group_id)
        self.assertNotEqual(self.d1.menu_group_id, group)
        self.assertTrue(self.visible(self.owner, self.d1))

    def test_archiving_hides_the_menu_and_keeps_the_group(self):
        group = self.d1.menu_group_id
        self.d1.with_user(self.owner).active = False
        self.assertFalse(self.visible(self.owner, self.d1))
        self.assertEqual(self.d1.menu_group_id, group)
        self.d1.with_user(self.owner).active = True
        self.assertTrue(self.visible(self.reader_user, self.d1))

    def test_deleting_the_dashboard_removes_its_group(self):
        group, menu = self.d1.menu_group_id, self.d1.menu_id
        self.d1.with_user(self.owner).unlink()
        self.assertFalse(group.exists() or menu.exists())

    def test_a_copy_has_no_group_and_leaves_the_source_s_alone(self):
        group = self.d1.menu_group_id
        members = group.user_ids
        copy = self.d1.with_user(self.editor).copy()
        self.assertFalse(copy.menu_group_id or copy.menu_published)
        self.assertEqual(self.d1.menu_group_id, group)
        self.assertEqual(group.user_ids, members)
        copy.with_user(self.editor).action_publish_menu()
        self.assertNotEqual(copy.menu_group_id, group)
        self.assertTrue(self.visible(self.editor, copy))
        self.assertFalse(self.visible(self.owner, copy), "not the copy's owner")

    def test_an_import_has_no_group(self):
        exported = self.d1.with_user(self.owner).export_definitions()
        result = self.env['dashboard.board'].with_user(self.owner).import_definitions(
            exported)
        imported = self.env['dashboard.board'].browse(result['board_ids'])
        self.assertTrue(imported)
        self.assertFalse(imported.menu_group_id or imported.menu_published)
        imported.with_user(self.owner).action_publish_menu()
        self.assertEqual(imported.menu_group_id.user_ids & (self.owner | self.outsider),
                         self.owner)

    # --- changes on users and groups ------------------------------------

    def test_an_editor_who_loses_the_designer_role_keeps_the_menu(self):
        """They may still open the dashboard (the read rule names editors), so
        they keep its menu; they may no longer change it."""
        self.editor.group_ids = [Command.link(self.group_user.id),
                                 Command.unlink(self.designer_group.id)]
        self.assertTrue(self.d1.with_user(self.editor).has_access('read'))
        self.assertFalse(self.d1.with_user(self.editor).has_access('write'))
        self.assertTrue(self.visible(self.editor, self.d1))

    def test_a_dashboard_administrator_who_loses_the_role_loses_the_menu(self):
        self.assertTrue(self.visible(self.dd_admin, self.d1))
        self.dd_admin.group_ids = [Command.link(self.group_user.id),
                                   Command.unlink(self.admin_role.id)]
        self.assertFalse(self.d1.with_user(self.dd_admin).has_access('read'))
        self.assertFalse(self.visible(self.dd_admin, self.d1))

    def test_archived_users_drop_out_and_come_back(self):
        self.editor.active = False
        self.assertNotIn(self.editor, self.d1.menu_group_id.with_context(
            active_test=False).user_ids)
        self.editor.active = True
        self.assertTrue(self.visible(self.editor, self.d1))

    def test_a_user_who_becomes_portal_drops_out(self):
        self.reader_user.group_ids = [Command.set([self.env.ref('base.group_portal').id])]
        self.assertTrue(self.reader_user.share)
        self.assertNotIn(self.reader_user, self.d1.menu_group_id.user_ids)

    def test_a_new_user_in_an_audience_group(self):
        newcomer = self._make_user('dd_newcomer', [self.group_user, self.g_sales])
        self.assertTrue(self.visible(newcomer, self.d1))
        elsewhere = self._make_user('dd_newcomer_b', [self.group_user, self.g_sales],
                                    company=self.company_b)
        self.assertFalse(self.visible(elsewhere, self.d1))

    def test_joining_and_leaving_an_audience_group(self):
        self.outsider.group_ids = [Command.link(self.g_sales.id)]
        self.assertTrue(self.visible(self.outsider, self.d1))
        self.outsider.group_ids = [Command.unlink(self.g_sales.id)]
        self.assertFalse(self.visible(self.outsider, self.d1))
        # From the group's side, as on the group form.
        self.g_sales.user_ids = [Command.link(self.outsider.id)]
        self.assertTrue(self.visible(self.outsider, self.d1))
        self.g_sales.user_ids = [Command.unlink(self.outsider.id)]
        self.assertFalse(self.visible(self.outsider, self.d1))

    def test_a_group_that_implies_an_audience_group(self):
        leads = self.env['res.groups'].create({
            'name': 'DD Leads', 'user_ids': [Command.set(self.outsider.ids)],
            'implied_ids': [Command.set(self.g_sales.ids)]})
        self.assertTrue(self.visible(self.outsider, self.d1))
        leads.implied_ids = [Command.clear()]
        self.assertFalse(self.visible(self.outsider, self.d1))

    def test_gaining_and_losing_access_to_the_company(self):
        self.sales_b.company_ids = [Command.link(self.company_a.id)]
        self.assertTrue(self.visible(self.sales_b, self.d1))
        self.sales_b.company_ids = [Command.unlink(self.company_a.id)]
        self.assertFalse(self.visible(self.sales_b, self.d1))

    def test_deleting_an_audience_group(self):
        self.g_sales.unlink()
        self.assertFalse(self.visible(self.reader_group, self.d1))
        self.assertTrue(self.visible(self.reader_user, self.d1))

    def test_hand_edits_of_the_group_are_undone(self):
        group = self.d1.menu_group_id
        self.outsider.group_ids = [Command.link(group.id)]
        self.assertNotIn(self.outsider, group.user_ids)
        group.user_ids = [Command.link(self.outsider.id)]
        self.assertNotIn(self.outsider, group.user_ids)
        group.user_ids = [Command.unlink(self.owner.id)]
        self.assertIn(self.owner, group.user_ids)
        self.assertFalse(self.visible(self.outsider, self.d1))

    def test_a_deleted_group_is_built_again(self):
        self.d1.menu_group_id.unlink()
        self.assertTrue(self.d1.menu_group_id)
        self.assertEqual(self.d1.menu_id.group_ids, self.d1.menu_group_id)
        self.assertTrue(self.visible(self.owner, self.d1))

    # --- the re-sync on upgrade -----------------------------------------

    def test_a_menu_published_by_earlier_code_is_repaired(self):
        """What the pre-fix code left: the menu on the audience group alone,
        no menu group. The re-sync run on update gives the fixed menu."""
        Board = self.env['dashboard.board']
        self.d1._drop_menu()
        self.env.cr.execute("UPDATE dashboard_board SET menu_published = TRUE "
                            "WHERE id = %s", [self.d1.id])
        self.d1.invalidate_recordset()
        action = self.env['ir.actions.client'].create({
            'name': self.d1.name, 'tag': 'kx_dashboard_designer.board',
            'params': {'board_id': self.d1.id}})
        menu = self.env['ir.ui.menu'].create({
            'name': self.d1.name, 'action': 'ir.actions.client,%s' % action.id,
            'parent_id': self.env.ref('kx_dashboard_designer.menu_dashboard_root').id,
            'group_ids': [Command.set(self.g_sales.ids)]})
        self.env.cr.execute("UPDATE dashboard_board SET menu_id = %s, action_id = %s "
                            "WHERE id = %s", [menu.id, action.id, self.d1.id])
        self.d1.invalidate_recordset()
        self.assertFalse(self.visible(self.owner, self.d1), "the reported defect")
        self.assertFalse(self.visible(self.admin, self.d1), "the reported defect")
        published = Board.with_context(active_test=False).search_count(
            [('menu_published', '=', True)])
        self.assertEqual(Board._sync_published_menus(), published)
        self.assertEqual(self.d1.menu_id, menu, "same menu, repaired in place")
        self.assertEqual(menu.group_ids, self.d1.menu_group_id)
        for user in (self.admin, self.owner, self.editor, self.reader_user,
                     self.reader_group):
            self.assertTrue(self.visible(user, self.d1), user.login)

    def test_a_re_sync_with_nothing_to_do_writes_nothing(self):
        Menu = type(self.env['ir.ui.menu'])
        Groups = type(self.env['res.groups'])
        menu_write, group_write = Menu.write, Groups.write
        calls = []

        def spy(original):
            def write(records, vals):
                calls.append((records._name, vals))
                return original(records, vals)
            return write

        with patch.object(Menu, 'write', spy(menu_write)), \
                patch.object(Groups, 'write', spy(group_write)):
            self.env['dashboard.board']._sync_published_menus()
        self.assertEqual(calls, [])


@tagged('post_install', '-at_install')
class TestMenuTours(DashboardFixture, HttpCase):
    """In the browser: the navbar of the Business Dashboards app."""

    browser_size = '1920x1080'

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.setup_dashboard_fixture()
        cls.d1.action_publish_menu()

    def test_the_user_shared_with_by_name_finds_the_menu(self):
        self.assertNotIn(self.g_sales, self.reader_user.all_group_ids)
        self.start_tour('/odoo', 'dashboard_designer_menu_named_reader_tour',
                        login='dd_reader_user')

    def test_an_outsider_does_not_get_the_menu(self):
        self.start_tour('/odoo', 'dashboard_designer_menu_outsider_tour',
                        login='dd_outsider')

    def test_the_user_form_does_not_show_the_menu_group(self):
        self.assertTrue(self.d1.menu_group_id)
        self.start_tour('/odoo/action-base.action_res_users/%s' % self.owner.id,
                        'dashboard_designer_menu_user_form_tour', login='admin')
