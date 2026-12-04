"""Keep published dashboard menus in step with users and groups.

A dashboard's menu is shown to exactly the people who may open it
(``dashboard.board._menu_groups``). For a dashboard of one company that is a
list of people kept in a hidden group, and who belongs on it changes when
somebody is archived, joins or leaves a group, gains or loses the Dashboard
Administrator role or access to a company - none of which happens on the
dashboard. These two extensions only ask for a re-sync after Odoo has done its
own work; they change nothing Odoo does, and grant nothing.

The re-sync is cheap: one search for the published dashboards, one search of
users per dashboard, and a write only where membership really changed. Writes
made by the re-sync itself carry ``MENU_SYNC_CONTEXT`` and do not re-enter it.
"""

from odoo import api, fields, models

from .dashboard_board import MENU_SYNC_CONTEXT

#: res.users fields that can change who may open a dashboard.
USER_FIELDS = frozenset({'active', 'group_ids', 'company_ids', 'company_id',
                         'share'})
#: res.groups fields that can change who is in a group.
GROUP_FIELDS = frozenset({'user_ids', 'all_user_ids', 'implied_ids',
                          'implied_by_ids'})


def _resync(env):
    if not env.context.get(MENU_SYNC_CONTEXT):
        env['dashboard.board']._sync_published_menus()


class ResUsers(models.Model):
    _inherit = 'res.users'

    @api.model_create_multi
    def create(self, vals_list):
        users = super().create(vals_list)
        _resync(self.env)
        return users

    def write(self, vals):
        result = super().write(vals)
        if USER_FIELDS & vals.keys():
            _resync(self.env)
        return result


class ResGroups(models.Model):
    _inherit = 'res.groups'

    # No column: the inverse of dashboard.board.menu_group_id, so the Shared
    # With Groups picker can leave dashboards' menu groups out (a string
    # domain on the board). Searched without record rules, so a designer's
    # picker leaves out the menu groups of dashboards they cannot read too.
    dashboard_menu_board_ids = fields.One2many(
        'dashboard.board', 'menu_group_id', string='Dashboard Menu Of',
        context={'active_test': False}, bypass_search_access=True)

    @api.model_create_multi
    def create(self, vals_list):
        groups = super().create(vals_list)
        if any(GROUP_FIELDS & vals.keys() for vals in vals_list):
            _resync(self.env)
        return groups

    def write(self, vals):
        result = super().write(vals)
        if GROUP_FIELDS & vals.keys():
            _resync(self.env)
        return result

    def unlink(self):
        result = super().unlink()
        _resync(self.env)
        return result
