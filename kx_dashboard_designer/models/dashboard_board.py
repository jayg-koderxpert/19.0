import json
import logging

import psycopg2

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.fields import Command, Domain
from odoo.tools import mute_logger

from .date_periods import PERIOD_KEYS, PERIOD_SELECTION

_logger = logging.getLogger(__name__)

#: How often a dashboard may refresh itself. Anything under a minute turns a
#: wall display into a load generator, and nobody watches a number change more
#: often than that on purpose.
REFRESH_SELECTION = [
    ('0', 'Never'),
    ('60', 'Every minute'),
    ('300', 'Every 5 minutes'),
    ('900', 'Every 15 minutes'),
    ('1800', 'Every 30 minutes'),
    ('3600', 'Every hour'),
]

#: The client action this module's menus point at.
CLIENT_TAG = 'kx_dashboard_designer.board'

#: The icon beside a dashboard in the dashboard screen's own menu. A fixed list
#: rather than a free Char: a mistyped class draws nothing, and the menu folds
#: to icons only, where an empty square is a dashboard nobody can find. The
#: keys are Font Awesome names; the screen draws its own outline version of
#: each (static/src/dashboard/side_menu_icon.js).
ICON_SELECTION = [
    ('fa-th-large', 'Grid'),
    ('fa-home', 'Home'),
    ('fa-line-chart', 'Line Chart'),
    ('fa-bar-chart', 'Bar Chart'),
    ('fa-pie-chart', 'Pie Chart'),
    ('fa-area-chart', 'Area Chart'),
    ('fa-tachometer', 'Gauge'),
    ('fa-money', 'Money'),
    ('fa-shopping-cart', 'Cart'),
    ('fa-users', 'People'),
    ('fa-user', 'Person'),
    ('fa-briefcase', 'Briefcase'),
    ('fa-truck', 'Truck'),
    ('fa-cubes', 'Stock'),
    ('fa-calendar', 'Calendar'),
    ('fa-bell', 'Bell'),
    ('fa-comments', 'Messages'),
    ('fa-star', 'Star'),
    ('fa-filter', 'Funnel'),
]
DEFAULT_ICON = 'fa-th-large'

#: How wide the grid is. Twelve, for the same reason Bootstrap is twelve: it
#: divides by two, three, four and six. Mirrored by COLUMNS in dashboard_board.js.
GRID_COLUMNS = 12

DESIGNER_GROUP = 'kx_dashboard_designer.group_dashboard_designer'
ADMIN_GROUP = 'kx_dashboard_designer.group_dashboard_admin'
ROOT_MENU = 'kx_dashboard_designer.menu_dashboard_root'

#: Widgets per dashboard. Past the first the dashboard warns the designer;
#: past the second it refuses another widget. Every widget is a query on every
#: refresh, for every reader.
WIDGET_WARNING = 30
WIDGET_LIMIT = 60

#: The schema an export is written in, and the ones an import accepts. Version 1
#: is what 19.0.1.0.0 wrote; its menu keys are ignored.
EXPORT_VERSION = 2
IMPORT_VERSIONS = (1, 2)
IMPORT_MAX_BYTES = 5 * 1024 * 1024
IMPORT_MAX_DASHBOARDS = 20

#: Fields the client may never write directly. Publication goes through
#: action_publish_menu / action_unpublish_menu, which check who is asking and
#: where the menu would go.
MENU_STATE_FIELDS = frozenset({'menu_published', 'menu_id', 'action_id',
                               'menu_group_id'})
#: Fields whose change must reach a published menu: its name and place, and
#: who may open the dashboard (the menu is shown to exactly those people).
MENU_SYNC_FIELDS = frozenset({'name', 'menu_name', 'parent_menu_id',
                              'menu_sequence', 'group_ids',
                              'audience_user_ids', 'active',
                              'menu_published', 'user_id', 'editor_ids',
                              'company_id'})
#: Set in the context while this module writes its own menu groups, so the
#: res.users / res.groups hooks that call for a re-sync do not re-enter it.
MENU_SYNC_CONTEXT = 'dashboard_designer_menu_sync'


def overlaps(a, b):
    return (a['column'] < b['column'] + b['width']
            and b['column'] < a['column'] + a['width']
            and a['row'] < b['row'] + b['height']
            and b['row'] < a['row'] + a['height'])


def compact(positions):
    """Push widgets down until none sits on top of another.

    CSS grid stacks two items that claim the same cells, and a card hidden
    under another reads as a widget that has vanished. The browser does this as
    you drag, for the feedback; it is done again here because a layout arrives
    from a client and "the browser already checked" is not a guarantee about
    anything.

    ``positions`` maps id to a dict of column/row/width/height, and the same
    mapping comes back with rows adjusted.
    """
    placed = []
    for widget_id in sorted(positions,
                            key=lambda key: (positions[key]['row'],
                                             positions[key]['column'], key)):
        values = dict(positions[widget_id])
        guard = 0
        while any(overlaps(values, other) for other in placed) and guard < 500:
            values['row'] += 1
            guard += 1
        placed.append(values)
        positions[widget_id] = values
    return positions


class DashboardBoard(models.Model):
    """A dashboard: a set of widgets, who owns it, and who may open it.

    Who may *open* a dashboard is decided by record rules
    (``security/dashboard_rules_v2.xml``), not by a method: the definition -
    widget models, domains, filters - is unreadable to anyone outside the
    audience, by RPC as much as on screen. Who may *change* one is decided by
    the same rules (owner and editors for designers, everything for dashboard
    administrators) and checked again in every structural method, so a refusal
    comes with a sentence rather than a bare access error.
    """

    _name = 'dashboard.board'
    _description = 'Dashboard'
    _order = 'sequence, name'

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    note = fields.Text(string='Description')
    icon = fields.Selection(
        ICON_SELECTION, string='Icon', default=DEFAULT_ICON, required=True,
        help="Shown beside this dashboard in the dashboard screen's menu.")

    widget_ids = fields.One2many(
        'dashboard.widget', 'board_id', string='Widgets', copy=True)
    widget_count = fields.Integer(compute='_compute_widget_count')
    # copy=False: copy_data() copies the *shared* filters itself. A plain
    # one2many copy would duplicate whatever the copier can see, and an
    # administrator can see everybody's personal filters.
    filter_ids = fields.One2many(
        'dashboard.filter', 'board_id', string='Filters', copy=False)
    filter_field_ids = fields.One2many(
        'dashboard.filter.field', 'board_id', string='Filterable Fields',
        copy=True,
        help="Fields readers may filter this dashboard on with Add condition, "
             "each mapped onto the models the widgets read.")

    period = fields.Selection(
        PERIOD_SELECTION, string='Default Period', default='all', required=True,
        help="Applied to every widget that has a date field, unless the widget "
             "pins its own period. Whoever opens the dashboard can change it.",
    )
    refresh_interval = fields.Selection(
        REFRESH_SELECTION, string='Refresh', default='0', required=True)
    date_from = fields.Date(
        string='From', help="For Between Two Dates: the first day included. "
                            "Empty means no lower bound.")
    date_to = fields.Date(
        string='To', help="For Between Two Dates: the last day included. "
                          "Empty means no upper bound.")
    layout_revision = fields.Integer(
        string='Layout Revision', default=1, readonly=True, copy=False,
        help="Goes up each time somebody saves the layout, so an editor who "
             "arranged an older copy is told before overwriting a newer one.")
    click_filters = fields.Boolean(
        string='Clicks Filter The Dashboard',
        help="Clicking a bar, a slice, a point or a pivot cell selects it and "
             "filters every other widget the selection fits (Ctrl or Cmd + click "
             "still opens the records or drills down). Off: a click opens the "
             "records, as before. Slicers filter either way.")
    layout_compact = fields.Boolean(
        string='Compact Blocks', default=True,
        help="Every widget moves to the top, then to the left, so no empty "
             "space is left before it. Off: widgets stay exactly where they "
             "were put, gaps included.")

    # --- Ownership and audience ------------------------------------------
    user_id = fields.Many2one(
        'res.users', string='Owner', required=True, index=True, copy=False,
        ondelete='restrict', default=lambda self: self.env.user,
        domain=[('share', '=', False)],
        help="Who is responsible for this dashboard. The owner, the editors "
             "and dashboard administrators may change it; only the owner and "
             "administrators may delete it.",
    )
    editor_ids = fields.Many2many(
        'res.users', 'dashboard_board_editor_rel', 'board_id', 'user_id',
        string='Editors', copy=False, domain=[('share', '=', False)],
        help="Designers who may change this dashboard besides its owner. "
             "Editors may archive it but not delete it.",
    )
    audience_user_ids = fields.Many2many(
        'res.users', 'dashboard_board_audience_user_rel', 'board_id', 'user_id',
        string='Shared With Users', domain=[('share', '=', False)],
        help="People who may open this dashboard, besides the groups below.",
    )
    # The domain is a string, so it filters what the picker offers and not
    # what is read: a dashboard's own menu group is never an audience.
    group_ids = fields.Many2many(
        'res.groups', string='Shared With Groups',
        domain="[('dashboard_menu_board_ids', '=', False)]",
        help="Members of these groups may open this dashboard. Leave both "
             "lists empty and every internal user of the company may.",
    )
    company_id = fields.Many2one(
        'res.company', string='Company', index=True,
        default=lambda self: self.env.company,
        help="Leave empty to show this dashboard in every company.",
    )
    audience_summary = fields.Char(
        string='Visible To', compute='_compute_audience_summary')
    owner_active = fields.Boolean(
        string='Owner Is Active', compute='_compute_owner_active',
        search='_search_owner_active',
        help="An archived owner leaves the dashboard working for its audience; "
             "only administrators can change it until it is handed over.")
    lapsed_editor_ids = fields.Many2many(
        'res.users', string='Editors Without The Role',
        compute='_compute_lapsed_editor_ids',
        help="Editors who no longer hold the Designer role. They stay listed "
             "but cannot change the dashboard until the role is given back.")
    menu_visibility_warning = fields.Char(
        compute='_compute_menu_visibility_warning',
        help="Who would see this dashboard's menu but cannot open it.")
    can_edit = fields.Boolean(compute='_compute_permissions')
    can_manage_sharing = fields.Boolean(compute='_compute_permissions')
    is_dashboard_admin = fields.Boolean(compute='_compute_permissions')

    # --- Where it appears -------------------------------------------------
    menu_name = fields.Char(string='Menu Name')
    parent_menu_id = fields.Many2one(
        'ir.ui.menu', string='Under Menu',
        domain="[('id', 'in', allowed_parent_menu_ids)]",
        default=lambda self: self.env.ref(ROOT_MENU, raise_if_not_found=False),
        help="Designers publish under Business Dashboards. Dashboard "
             "administrators may also choose the top menu of another app.",
    )
    allowed_parent_menu_ids = fields.Many2many(
        'ir.ui.menu', compute='_compute_allowed_parent_menu_ids')
    menu_sequence = fields.Integer(string='Order in Menu', default=10)
    menu_published = fields.Boolean(
        string='Shown In Menu', readonly=True, copy=False,
        help="Set with Show in menu, never as a side effect of creating, "
             "copying or importing a dashboard.")
    menu_outside_policy = fields.Boolean(
        string='Menu Outside Policy', compute='_compute_menu_outside_policy',
        search='_search_menu_outside_policy',
        help="The menu sits under a parent the current policy would not allow. "
             "It was created by an earlier version and is kept; only a "
             "dashboard administrator can move or remove it.")

    menu_id = fields.Many2one('ir.ui.menu', readonly=True, copy=False)
    action_id = fields.Many2one(
        'ir.actions.client', readonly=True, copy=False)
    # One hidden group per published dashboard, holding the people the menu
    # must reach that no group expresses (see _menu_members). It has no
    # privilege, so Odoo 19 keeps it off the user form's access rights (it is
    # listed under Extra Rights in developer mode only, like every technical
    # group), and it grants nothing but this menu.
    menu_group_id = fields.Many2one(
        'res.groups', string='Menu Visibility Group', readonly=True,
        copy=False, ondelete='set null',
        help="Kept up to date automatically. Without a company: the owner, "
             "the editors and the people it is shared with by name. With a "
             "company: everyone who may open the dashboard in that company.")

    _name_company_uniq = models.Constraint(
        'unique(name, company_id)',
        "A dashboard with this name already exists in this company.")

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        for board in self:
            if board.date_from and board.date_to and board.date_from > board.date_to:
                raise ValidationError(_(
                    "%(board)s: the first date is after the second.",
                    board=board.name))

    # ------------------------------------------------------------------
    # Computes
    # ------------------------------------------------------------------

    @api.depends('widget_ids')
    def _compute_widget_count(self):
        counts = dict(self.env['dashboard.widget']._read_group(
            [('board_id', 'in', self.ids)], ['board_id'], ['__count']))
        for board in self:
            board.widget_count = counts.get(board, 0)

    @api.depends('group_ids', 'audience_user_ids')
    def _compute_audience_summary(self):
        for board in self:
            if not board.group_ids and not board.audience_user_ids:
                board.audience_summary = _("Everyone in the company")
                continue
            parts = []
            if board.group_ids:
                parts.append(', '.join(board.group_ids.mapped('full_name')))
            people = len(board.audience_user_ids)
            if people:
                parts.append(_("%(count)s people", count=people) if people > 1
                             else board.audience_user_ids.name)
            board.audience_summary = _("Visible to: %(who)s",
                                       who=_(", plus ").join(parts))

    @api.depends('editor_ids')
    def _compute_lapsed_editor_ids(self):
        # Group membership of other users, read with sudo: it is shown only as
        # which editors are greyed out, to people who can open the dashboard.
        designer = self.env.ref(DESIGNER_GROUP).sudo()
        for board in self:
            board.lapsed_editor_ids = board.editor_ids.sudo().filtered(
                lambda user: designer not in user.all_group_ids).with_env(self.env)

    @api.depends('group_ids', 'audience_user_ids', 'company_id')
    def _compute_menu_visibility_warning(self):
        """The one case where the menu and the dashboard disagree.

        A published menu is shown to exactly the people who may open the
        dashboard (``_menu_groups``) - owner, editors and named people
        included. The exception is kept on purpose: a dashboard open to
        everyone in its company shows its menu to every internal user, as it
        always has, so users without access to that company see a menu entry
        that tells them the dashboard is not shared with them. Say so, with a
        count (other users' companies are read with sudo; only the number is
        shown), and only when such users exist.
        """
        Users = self.env['res.users'].sudo()
        for board in self:
            company = board.company_id.sudo()
            if not company or not board._is_open_to_everyone():
                board.menu_visibility_warning = False
                continue
            outside = Users.search_count([('share', '=', False),
                                          ('company_ids', 'not in', company.ids)])
            board.menu_visibility_warning = outside and _(
                "Everyone in %(company)s may open this dashboard, so its menu "
                "is shown to every internal user. Users without access to "
                "%(company)s (%(count)s) see the menu but cannot open the "
                "dashboard. Share it with groups or people to show the menu "
                "to exactly them.",
                company=company.name, count=outside) or False

    @api.depends('user_id.active')
    def _compute_owner_active(self):
        for board in self:
            board.owner_active = board.user_id.active

    def _search_owner_active(self, operator, value):
        if operator not in ('in', 'not in'):
            return NotImplemented
        archived = self.env['res.users'].with_context(active_test=False).search(
            [('active', '=', False)]).ids
        wanted = (True in value) == (operator == 'in')
        return [('user_id', 'not in' if wanted else 'in', archived)]

    @api.depends('user_id', 'editor_ids')
    @api.depends_context('uid')
    def _compute_permissions(self):
        admin = self._is_dashboard_admin()
        designer = self._is_designer()
        for board in self:
            board.is_dashboard_admin = admin
            if not board.id:
                # A dashboard being created belongs to whoever creates it.
                board.can_edit = designer
                board.can_manage_sharing = designer
                continue
            board.can_edit = board._user_may('write')
            board.can_manage_sharing = admin or (
                board.can_edit and board.user_id == self.env.user)

    @api.depends_context('uid')
    def _compute_allowed_parent_menu_ids(self):
        allowed = self._allowed_parent_menus()
        for board in self:
            board.allowed_parent_menu_ids = allowed

    @api.depends('menu_published', 'parent_menu_id')
    def _compute_menu_outside_policy(self):
        allowed = self._policy_parent_menus()
        for board in self:
            board.menu_outside_policy = bool(
                board.menu_published and board.parent_menu_id
                and board.parent_menu_id not in allowed)

    def _search_menu_outside_policy(self, operator, value):
        if operator not in ('in', 'not in'):
            return NotImplemented
        outside = ['&', '&', ('menu_published', '=', True),
                   ('parent_menu_id', '!=', False),
                   ('parent_menu_id', 'not in', self._policy_parent_menus().ids)]
        wanted = (True in value) == (operator == 'in')
        return outside if wanted else ['!'] + outside

    # ------------------------------------------------------------------
    # Roles
    # ------------------------------------------------------------------

    def _is_designer(self):
        return self.env.su or self.env.user._has_group(DESIGNER_GROUP)

    def _is_dashboard_admin(self):
        return self.env.su or self.env.user._has_group(ADMIN_GROUP)

    def _check_may_design(self):
        """The Designer role, which every structural act needs first.

        Creating a dashboard can end with a menu in everybody else's Odoo, which
        is not what an access rule on this module's own table expresses - so the
        role is checked here as well as by the access rules. The vendor product
        this replaces solved the same problem by granting every employee write
        access to ir.ui.menu; the answer is to check the role and then use
        sudo() for exactly the two records publication creates.
        """
        if not self._is_designer():
            raise AccessError(_(
                "Designing a dashboard needs the Dashboard Designer role."))

    def _user_may(self, operation):
        """Whether the access rights and record rules let the current user do
        ``operation`` - asked without raising, so nothing is logged and no
        cache is touched."""
        self.ensure_one()
        return self.has_access(operation)

    def _check_can_edit(self):
        """Admin, or a designer who owns or edits every board in ``self``.

        The record rules are the single source of truth - this asks them, and
        turns their refusal into a sentence. Every structural method calls it:
        saving the layout, changing a widget, publishing, exporting the
        definition, duplicating.
        """
        if self.env.su or not self:
            return
        self._check_may_design()
        for board in self:
            if not board._user_may('write'):
                raise AccessError(_(
                    "Only the owner of %(board)s, its editors and dashboard "
                    "administrators may change it.",
                    board=board._name_for_message()))

    def _check_can_delete(self):
        if self.env.su or not self:
            return
        self._check_may_design()
        for board in self:
            if not board._user_may('unlink'):
                raise AccessError(_(
                    "Only the owner of %(board)s and dashboard administrators "
                    "may delete it. Editors can archive it instead.",
                    board=board._name_for_message()))

    def _name_for_message(self):
        """The dashboard's name if the user may read it - a refusal must not
        tell somebody the name of a dashboard that is not shared with them."""
        self.ensure_one()
        return self.name if self._user_may('read') else _("this dashboard")

    def _check_can_manage_sharing(self):
        """Changing the owner or the editors: the owner or an administrator."""
        if self._is_dashboard_admin():
            return
        for board in self:
            if board.user_id != self.env.user:
                raise AccessError(_(
                    "Only the owner of %(board)s or a dashboard administrator "
                    "may change its owner or its editors.", board=board.name))

    @api.constrains('group_ids')
    def _check_audience_groups(self):
        """A dashboard's menu group is not an audience. It lists people the
        module keeps in sync; sharing a dashboard with it would make one
        dashboard's audience depend on another's."""
        menu_groups = self.env['dashboard.board'].sudo().with_context(
            active_test=False).search([('menu_group_id', '!=', False)]).menu_group_id
        for board in self:
            refused = board.group_ids & menu_groups
            if refused:
                raise ValidationError(_(
                    "%(groups)s only shows a dashboard's menu and cannot be "
                    "chosen to share a dashboard with.",
                    groups=', '.join(refused.mapped('name'))))

    @api.constrains('editor_ids')
    def _check_editors(self):
        for board in self:
            refused = board.editor_ids.filtered(
                lambda user: user.active and not user._has_group(DESIGNER_GROUP))
            if refused:
                raise ValidationError(_(
                    "Editors must hold the Dashboard Designer role: %(users)s.",
                    users=', '.join(refused.mapped('name'))))

    def _check_owner_is_designer(self, user):
        if not user._has_group(DESIGNER_GROUP):
            raise ValidationError(_(
                "%(user)s cannot own a dashboard: the owner must hold the "
                "Dashboard Designer role.", user=user.name))

    # ------------------------------------------------------------------
    # The menu and the action
    # ------------------------------------------------------------------

    def _policy_parent_menus(self):
        """Every parent the policy allows to an administrator.

        The app's own root, plus the top menu of every application: a menu
        with no parent that has a child or an action. Not any menu - a
        dashboard under Settings > Technical is a dashboard nobody finds and a
        menu tree somebody has to repair.
        """
        root = self.env.ref(ROOT_MENU, raise_if_not_found=False)
        tops = self.env['ir.ui.menu'].sudo().search([('parent_id', '=', False)])
        tops = tops.filtered(lambda menu: menu.child_id or menu.action)
        return (root.sudo() if root else tops.browse()) | tops

    def _allowed_parent_menus(self):
        """The parents the *current user* may publish under."""
        if self._is_dashboard_admin():
            return self._policy_parent_menus().with_env(self.env)
        root = self.env.ref(ROOT_MENU, raise_if_not_found=False)
        return root or self.env['ir.ui.menu']

    def _check_parent_menu(self, menu):
        if menu and menu not in self._allowed_parent_menus().sudo():
            if self._is_dashboard_admin():
                raise AccessError(_(
                    "A dashboard can be published under Business Dashboards or "
                    "under the top menu of an application, not under "
                    "%(menu)s.", menu=menu.sudo().complete_name))
            raise AccessError(_(
                "Designers publish dashboards under Business Dashboards only. "
                "A dashboard administrator can place one under another app."))

    def _is_open_to_everyone(self):
        """Both Shared With lists empty: every internal user of the company."""
        self.ensure_one()
        return not self.group_ids and not self.audience_user_ids

    def _menu_members(self):
        """The people this dashboard's menu group holds.

        The menu is shown to exactly the people who may open the dashboard -
        the read rule of ``security/dashboard_rules_v2.xml`` plus dashboard
        administrators, within the company rule - and not to anybody else:

        * Without a company, the menu carries the audience groups and the
          Dashboard Administrator group themselves (``_menu_groups``), and
          this group adds whom no group reaches: the owner, the editors and
          the people it is shared with by name.
        * With a company, a group's members may include users who cannot
          open the dashboard because they have no access to that company, so
          the menu carries this group alone and it lists everyone who may
          open the dashboard there: the people above, the members of the
          audience groups and the dashboard administrators.

        Active internal users only. An editor who lost the Designer role can
        still open the dashboard (the read rule names editors), so keeps the
        menu; an archived or portal user cannot, so does not. Read with sudo:
        group membership and companies of other users decide who sees a menu,
        and nothing of them is shown.
        """
        self.ensure_one()
        board = self.sudo()
        people = board.user_id | board.editor_ids | board.audience_user_ids
        who = Domain('id', 'in', people.ids)
        if board.company_id and not board._is_open_to_everyone():
            groups = board.group_ids | self.env.ref(ADMIN_GROUP).sudo()
            who |= Domain('all_group_ids', 'in', groups.ids)
        domain = Domain('share', '=', False) & who
        if board.company_id:
            domain &= Domain('company_ids', 'in', board.company_id.ids)
        return self.env['res.users'].sudo().with_context(
            active_test=True).search(domain, order='id')

    def _menu_groups(self):
        """Who sees the menu: exactly who may open the dashboard.

        Everyone in the company (both Shared With lists empty): every internal
        user, as before - see ``_compute_menu_visibility_warning`` for the one
        gap that leaves. Otherwise the dashboard's own menu group, plus, for a
        dashboard of no particular company, its audience groups and the
        Dashboard Administrator group (see ``_menu_members``).
        """
        self.ensure_one()
        if self._is_open_to_everyone():
            return self.env.ref('base.group_user')
        groups = self.sudo().menu_group_id
        if not self.company_id:
            groups |= self.sudo().group_ids | self.env.ref(ADMIN_GROUP).sudo()
        return groups

    def _sync_menu_group(self):
        """Create or refresh each dashboard's hidden menu group.

        Written with sudo: designers may not create groups, and the members
        are decided here, not by the caller. The group has no privilege (Odoo
        19 shows privilege-less groups on the user form only in developer
        mode, under Extra Rights), implies nothing, has no access rights and
        no record rules: it grants this one menu and nothing else. Writes only
        when something changed, and then clears the registry caches, because
        ``ir.ui.menu.load_menus`` and ``res.users._get_group_ids`` are cached
        per user and a change of membership made from the group's side
        invalidates neither.
        """
        Groups = self.env['res.groups'].sudo().with_context(
            active_test=False, **{MENU_SYNC_CONTEXT: True})
        changed = False
        for board in self.sudo().with_context(**{MENU_SYNC_CONTEXT: True}):
            members = board._menu_members()
            values = {
                'name': _("Dashboard menu #%(id)s: %(board)s",
                          id=board.id, board=board.name),
                'comment': _(
                    "Kept up to date by Business Dashboards: who sees the menu "
                    "of the dashboard %(board)s. It grants nothing else. Do "
                    "not edit it or use it elsewhere; it is rewritten on every "
                    "change of the dashboard's sharing.", board=board.name),
            }
            group = Groups.browse(board.menu_group_id.id)
            if not group:
                group = Groups.create(dict(
                    values, user_ids=[Command.set(members.ids)]))
                board.menu_group_id = group
                changed = True
                continue
            if set(group.user_ids.ids) != set(members.ids):
                group.write({'user_ids': [Command.set(members.ids)]})
                changed = True
            if group.name != values['name'] or group.comment != values['comment']:
                group.write(values)
        if changed:
            self.env.registry.clear_cache()

    def _sync_menu(self):
        """Create or update this dashboard's client action, menu item and
        menu group.

        All three are created with sudo(), from methods whose callers have
        already checked that the user may change this dashboard and that the
        parent is one the policy allows - or from the re-sync that follows a
        change of users and groups (``_sync_published_menus``). Only published
        dashboards have any of them. Nothing is written that is already right:
        every menu write clears the registry caches of every worker.
        """
        root = self.env.ref(ROOT_MENU, raise_if_not_found=False)
        published = self.filtered('menu_published')
        published._sync_menu_group()
        for board in published.sudo().with_context(
                active_test=False, **{MENU_SYNC_CONTEXT: True}):
            groups = board._menu_groups()
            action_values = {
                'name': board.name,
                'tag': CLIENT_TAG,
                'params': {'board_id': board.id},
            }
            action = board.action_id
            if not action:
                board.action_id = self.env['ir.actions.client'].sudo().create(
                    action_values)
            elif action.name != action_values['name'] or action.tag != CLIENT_TAG \
                    or action.params != action_values['params']:
                action.write(action_values)

            menu_values = {
                'name': board.menu_name or board.name,
                'parent_id': (board.parent_menu_id or root).id or False,
                'sequence': board.menu_sequence,
                # A reference field is stored as "model,id" and must be given
                # that; handing it the record stores the recordset's repr and
                # breaks the menu tree for every user in the database.
                'action': 'ir.actions.client,%s' % board.action_id.id,
                'group_ids': [Command.set(groups.ids)],
                'active': board.active,
            }
            menu = board.menu_id
            if not menu:
                board.menu_id = self.env['ir.ui.menu'].sudo().create(menu_values)
                continue
            current = {
                'name': menu.name,
                'parent_id': menu.parent_id.id or False,
                'sequence': menu.sequence,
                'action': menu.action and '%s,%s' % (menu.action._name, menu.action.id),
                'active': menu.active,
            }
            update = {key: value for key, value in menu_values.items()
                      if key != 'group_ids' and current[key] != value}
            if set(menu.group_ids.ids) != set(groups.ids):
                update['group_ids'] = menu_values['group_ids']
            if update:
                menu.write(update)

    @api.model
    def _sync_published_menus(self):
        """Bring every published dashboard's menu up to date.

        Called when users or groups change (``models/res_users.py``), on every
        install and update of the module (``data/dashboard_menu_sync.xml``),
        and by the 1.0.0 -> 1.1.0 migration, so a database whose menus were
        published by earlier code gets the same menus as a fresh one.
        Returns the number of published dashboards.
        """
        if self.env.context.get(MENU_SYNC_CONTEXT):
            return 0
        boards = self.sudo().with_context(active_test=False).search(
            [('menu_published', '=', True)])
        boards._sync_menu()
        return len(boards)

    def _drop_menu(self):
        """Remove what publishing built: menu, client action, menu group."""
        for board in self.sudo().with_context(**{MENU_SYNC_CONTEXT: True}):
            board.menu_id.unlink()
            board.action_id.unlink()
            if board.menu_group_id:
                board.menu_group_id.unlink()
                self.env.registry.clear_cache()

    def _unpublish(self):
        if not self:
            return
        self._drop_menu()
        self.sudo().write({'menu_published': False})

    def action_publish_menu(self):
        """Show this dashboard in the menu - an explicit act, never a side effect.

        Checked, in order: the user may change the dashboard; a menu the policy
        no longer allows is left to administrators; the parent is one the user
        may publish under. Any audience can have a menu: it is shown to exactly
        the people who may open the dashboard (``_menu_groups``).
        """
        for board in self:
            board._check_can_edit()
            if board.menu_outside_policy and not self._is_dashboard_admin():
                raise AccessError(_(
                    "This dashboard's menu sits where the current policy would "
                    "not put it. Only a dashboard administrator can change it."))
            parent = board.parent_menu_id or self.env.ref(ROOT_MENU)
            board._check_parent_menu(parent)
            # The write below triggers _sync_menu (see write()).
            board.sudo().write({'menu_published': True,
                                'parent_menu_id': parent.id})
        return {'type': 'ir.actions.client', 'tag': 'reload'}

    def action_unpublish_menu(self):
        for board in self:
            board._check_can_edit()
            if board.menu_outside_policy and not self._is_dashboard_admin():
                raise AccessError(_(
                    "This dashboard's menu sits where the current policy would "
                    "not put it. Only a dashboard administrator can change it."))
        self._unpublish()
        return {'type': 'ir.actions.client', 'tag': 'reload'}

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    @api.model_create_multi
    def create(self, vals_list):
        self._check_may_design()
        admin = self._is_dashboard_admin()
        for vals in vals_list:
            # Never published on creation, whatever the caller sends.
            for key in MENU_STATE_FIELDS:
                vals.pop(key, None)
            if vals.get('parent_menu_id') and not self.env.su:
                self._check_parent_menu(
                    self.env['ir.ui.menu'].browse(vals['parent_menu_id']))
            if not admin:
                # A designer creates dashboards for themselves.
                vals['user_id'] = self.env.uid
            elif vals.get('user_id') and not self.env.su:
                self._check_owner_is_designer(
                    self.env['res.users'].browse(vals['user_id']))
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su:
            if MENU_STATE_FIELDS & set(vals):
                raise AccessError(_(
                    "Use Show in menu and Remove from menu to publish a "
                    "dashboard."))
            self._check_can_edit()
            if {'user_id', 'editor_ids'} & set(vals):
                self._check_can_manage_sharing()
            if vals.get('parent_menu_id'):
                parent = self.env['ir.ui.menu'].browse(vals['parent_menu_id'])
                if self.filtered(lambda board: board.parent_menu_id != parent):
                    self._check_parent_menu(parent)
            if 'parent_menu_id' in vals and not self._is_dashboard_admin() \
                    and self.filtered('menu_outside_policy'):
                raise AccessError(_(
                    "This dashboard's menu sits where the current policy would "
                    "not put it. Only a dashboard administrator can change it."))

        if vals.get('user_id'):
            new_owner = self.env['res.users'].browse(vals['user_id'])
            if not self.env.su:
                self._check_owner_is_designer(new_owner)
            # A transfer keeps the previous owner on as an editor, so handing a
            # dashboard over does not lock its author out of it.
            result = True
            for board in self:
                board_vals = dict(vals)
                previous = board.user_id
                if previous and previous != new_owner \
                        and previous._has_group(DESIGNER_GROUP):
                    commands = list(board_vals.get('editor_ids') or [])
                    if 'editor_ids' not in vals:
                        commands.append(Command.link(previous.id))
                    board_vals['editor_ids'] = commands
                result = super(DashboardBoard, board).write(board_vals) and result
        else:
            result = super().write(vals)

        if MENU_SYNC_FIELDS & set(vals):
            # Any audience can have a menu now; its groups and members follow.
            self.filtered('menu_published')._sync_menu()
        return result

    def unlink(self):
        self._check_can_delete()
        self._drop_menu()
        return super().unlink()

    def copy(self, default=None):
        self._check_can_edit()
        copies = super().copy(default=default)
        for board, new in zip(self, copies):
            new._copy_condition_filters(board)
        return copies

    def _copy_condition_filters(self, source):
        """The source's shared filters built on its filterable fields, on this
        copy, pointing at the copy's own filterable fields.

        They cannot go through copy_data: their conditions name the source's
        filterable fields by id, which the copy only has once it exists. Made
        with sudo, after the copier was checked as able to change the source
        (``copy``) and owns the copy; the conditions are the source's own.
        """
        self.ensure_one()
        def ordered(board):
            return board.sudo().filter_field_ids.sorted(lambda r: (r.sequence, r.id))
        mapping = dict(zip(ordered(source).ids, ordered(self).ids))
        Filter = self.env['dashboard.filter']
        for record in source.sudo().filter_ids:
            if record.user_id or not record.conditions:
                continue
            conditions = record._stored_conditions()
            if not conditions or not Filter._uses_exposed_fields(conditions):
                continue
            if any(condition['field_ref'] not in mapping for condition in conditions):
                continue
            values = record.copy_data()[0]
            values.update(board_id=self.id, conditions=json.dumps([
                dict(condition, field_ref=mapping[condition['field_ref']])
                for condition in conditions]))
            Filter.sudo().create(values)

    def copy_data(self, default=None):
        vals_list = super().copy_data(default=default)
        allowed = self._allowed_parent_menus()
        root = self.env.ref(ROOT_MENU, raise_if_not_found=False)
        for board, values in zip(self, vals_list):
            if 'name' not in (default or {}):
                values['name'] = _("%s (copy)", board.name)
            # A copy is never published, and its future menu goes where the
            # copier may put one - not under a parent grandfathered from 1.0.0.
            if 'parent_menu_id' not in (default or {}) and root \
                    and board.parent_menu_id and board.parent_menu_id not in allowed:
                values['parent_menu_id'] = root.id
            # Shared filters only. Personal filters belong to their owners and
            # stay on the dashboard they were saved on.
            if 'filter_ids' not in (default or {}):
                values['filter_ids'] = [
                    Command.create(record.copy_data()[0])
                    for record in board.filter_ids
                    if not record.user_id and not record._refers_to_fields()]
        return vals_list

    # ------------------------------------------------------------------
    # What the browser asks for
    # ------------------------------------------------------------------

    def _readable(self):
        """This dashboard, if the caller may open it.

        The record rules decide; this turns their refusal into a sentence. It
        keeps its 1.0.0 name and return value because the wallboard module
        calls it.
        """
        self.ensure_one()
        try:
            self.check_access('read')
        except AccessError:
            raise AccessError(_("This dashboard is not shared with you.")) from None
        return self

    @api.model
    def _open(self, board_id):
        """The dashboard ``board_id`` if it still exists and the caller may
        open it, else a refusal in words."""
        if isinstance(board_id, bool) or not isinstance(board_id, int):
            raise UserError(_("That is not a dashboard."))
        board = self.browse(board_id)
        if not board.exists():
            raise UserError(_(
                "This dashboard no longer exists. It may have been deleted - "
                "choose another one from the list of dashboards."))
        return board._readable()

    def _resolve_range(self, date_from=None, date_to=None):
        """The "Between Two Dates" in force, as two ISO strings (or False).

        ``None`` for a bound means the reader did not choose one: the
        dashboard's own date is used. An empty string or False means the
        reader cleared it: that side is open. Anything else must be a date.
        """
        self.ensure_one()

        def parse(value, stored):
            if value is None:
                return stored or False
            if value in ('', False):
                return False
            if not isinstance(value, str) or len(value) != 10:
                raise UserError(self.env._("%(value)s is not a date.",
                                           value=str(value)[:20]))
            try:
                return fields.Date.to_date(value)
            except ValueError:
                raise UserError(self.env._("%(value)s is not a date.",
                                           value=value)) from None

        start = parse(date_from, self.date_from)
        end = parse(date_to, self.date_to)
        if start and end and start > end:
            raise UserError(_("The first date is after the second."))
        return (fields.Date.to_string(start) if start else False,
                fields.Date.to_string(end) if end else False)

    @api.model
    def load_board(self, board_id, period=None, filter_ids=None, *,
                   date_from=None, date_to=None, conditions=None, drills=None,
                   selections=None):
        """Everything the dashboard screen needs, in one call.

        ``date_from`` and ``date_to`` are the reader's own "Between Two Dates"
        (ISO dates; None keeps the dashboard's, an empty string leaves that
        side open). They apply when the period is ``custom``.

        ``filter_ids`` None means the reader has not chosen: the filters that
        are on by default apply. ``conditions`` are the reader's ad-hoc
        conditions on the filterable fields (``{field_ref, operator,
        value}``), checked here and again for every widget; one whose field
        the designer has since removed is skipped and counted. ``drills`` maps
        a widget id to its drill-down path.
        """
        board = self._open(board_id)
        period = period or board.period
        dates = board._resolve_range(date_from, date_to)
        widgets = board.widget_ids.filtered(lambda w: w.active)
        can_edit = board.can_edit
        count = len(board.widget_ids)
        visible = board._visible_filters()
        active = board._active_filter_ids(filter_ids, visible)
        normalised, skipped = board._clean_conditions(conditions)
        Filter = self.env['dashboard.filter']
        return {
            'id': board.id,
            'name': board.name,
            'note': board.note or '',
            'icon': board.icon or DEFAULT_ICON,
            'period': period,
            'periods': [{'key': key, 'label': str(label)}
                        for key, label in self._fields['period']
                        ._description_selection(self.env)],
            'date_from': dates[0],
            'date_to': dates[1],
            'refresh_interval': int(board.refresh_interval),
            # 1.0.0 drew the designer controls from can_design; it now means
            # "may change *this* dashboard", which is what the controls need.
            'can_design': can_edit,
            'can_edit': can_edit,
            'can_delete': board._user_may('unlink') and self._is_designer(),
            'is_designer': self._is_designer(),
            'layout_revision': board.layout_revision,
            'layout_compact': board.layout_compact,
            'click_filters': board.click_filters,
            'widget_count': count,
            'widget_warning': WIDGET_WARNING,
            'widget_limit': WIDGET_LIMIT,
            'too_many_widgets': count > WIDGET_WARNING,
            'filters': [{
                'id': record.id,
                'name': record.name,
                'model': record.model_name,
                'personal': bool(record.user_id),
                'group': (record.filter_group or False) if not record.user_id
                else False,
                'default_active': record.default_active,
                'broken': record._broken(),
            } for record in visible],
            'active_filter_ids': active,
            'filter_fields': [entry for entry in (
                record._reader_entry() for record in board.filter_field_ids)
                if entry],
            'conditions': [dict(condition,
                                label=Filter._condition_label(board, condition))
                           for condition in normalised],
            'skipped_conditions': skipped,
            'can_share_filters': can_edit,
            'widgets': widgets.with_context(
                dashboard_designer_range=dates, dashboard_designer_conditions=normalised,
                dashboard_designer_selections=board._clean_selections(selections))._render(
                period=period, filter_ids=active, drills=self._clean_drills(drills)),
        }

    def _active_filter_ids(self, filter_ids, visible):
        """The filters in force: the reader's choice among those they can see
        on this dashboard, or - when they have not chosen - those on by
        default."""
        self.ensure_one()
        if filter_ids is None:
            return visible.filtered(
                lambda record: record.default_active and not record._broken()).ids
        if not isinstance(filter_ids, (list, tuple)):
            raise UserError(_("The filters must be a list."))
        return [value for value in filter_ids
                if isinstance(value, int) and not isinstance(value, bool)
                and value in visible.ids]

    def _clean_selections(self, selections):
        """The reader's selections (cross-filtering), in shape: at most twenty,
        each on a widget of this dashboard, its keys plain values. Whether each
        key fits its widget's field is checked by the widget itself, as the
        reader, when it builds the condition."""
        self.ensure_one()
        return self.env['dashboard.widget']._clean_selections(self, selections)

    def _clean_conditions(self, conditions):
        """``(conditions, skipped)``: the reader's ad-hoc conditions, checked
        and coerced against this dashboard's filterable fields, and how many
        were left out because their field is no longer offered (remembered by
        a browser from before the designer removed it). Anything malformed is
        refused."""
        self.ensure_one()
        if not conditions:
            return [], 0
        if not isinstance(conditions, list):
            raise UserError(_("The conditions must be a list."))
        fields_here = self.sudo().filter_field_ids
        offered = {record.id for record in fields_here if record._primary()}
        kept, skipped = [], 0
        for condition in conditions:
            ref = condition.get('field_ref') if isinstance(condition, dict) else None
            if isinstance(ref, int) and not isinstance(ref, bool) \
                    and ref not in offered:
                other = self.env['dashboard.filter.field'].sudo().browse(ref).exists()
                if other and other.board_id != self:
                    # Another dashboard's field: refused, not skipped.
                    raise UserError(_("That field is not offered as a filter on "
                                      "this dashboard."))
                skipped += 1
                continue
            kept.append(condition)
        return self.env['dashboard.filter']._normalise_conditions(self, kept), skipped

    @api.model
    def _clean_drills(self, drills):
        """``{widget id: path}`` from what the browser sent; the paths
        themselves are checked by each widget."""
        if not isinstance(drills, dict):
            return {}
        return {int(key): path for key, path in drills.items()
                if str(key).isdigit() and isinstance(path, list)}

    @api.model
    def load_widgets(self, board_id, widget_ids, period=None, filter_ids=None,
                     *, date_from=None, date_to=None, pages=None,
                     conditions=None, drills=None, selections=None):
        """Some of a dashboard's widgets, re-read in one call - the ones whose
        refresh is due. Widgets of other dashboards are ignored. A refresh
        keeps each card's drill-down path (``drills``)."""
        board = self._open(board_id)
        period = period or board.period
        wanted = {value for value in widget_ids or []
                  if isinstance(value, int) and not isinstance(value, bool)}
        widgets = board.widget_ids.filtered(
            lambda w: w.active and w.id in wanted)
        clean_pages = {}
        for key, value in (pages or {}).items():
            if str(key).isdigit() and isinstance(value, int) \
                    and not isinstance(value, bool) and value >= 0:
                clean_pages[int(key)] = value
        dates = board._resolve_range(date_from, date_to)
        active = board._active_filter_ids(filter_ids, board._visible_filters())
        normalised = board._clean_conditions(conditions)[0]
        return widgets.with_context(
            dashboard_designer_range=dates, dashboard_designer_conditions=normalised,
            dashboard_designer_selections=board._clean_selections(selections))._render(
            period=period, filter_ids=active, pages=clean_pages,
            drills=self._clean_drills(drills))

    @api.model
    def switcher_entries(self):
        """Every dashboard the caller may open, for the header's switcher.

        An ORM search as the user, so the record rules decide; archived
        dashboards are left out. Each entry says why it is listed: the
        caller's own (owner or editor), shared with them (by name or group),
        open to everyone in the company, or - for dashboard administrators -
        another team's.
        """
        user = self.env.user
        groups = user.all_group_ids
        entries = []
        for board in self.search([]):
            if board.user_id == user or user in board.editor_ids:
                section = 'mine'
            elif user in board.audience_user_ids or (board.group_ids & groups):
                section = 'shared'
            elif not board.audience_user_ids and not board.group_ids:
                section = 'everyone'
            else:
                section = 'other'
            entries.append({'id': board.id, 'name': board.name,
                            'section': section})
        return entries

    @api.model
    def resolve_home(self, preferred_id=None):
        """Which dashboard "My Dashboards" opens: the one used last, when the
        caller may still open it, else the first they may open."""
        board = self.browse()
        if isinstance(preferred_id, int) and not isinstance(preferred_id, bool):
            board = self.search([('id', '=', preferred_id)], limit=1)
        if not board:
            board = self.search([], limit=1)
        return {'board_id': board.id or False,
                'can_design': self._is_designer()}

    @api.model
    def load_side_menu(self):
        """What the dashboard screen's own menu needs beyond Odoo's menus.

        The menu shows the current app's menus, as the top bar would; this
        adds each dashboard's icon to its menu entry, and lists the published
        dashboards filed under another app so none goes missing. Only
        published ones: an unpublished dashboard has no menu anywhere, and is
        reached from the dashboard switcher instead.

        A search as the caller: the record rules decide what they may open,
        exactly as for the dashboard itself.
        """
        boards = self.search([('menu_published', '=', True),
                              ('action_id', '!=', False)])
        return {
            'boards': [{
                'id': board.id,
                'name': board.menu_name or board.name,
                'icon': board.icon or DEFAULT_ICON,
                'action_id': board.action_id.id,
            } for board in boards.sorted(
                lambda b: (b.menu_sequence, b.sequence, b.id))],
            'can_design': self._is_designer(),
        }

    @api.model
    def existing_board_ids(self, ids):
        """Which of ``ids`` are dashboards that still exist.

        The dashboard screen keeps per-dashboard appearance settings in the
        browser, keyed by id, and drops the ones whose dashboard has been
        deleted. Existence only: nothing about a dashboard is returned, and a
        dashboard the caller may not open still counts as existing, so its
        settings survive until it is really gone (it may be shared again).
        """
        if not isinstance(ids, (list, tuple)):
            return []
        clean = [i for i in ids[:1000]
                 if isinstance(i, int) and not isinstance(i, bool) and i > 0]
        return self.sudo().with_context(active_test=False).browse(clean).exists().ids

    def _visible_filters(self):
        """The filters this reader sees on the bar: the shared ones and their
        own, less any about a model that is no longer installed."""
        self.ensure_one()
        # A search as the reader, not the one2many: its cached value may have
        # been read by somebody else in the same transaction.
        records = self.env['dashboard.filter'].search([('board_id', '=', self.id)])
        return records.filtered(
            lambda f: (not f.user_id or f.user_id == self.env.user)
            and (not f.model_name or f.model_name in self.env))

    @api.model
    def load_widget(self, widget_id, period=None, filter_ids=None, *,
                    date_from=None, date_to=None, page=0, conditions=None,
                    drill=None, selections=None):
        """One widget, refreshed on its own - another page of a list, or
        another drill-down level of a chart (``drill``, the path clicked)."""
        widget = self.env['dashboard.widget'].browse(widget_id)
        if not widget.exists():
            raise UserError(_("That widget no longer exists."))
        board = widget.board_id._readable()
        if isinstance(page, bool) or not isinstance(page, int) or page < 0:
            page = 0
        dates = board._resolve_range(date_from, date_to)
        active = board._active_filter_ids(filter_ids, board._visible_filters())
        normalised = board._clean_conditions(conditions)[0]
        return widget.with_context(
            dashboard_designer_range=dates, dashboard_designer_conditions=normalised,
            dashboard_designer_selections=board._clean_selections(selections))._render(
            period=period or board.period, filter_ids=active,
            pages={widget.id: page},
            drills={widget.id: drill} if isinstance(drill, list) else None)[0]

    @api.model
    def save_layout(self, board_id, layout, revision=None, force=False, layout_compact=None):
        """Store where the widgets were dragged to.

        A design act: the owner, an editor or an administrator. Moving a tile
        changes what everybody else sees.

        ``revision`` is the layout revision the browser loaded. When somebody
        else has saved since, nothing is written and the answer says so
        (``stale``), so the browser can offer to reload or to overwrite;
        overwriting sends ``force=True``, which needs the same right as any
        save. Without ``revision`` (1.0.0 callers) the layout is saved as
        before.

        Every widget is stored at exactly the cell it was given: gaps stay,
        nothing floats up. The only change made here is the safety net for a
        layout that overlaps (``compact()``: an overlapping widget goes down
        just far enough) - the browser never sends one, but a client is not a
        guarantee. ``layout_compact`` (1.1.4) stores the dashboard's "Compact
        blocks" option; None leaves it as it is.
        """
        board = self.browse(board_id)
        board._check_can_edit()
        if not isinstance(layout, (list, tuple)):
            raise UserError(_("The layout must be a list of widget positions."))
        if revision is not None and not force:
            if isinstance(revision, bool) or not isinstance(revision, int):
                raise UserError(_("The layout revision must be a number."))
            if revision != board.layout_revision:
                return {'saved': False, 'stale': True,
                        'revision': board.layout_revision}

        widgets = {w.id: w for w in board.widget_ids}
        wanted = {}
        for entry in layout:
            if not isinstance(entry, dict):
                continue
            widget = widgets.get(entry.get('id'))
            if not widget:
                continue
            column = min(11, max(0, int(entry.get('column', 0))))
            width = min(GRID_COLUMNS - column, max(1, int(entry.get('width', 4))))
            wanted[widget.id] = {
                'column': column,
                'row': max(0, int(entry.get('row', 0))),
                'width': width,
                'height': max(1, int(entry.get('height', 4))),
            }

        # Widgets the browser did not mention keep where they are, and take part
        # in the collision check like everything else.
        for widget in board.widget_ids:
            wanted.setdefault(widget.id, {
                'column': widget.column, 'row': widget.row,
                'width': widget.width, 'height': widget.height,
            })

        for widget_id, values in compact(wanted).items():
            widgets[widget_id].sudo().write(values)
        # Through the ORM as the caller, who may change this dashboard: the
        # row lock makes two simultaneous saves count twice, never once.
        values = {'layout_revision': board.layout_revision + 1}
        if layout_compact is not None:
            values['layout_compact'] = bool(layout_compact)
        board.write(values)
        return {'saved': True, 'stale': False,
                'revision': board.layout_revision}

    def action_open(self):
        """Open the dashboard screen. Creates nothing: the client action is
        built here, so opening a dashboard never publishes it."""
        self.ensure_one()
        self._readable()
        return {
            'type': 'ir.actions.client',
            'tag': CLIENT_TAG,
            'name': self.name,
            'params': {'board_id': self.id},
            'target': 'current',
        }

    # ------------------------------------------------------------------
    # Export
    # ------------------------------------------------------------------

    def export_definition(self):
        """This dashboard as a plain dictionary (schema version 2).

        Ids are deliberately absent and models are named rather than numbered,
        so a definition exported from one database can be read by another.
        Nothing about who owns it, who may open it, which company it belongs to
        or where its menu is goes into the file: those are decisions for the
        database it lands in.
        """
        self.ensure_one()
        self._check_can_edit()
        return {
            'version': EXPORT_VERSION,
            'name': self.name,
            'note': self.note or '',
            'icon': self.icon or DEFAULT_ICON,
            'period': self.period,
            'date_from': fields.Date.to_string(self.date_from) or '',
            'date_to': fields.Date.to_string(self.date_to) or '',
            'refresh_interval': self.refresh_interval,
            'layout_compact': self.layout_compact,
            'widgets': [widget._export_definition()
                        for widget in self.widget_ids],
            'filter_fields': [{
                'name': record.name,
                'sequence': record.sequence,
                'mappings': [{'model': mapping.model_name,
                              'field': mapping.field_id.name}
                             for mapping in record._mappings()],
            } for record in self.filter_field_ids],
            'filters': [record._export_definition()
                        for record in self.filter_ids if not record.user_id],
        }

    def action_export_definitions(self):
        """Download the selected dashboards' definitions as one file.

        For the owner, editors and administrators of every one of them: the
        route checks again, as the user, when the browser fetches it.
        """
        if not self:
            raise UserError(_("Select the dashboards to export."))
        self._check_can_edit()
        return {
            'type': 'ir.actions.act_url',
            'url': '/kx_dashboard_designer/export/dashboard?board_ids=%s'
                   % ','.join(str(board_id) for board_id in self.ids),
            'target': 'download',
        }

    def export_definitions(self):
        """One file for one or several dashboards."""
        return {
            'version': EXPORT_VERSION,
            'dashboards': [board.export_definition() for board in self],
        }

    # ------------------------------------------------------------------
    # Import
    # ------------------------------------------------------------------

    @api.model
    def _parse_definitions(self, payload):
        """The dashboards in ``payload``, or a refusal of the whole file.

        Accepts the text of a file, its bytes, or an already-parsed dictionary;
        the 1.0.0 single-dashboard shape and the 1.1.0 list shape. Everything
        refused here is refused before anything is created.
        """
        if isinstance(payload, bytes):
            raw = payload
        elif isinstance(payload, str):
            raw = payload.encode('utf-8')
        else:
            raw = json.dumps(payload, default=str).encode('utf-8')
        if len(raw) > IMPORT_MAX_BYTES:
            raise UserError(_(
                "That file is %(size)s MB. Dashboard files are limited to 5 MB.",
                size=round(len(raw) / 1024 / 1024, 1)))
        if isinstance(payload, (bytes, str)):
            try:
                data = json.loads(raw.decode('utf-8'))
            except (ValueError, UnicodeDecodeError) as error:
                raise UserError(_(
                    "That file is not a dashboard definition.\n\n%(error)s",
                    error=error)) from error
        else:
            data = payload
        if not isinstance(data, dict):
            raise UserError(_("That file is not a dashboard definition."))

        version = data.get('version')
        if isinstance(version, bool) or not isinstance(version, int):
            raise UserError(_("That file is not a dashboard definition: it "
                              "does not say which version wrote it."))
        if version > max(IMPORT_VERSIONS):
            raise UserError(_(
                "That file was made by a newer version of the dashboard "
                "designer (schema %(version)s). Update this database first.",
                version=version))
        if version not in IMPORT_VERSIONS:
            raise UserError(_("That file is not a dashboard definition."))

        if isinstance(data.get('dashboards'), list):
            entries = data['dashboards']
        elif isinstance(data.get('widgets'), list):
            entries = [data]
        else:
            raise UserError(_("That file is not a dashboard definition."))
        if not entries:
            raise UserError(_("That file contains no dashboard."))
        if len(entries) > IMPORT_MAX_DASHBOARDS:
            raise UserError(_(
                "That file holds %(count)s dashboards. Import at most "
                "%(max)s at a time.", count=len(entries),
                max=IMPORT_MAX_DASHBOARDS))
        for entry in entries:
            if not isinstance(entry, dict) or not isinstance(
                    entry.get('widgets'), list):
                raise UserError(_("That file is not a dashboard definition."))
            if len(entry['widgets']) > WIDGET_LIMIT:
                raise UserError(_(
                    "%(name)s has %(count)s widgets. A dashboard holds at most "
                    "%(max)s.", name=str(entry.get('name') or '?'),
                    count=len(entry['widgets']), max=WIDGET_LIMIT))
        return entries

    @api.model
    def import_definitions(self, payload, dry_run=False):
        """Create the dashboards in ``payload``, all of them or none.

        One widget that cannot be built (a model this database lacks, a value
        outside its list, a model the policy refuses) is skipped and named in
        the report; the rest go ahead. Anything that goes wrong with a
        dashboard itself rolls the whole file back. With ``dry_run`` nothing is
        kept: the report is the preview.

        The importer owns what is created. The file says nothing about who may
        open the dashboards, so until they are shared they are visible to the
        importer alone. No menu is created.
        """
        self._check_may_design()
        entries = self._parse_definitions(payload)
        report = {'dashboards': [], 'skipped': [], 'warnings': [],
                  'board_ids': [], 'dry_run': bool(dry_run)}
        savepoint = self.env.cr.savepoint()
        try:
            for entry in entries:
                board, widget_count, filter_count = self._import_one(entry, report)
                report['dashboards'].append({
                    'name': board.name, 'widgets': widget_count,
                    'filters': filter_count,
                    'board_id': False if dry_run else board.id,
                })
                report['board_ids'].append(board.id)
        except Exception:
            savepoint.close(rollback=True)
            raise
        if dry_run:
            savepoint.close(rollback=True)
            report['board_ids'] = []
        else:
            savepoint.close(rollback=False)
        report['lines'] = self._import_report_lines(report)
        return report

    @api.model
    def _import_report_lines(self, report):
        lines = []
        for entry in report['dashboards']:
            lines.append(_("%(name)s: %(widgets)s widgets, %(filters)s filters",
                           **entry))
        lines += [_("Skipped: %s", text) for text in report['skipped']]
        lines += [_("Note: %s", text) for text in report['warnings']]
        return lines

    @api.model
    def _import_one(self, entry, report):
        def text(key, default=''):
            value = entry.get(key)
            return str(value)[:4096] if value not in (None, False) else default

        name = text('name')[:200].strip() or self.env._("Imported Dashboard")
        period = entry.get('period') or 'all'
        if period not in PERIOD_KEYS:
            report['warnings'].append(self.env._(
                "%(name)s: unknown period %(period)s, All Time used.",
                name=name, period=str(period)[:40]))
            period = 'all'
        refresh = str(entry.get('refresh_interval') or '0')
        if refresh not in dict(REFRESH_SELECTION):
            report['warnings'].append(self.env._(
                "%(name)s: unknown refresh interval, Never used.", name=name))
            refresh = '0'

        dates = {}
        for key in ('date_from', 'date_to'):
            value = entry.get(key)
            if value:
                try:
                    dates[key] = fields.Date.to_date(str(value)[:10])
                except ValueError:
                    report['warnings'].append(self.env._(
                        "%(name)s: %(value)s is not a date, left empty.",
                        name=name, value=str(value)[:20]))
        if dates.get('date_from') and dates.get('date_to') \
                and dates['date_from'] > dates['date_to']:
            report['warnings'].append(self.env._(
                "%(name)s: the first date is after the second, both left "
                "empty.", name=name))
            dates = {}

        # Older files have no icon, and a file from a newer version may name
        # one this database does not know: the default, without a warning.
        icon = entry.get('icon')
        if icon not in dict(ICON_SELECTION):
            icon = DEFAULT_ICON

        board = self._create_with_free_name({
            'name': name,
            'note': text('note'),
            'icon': icon,
            'period': period,
            **dates,
            'refresh_interval': refresh,
            'layout_compact': bool(entry.get('layout_compact', True)),
            'user_id': self.env.uid,
            'company_id': self.env.company.id,
            # Owner only until shared (decision D2): nobody sees a
            # half-configured dashboard by accident.
            'audience_user_ids': [Command.set([self.env.uid])],
        })

        Widget = self.env['dashboard.widget']
        created = 0
        for widget_entry in entry['widgets']:
            label = str(widget_entry.get('name') or '?')[:200] \
                if isinstance(widget_entry, dict) else '?'
            try:
                if not isinstance(widget_entry, dict):
                    raise UserError(self.env._("not a widget"))
                values = Widget._import_values(widget_entry, board,
                                               warnings=report['warnings'])
                with self.env.cr.savepoint():
                    Widget.create(values)
                created += 1
            except (UserError, ValidationError, ValueError, TypeError,
                    KeyError, psycopg2.Error) as error:
                # A definition from another database can name a model this one
                # has not installed. Importing the rest and saying which were
                # left out is more useful than refusing the whole file.
                reason = error.args[0] if getattr(error, 'args', None) else error
                report['skipped'].append('%s (%s)' % (label, reason))

        field_refs = self._import_filter_fields(entry, board, report)
        filters = 0
        for filter_entry in entry.get('filters') or []:
            if not isinstance(filter_entry, dict):
                continue
            filter_name = str(filter_entry.get('name') or self.env._("Filter"))[:200]
            model_name = str(filter_entry.get('model') or '')[:128]
            try:
                if model_name and model_name not in self.env:
                    raise UserError(self.env._("%(model)s is not installed here.",
                                      model=model_name))
                values = {
                    'board_id': board.id,
                    'name': filter_name,
                    'model_name': model_name or False,
                    'domain': str(filter_entry.get('domain') or '[]'),
                    'sequence': int(filter_entry.get('sequence') or 10),
                    'filter_group': str(filter_entry.get('group') or '')[:64] or False,
                    'default_active': bool(filter_entry.get('default_active')),
                }
                conditions = filter_entry.get('conditions')
                if conditions:
                    if not isinstance(conditions, list):
                        raise UserError(self.env._("conditions must be a list."))
                    translated = []
                    for condition in conditions:
                        if not isinstance(condition, dict) \
                                or condition.get('filter_field') not in field_refs:
                            raise UserError(self.env._(
                                "a condition names a filterable field that is "
                                "not in the file."))
                        translated.append({
                            'field_ref': field_refs[condition['filter_field']],
                            'operator': condition.get('operator'),
                            'value': condition.get('value')})
                    values.update(model_name=False, domain='[]',
                                  conditions=json.dumps(
                                      self.env['dashboard.filter']._normalise_conditions(
                                          board, translated)))
                with self.env.cr.savepoint():
                    self.env['dashboard.filter'].create(values)
                filters += 1
            except (UserError, ValidationError, ValueError, TypeError,
                    psycopg2.Error) as error:
                reason = error.args[0] if getattr(error, 'args', None) else error
                report['warnings'].append(self.env._(
                    "filter %(name)s left out (%(reason)s)",
                    name=filter_name, reason=reason))
        return board, created, filters

    @api.model
    def _import_filter_fields(self, entry, board, report):
        """Create the file's filterable fields; ``{name: id}`` of those made.

        A mapping onto a model or field this database lacks is left out with a
        note; a filterable field left with no mapping at all is not created.
        """
        refs = {}
        entries = entry.get('filter_fields') or []
        if not isinstance(entries, list):
            report['warnings'].append(self.env._("filter_fields is not a list."))
            return refs
        IrModel, IrFields = self.env['ir.model'], self.env['ir.model.fields']
        for field_entry in entries[:20]:
            if not isinstance(field_entry, dict):
                continue
            name = str(field_entry.get('name') or '')[:200].strip()
            if not name:
                continue
            mappings = []
            for mapping in field_entry.get('mappings') or []:
                model_name = mapping.get('model') if isinstance(mapping, dict) else None
                field_name = mapping.get('field') if isinstance(mapping, dict) else None
                found = IrFields._get(model_name, field_name) \
                    if isinstance(model_name, str) and isinstance(field_name, str) \
                    and model_name in self.env else None
                if not found:
                    report['warnings'].append(self.env._(
                        "filterable field %(name)s: %(model)s.%(field)s is not "
                        "here, left out.", name=name, model=str(model_name)[:128],
                        field=str(field_name)[:64]))
                    continue
                mappings.append(Command.create({
                    'model_id': IrModel._get_id(model_name),
                    'field_id': found.id,
                }))
            if not mappings:
                continue
            try:
                with self.env.cr.savepoint():
                    record = self.env['dashboard.filter.field'].create({
                        'board_id': board.id, 'name': name,
                        'sequence': int(field_entry.get('sequence') or 10)
                        if isinstance(field_entry.get('sequence'), int) else 10,
                        'mapping_ids': mappings,
                    })
                refs[name] = record.id
            except (UserError, ValidationError, ValueError, TypeError,
                    psycopg2.Error) as error:
                reason = error.args[0] if getattr(error, 'args', None) else error
                report['warnings'].append(self.env._(
                    "filterable field %(name)s left out (%(reason)s)",
                    name=name, reason=reason))
        return refs

    @api.model
    def _create_with_free_name(self, values):
        """Create a dashboard under ``values['name']`` or the first free variation.

        Importing a dashboard that is already here is the normal case, not an
        error: it is how somebody moves one from staging to production. The
        names the importer can see are skipped up front; one they cannot see
        (another team's dashboard) is found by the unique constraint, inside a
        savepoint, and the next name is tried. No sudo is needed to avoid it.
        """
        wanted = values['name']
        visible = {entry['name'] for entry in self.with_context(
            active_test=False).search_read(
                [('company_id', 'in', (False, self.env.company.id))], ['name'])}
        candidates = [wanted] + ['%s (%s)' % (wanted, n) for n in range(2, 100)]
        for candidate in candidates:
            if candidate in visible:
                continue
            try:
                with self.env.cr.savepoint(), mute_logger('odoo.sql_db'):
                    return self.create(dict(values, name=candidate))
            except psycopg2.errors.UniqueViolation:
                continue
        raise UserError(_("There are too many dashboards called %(name)s.",
                          name=wanted))

    @api.model
    def import_definition(self, definition, parent_menu_id=None):
        """Build a dashboard from an exported definition (1.0.0 entry point).

        ``parent_menu_id`` is accepted for compatibility and ignored: an import
        never creates a menu, and where a menu goes is not the caller's to say.
        """
        report = self.import_definitions(definition)
        return {'board_id': report['board_ids'][0] if report['board_ids'] else False,
                'board_ids': report['board_ids'],
                'skipped': report['skipped'],
                'warnings': report['warnings']}
