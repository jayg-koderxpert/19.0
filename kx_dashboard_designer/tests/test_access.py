import json

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestAccess(TransactionCase):
    """Designing is administration; reading is not.

    The product this replaces declares a group of a similar name and then grants
    every internal user full create, write and unlink on every one of its
    tables, so one RPC call goes around it. These tests are written against a
    real user, through the ORM, for that reason.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.employee = cls.env['res.users'].create({
            'name': 'Emma Employee',
            'login': 'dd_employee',
            'group_ids': [(6, 0, [cls.env.ref('base.group_user').id])],
        })
        cls.designer = cls.env['res.users'].create({
            'name': 'Dana Designer',
            'login': 'dd_designer',
            'group_ids': [(6, 0, [
                cls.env.ref('base.group_user').id,
                cls.env.ref('kx_dashboard_designer.group_dashboard_designer').id,
            ])],
        })
        cls.board = cls.env['dashboard.board'].create({'name': 'Everyone'})
        cls.widget = cls.env['dashboard.widget'].create({
            'board_id': cls.board.id,
            'name': 'Contacts',
            'model_id': cls.env['ir.model']._get_id('res.partner'),
        })

    # --- Designing --------------------------------------------------------

    def test_an_employee_may_read_a_dashboard(self):
        self.board.with_user(self.employee).read(['name'])

    def test_an_employee_may_not_create_a_dashboard(self):
        with self.assertRaises(AccessError):
            self.env['dashboard.board'].with_user(self.employee).create(
                {'name': 'Mine'})

    def test_an_employee_may_not_change_a_dashboard(self):
        with self.assertRaises(AccessError):
            self.board.with_user(self.employee).name = 'Renamed'

    def test_an_employee_may_not_delete_a_dashboard(self):
        with self.assertRaises(AccessError):
            self.board.with_user(self.employee).unlink()

    def test_an_employee_may_not_add_a_widget(self):
        with self.assertRaises(AccessError):
            self.env['dashboard.widget'].with_user(self.employee).create({
                'board_id': self.board.id, 'name': 'Sneaky',
                'model_id': self.env['ir.model']._get_id('res.users'),
            })

    def test_an_employee_may_not_rearrange_a_dashboard(self):
        """Moving a tile changes what everybody else sees."""
        with self.assertRaises(AccessError):
            self.env['dashboard.board'].with_user(self.employee).save_layout(
                self.board.id, [{'id': self.widget.id, 'column': 6}])

    def test_a_designer_may_do_all_of_it(self):
        """[changed in 1.1.0] On a dashboard the designer owns: creating one
        makes them its owner."""
        board = self.env['dashboard.board'].with_user(self.designer).create(
            {'name': 'Dana'})
        self.assertEqual(board.user_id, self.designer)
        board.name = 'Dana renamed'
        self.env['dashboard.board'].with_user(self.designer).save_layout(
            board.id, [])
        board.unlink()

    def test_the_administrator_holds_the_designer_role(self):
        self.assertTrue(self.env.ref('base.user_admin').has_group(
            'kx_dashboard_designer.group_dashboard_designer'))
        self.assertTrue(self.env.ref('base.user_admin').has_group(
            'kx_dashboard_designer.group_dashboard_admin'))

    def test_the_designer_role_is_not_given_to_every_employee(self):
        self.assertNotIn(
            self.env.ref('kx_dashboard_designer.group_dashboard_designer'),
            self.env.ref('base.group_user').all_implied_ids)

    # --- Odoo's own rules are left alone ---------------------------------

    def test_installing_this_module_does_not_widen_ir_ui_menu(self):
        """The vendor grants every internal user WRITE on ir.ui.menu, where
        core grants that to administrators alone - so any employee can rename
        or re-point any menu in the database. Menus here are created with
        sudo() from code that has already checked the caller's role, so no
        widening is needed and none happens."""
        Access = self.env['ir.model.access']
        self.assertTrue(Access.check('ir.ui.menu', 'read',
                                     raise_exception=False))
        employee_env = self.env(user=self.employee)
        self.assertFalse(
            employee_env['ir.model.access'].check(
                'ir.ui.menu', 'write', raise_exception=False),
            "an ordinary employee must not be able to write to ir.ui.menu")

    def test_this_module_grants_nothing_outside_its_own_models(self):
        granted = self.env['ir.model.access'].search([
            ('id', 'in', self.env['ir.model.data'].search([
                ('module', '=', 'kx_dashboard_designer'),
                ('model', '=', 'ir.model.access'),
            ]).mapped('res_id')),
        ])
        for rule in granted:
            self.assertTrue(
                rule.model_id.model.startswith('dashboard.'),
                "%s grants access to %s, which is not ours to grant"
                % (rule.name, rule.model_id.model))

    # --- Who may open a dashboard ----------------------------------------

    def test_a_dashboard_with_no_groups_opens_for_anyone(self):
        payload = self.env['dashboard.board'].with_user(
            self.employee).load_board(self.board.id)
        self.assertEqual(payload['id'], self.board.id)
        self.assertFalse(payload['can_design'])

    def test_a_restricted_dashboard_does_not_open_for_an_outsider(self):
        """[changed in 1.1.0] Nor can the outsider read its definition by RPC."""
        self.board.group_ids = [(6, 0, [
            self.env.ref('base.group_system').id])]
        with self.assertRaises(AccessError):
            self.env['dashboard.board'].with_user(self.employee).load_board(
                self.board.id)
        Board = self.env['dashboard.board'].with_user(self.employee)
        self.assertNotIn(self.board.id,
                         [row['id'] for row in Board.search_read([], ['name'])])
        Widget = self.env['dashboard.widget'].with_user(self.employee)
        self.assertNotIn(self.widget.id,
                         [row['id'] for row in Widget.search_read([], ['domain'])])

    def test_a_restricted_dashboard_opens_for_a_member(self):
        self.board.group_ids = [(6, 0, [
            self.env.ref('kx_dashboard_designer.group_dashboard_designer').id])]
        payload = self.env['dashboard.board'].with_user(
            self.designer).load_board(self.board.id)
        self.assertEqual(payload['id'], self.board.id)

    def test_the_menu_carries_the_same_groups(self):
        """[changed in 1.1.0] Once the dashboard is shown in a menu.

        [changed in 1.1.0 menu fix] The menu is shown to exactly who may open
        the dashboard. This one belongs to the current company, so the menu
        carries its own menu group, whose members follow the audience group
        (was: the audience group itself). Without a company, the menu carries
        the audience groups, the Dashboard Administrator group and the menu
        group.
        """
        group = self.env.ref('base.group_system')
        self.board.group_ids = [(6, 0, [group.id])]
        self.board.action_publish_menu()
        menu_group = self.board.menu_group_id
        self.assertEqual(self.board.menu_id.group_ids, menu_group)
        self.assertIn(self.env.ref('base.user_admin'), menu_group.user_ids)
        self.assertNotIn(self.designer, menu_group.user_ids)
        other = self.env.ref('kx_dashboard_designer.group_dashboard_designer')
        self.board.group_ids = [(6, 0, [other.id])]
        self.assertEqual(self.board.menu_id.group_ids, menu_group)
        self.assertIn(self.designer, menu_group.user_ids)
        self.assertNotIn(self.employee, menu_group.user_ids)
        self.board.company_id = False
        admin = self.env.ref('kx_dashboard_designer.group_dashboard_admin')
        self.assertEqual(self.board.menu_id.group_ids, other | admin | menu_group)

    # --- A widget reads as its reader ------------------------------------

    def test_a_widget_over_a_forbidden_model_says_so(self):
        """Not a number. The figure is an aggregate through the ORM, so the
        reader's own access decides what it says."""
        widget = self.env['dashboard.widget'].create({
            'board_id': self.board.id,
            'name': 'Access rules',
            'model_id': self.env['ir.model']._get_id('ir.model.access'),
        })
        rendered = widget.with_user(self.employee)._render_one()
        self.assertTrue(rendered['error'])
        self.assertIn('access', rendered['error'].lower())

    def test_an_ordinary_employee_can_actually_open_a_dashboard(self):
        """The one that only a browser found.

        Odoo grants base.group_user 0,0,0,0 on ir.model.fields, so working out
        that a widget groups by `state` and that `state` is a selection is
        itself a forbidden read. Every widget rendered perfectly for an
        administrator and the dashboard was blank for everybody else. The
        vendor met the same wall and granted every employee read on
        ir.model.fields; here the metadata is read with sudo and the figures
        are not.
        """
        board = self.env['dashboard.board'].create({'name': 'For everyone'})
        self.env['dashboard.widget'].create({
            'board_id': board.id, 'name': 'Contacts by type', 'kind': 'bar',
            'model_id': self.env['ir.model']._get_id('res.partner'),
            'group_field_id': self.env['ir.model.fields']._get(
                'res.partner', 'type').id,
            'date_field_id': self.env['ir.model.fields']._get(
                'res.partner', 'create_date').id,
        })
        payload = self.env['dashboard.board'].with_user(
            self.employee).load_board(board.id)
        widget = payload['widgets'][0]
        self.assertFalse(widget['error'], widget.get('error'))
        self.assertTrue(widget['labels'])
        self.assertIn('Contact', widget['labels'])
        self.assertTrue(widget['subtitle'])

    def test_an_employee_still_cannot_read_field_metadata_directly(self):
        """The sudo is inside this module's render path and goes no further -
        installing it does not hand anybody ir.model.fields."""
        with self.assertRaises(AccessError):
            self.env['ir.model.fields'].with_user(self.employee).search(
                [('model', '=', 'res.partner')], limit=1).read(['ttype'])

    # --- Personal filters -------------------------------------------------

    def test_an_employee_may_save_a_filter_of_their_own(self):
        """[changed in 1.1.0] Saved as conditions, never as domain text."""
        filter_id = self.env['dashboard.filter'].with_user(
            self.employee).save_personal(self.board.id, 'Mine', [])
        record = self.env['dashboard.filter'].browse(filter_id)
        self.assertEqual(record.user_id, self.employee)

    def test_an_employee_may_not_save_a_shared_filter(self):
        with self.assertRaises(AccessError):
            self.env['dashboard.filter'].with_user(self.employee).create({
                'board_id': self.board.id, 'name': 'Everyone sees this',
                'domain': "[]",
            })

    def test_one_employee_does_not_see_another_s_filter(self):
        mine = self.env['dashboard.filter'].with_user(
            self.designer).save_personal(self.board.id, 'Dana only', [])
        visible = self.env['dashboard.board'].with_user(
            self.employee).load_board(self.board.id)['filters']
        self.assertNotIn(mine, [entry['id'] for entry in visible])

    def test_an_employee_may_not_change_a_shared_filter(self):
        shared = self.env['dashboard.filter'].create({
            'board_id': self.board.id, 'name': 'Shared', 'domain': "[]"})
        with self.assertRaises(AccessError):
            shared.with_user(self.employee).name = 'Mine now'


@tagged('post_install', '-at_install')
class TestMenusAndPortability(TransactionCase):
    """What a dashboard builds, and what it takes away again."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.board = cls.env['dashboard.board'].create({
            'name': 'Sales overview',
            'menu_name': 'Sales overview',
        })
        cls.env['dashboard.widget'].create({
            'board_id': cls.board.id,
            'name': 'Contacts',
            'model_id': cls.env['ir.model']._get_id('res.partner'),
            'kind': 'bar',
            'group_field_id': cls.env['ir.model.fields']._get(
                'res.partner', 'type').id,
        })

    def test_a_dashboard_creates_a_menu_and_an_action(self):
        """[changed in 1.1.0] Only when it is shown in a menu: creating a
        dashboard builds neither, publishing builds both."""
        self.assertFalse(self.board.menu_id)
        self.assertFalse(self.board.action_id)
        self.board.action_publish_menu()
        self.assertTrue(self.board.menu_id)
        self.assertTrue(self.board.action_id)
        self.assertEqual(self.board.action_id.tag,
                         'kx_dashboard_designer.board')

    def test_the_menu_points_at_the_action(self):
        """A reference field is stored as text and is not checked on write, so
        a wrong value is accepted quietly and then breaks the menu tree for
        every user in the database. Read it back."""
        self.board.action_publish_menu()
        self.env.invalidate_all()
        self.assertEqual(
            self.board.menu_id.read(['action'])[0]['action'],
            'ir.actions.client,%s' % self.board.action_id.id)
        self.assertIn(self.board.menu_id.id,
                      self.env['ir.ui.menu']._visible_menu_ids())

    def test_renaming_a_dashboard_renames_its_menu(self):
        self.board.action_publish_menu()
        self.board.name = 'Renamed'
        self.board.menu_name = 'Renamed'
        self.assertEqual(self.board.menu_id.name, 'Renamed')

    def test_deleting_a_dashboard_removes_its_menu_and_action(self):
        self.board.action_publish_menu()
        menu, action = self.board.menu_id, self.board.action_id
        self.assertTrue(menu and action)
        self.board.unlink()
        self.assertFalse(menu.exists())
        self.assertFalse(action.exists())

    # --- The grid ---------------------------------------------------------

    def test_two_widgets_cannot_be_saved_on_top_of_each_other(self):
        """CSS grid stacks two items claiming the same cells, and the one
        underneath reads as a widget that has vanished. Found by dragging one
        card onto another in a browser; the suite had nothing to say about it,
        because the numbers were all correct."""
        first = self.board.widget_ids[0]
        second = self.env['dashboard.widget'].create({
            'board_id': self.board.id, 'name': 'Second',
            'model_id': self.env['ir.model']._get_id('res.partner'),
            'column': 6, 'row': 0, 'width': 3, 'height': 4,
        })
        self.env['dashboard.board'].save_layout(self.board.id, [
            {'id': first.id, 'column': 6, 'row': 0, 'width': 3, 'height': 4},
            {'id': second.id, 'column': 6, 'row': 0, 'width': 3, 'height': 4},
        ])
        boxes = [(w.column, w.row, w.width, w.height)
                 for w in (first + second)]
        self.assertNotEqual(boxes[0], boxes[1])
        self.assertFalse(self._overlapping(first, second))

    def test_a_layout_the_browser_never_sent_still_keeps_its_widgets_apart(self):
        """Widgets the payload does not mention take part in the check too."""
        first = self.board.widget_ids[0]
        first.write({'column': 0, 'row': 0, 'width': 6, 'height': 4})
        second = self.env['dashboard.widget'].create({
            'board_id': self.board.id, 'name': 'Untouched',
            'model_id': self.env['ir.model']._get_id('res.partner'),
            'column': 0, 'row': 8, 'width': 6, 'height': 4,
        })
        self.env['dashboard.board'].save_layout(self.board.id, [
            {'id': second.id, 'column': 0, 'row': 0, 'width': 6, 'height': 4},
        ])
        self.assertFalse(self._overlapping(first, second))

    def test_a_widget_cannot_be_pushed_off_the_right_edge(self):
        widget = self.board.widget_ids[0]
        self.env['dashboard.board'].save_layout(self.board.id, [
            {'id': widget.id, 'column': 11, 'row': 0, 'width': 6, 'height': 4},
        ])
        self.assertLessEqual(widget.column + widget.width, 12)

    def _overlapping(self, one, other):
        return (one.column < other.column + other.width
                and other.column < one.column + one.width
                and one.row < other.row + other.height
                and other.row < one.row + one.height)

    # --- Export and import ------------------------------------------------

    def test_an_export_names_models_and_fields_rather_than_numbering_them(self):
        """An export is for another database, where ir.model ids differ."""
        definition = self.board.export_definition()
        widget = definition['widgets'][0]
        self.assertEqual(widget['model'], 'res.partner')
        self.assertEqual(widget['group_field'], 'type')
        self.assertNotIn('model_id', widget)

    def test_a_dashboard_survives_a_round_trip(self):
        definition = json.dumps(self.board.export_definition())
        result = self.env['dashboard.board'].import_definition(definition)
        rebuilt = self.env['dashboard.board'].browse(result['board_id'])
        self.assertFalse(result['skipped'])
        self.assertNotEqual(rebuilt.id, self.board.id)
        self.assertEqual(len(rebuilt.widget_ids), len(self.board.widget_ids))
        self.assertEqual(rebuilt.widget_ids.group_field_id,
                         self.board.widget_ids.group_field_id)
        # [changed in 1.1.0] An import never publishes a menu.
        self.assertFalse(rebuilt.menu_id)
        self.assertFalse(rebuilt.menu_published)

    def test_an_import_keeps_what_it_can_and_says_what_it_could_not(self):
        """A definition from another database can name a model this one has not
        installed. Importing the rest beats refusing the file."""
        definition = self.board.export_definition()
        definition['widgets'].append(dict(definition['widgets'][0],
                                          name='From another database',
                                          model='not.a.model.here'))
        result = self.env['dashboard.board'].import_definition(definition)
        rebuilt = self.env['dashboard.board'].browse(result['board_id'])
        self.assertEqual(len(result['skipped']), 1)
        self.assertIn('From another database', result['skipped'][0])
        self.assertEqual(len(rebuilt.widget_ids), 1)

    def test_importing_a_dashboard_that_is_already_here_renames_it(self):
        """The normal case, not an error: moving one from staging to
        production, or keeping last quarter's beside this quarter's."""
        definition = self.board.export_definition()
        first = self.env['dashboard.board'].browse(
            self.env['dashboard.board'].import_definition(
                dict(definition))['board_id'])
        second = self.env['dashboard.board'].browse(
            self.env['dashboard.board'].import_definition(
                dict(definition))['board_id'])
        self.assertEqual(first.name, 'Sales overview (2)')
        self.assertEqual(second.name, 'Sales overview (3)')

    def test_a_file_that_is_not_a_definition_is_refused(self):
        with self.assertRaises(UserError):
            self.env['dashboard.board'].import_definition('{"hello": "world"}')
        with self.assertRaises(UserError):
            self.env['dashboard.board'].import_definition('not json at all')

    def test_an_employee_may_not_import_a_dashboard(self):
        employee = self.env['res.users'].create({
            'name': 'Ivan Importer', 'login': 'dd_importer',
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id])],
        })
        with self.assertRaises(AccessError):
            self.env['dashboard.board'].with_user(employee).import_definition(
                json.dumps(self.board.export_definition()))
