"""19.0.1.0.0 -> 19.0.1.1.0, after the new schema and data are loaded.

The steps follow spec section 6.2 and 6.3:

* M2  ``menu_published`` is true exactly where 1.0.0 had built a menu. Existing
      menus and actions are kept as they are, including parents the new policy
      would refuse; those are listed here and flagged by
      ``menu_outside_policy``.
* M3  Audiences are unchanged: ``group_ids`` keeps its table, the new user
      audience and editor lists start empty.
* M4  Designers who are not administrators could change every dashboard in
      1.0.0. They are made dashboard administrators so they keep exactly that
      (decision D1), and named in the log.
* M8  Widgets over models the new policy refuses are kept, and listed.
* M9  Field pointers and icons the new constraints would refuse are kept
      (constraints are not re-run on existing rows), and listed.
* M5  Widget display options start at values that keep 1.0.0's output:
      decimals automatic, no unit, legend automatic, refresh as the dashboard,
      higher is better, automatic order, no target. The period mode says what
      1.0.0 did implicitly: its own period where one was pinned, ignore where
      there is no date field, follow otherwise. Lists page by
      min(Groups Shown, 50), which is how many rows 1.0.0 showed.
* M6  A pinned "Between Two Dates" (1.0.0 had no dates for it) becomes the
      widget's own range, empty: unbounded, as before, and its subtitle now
      says "custom range not set". A dashboard whose default period is
      "Between Two Dates" keeps it, with no dates: unbounded, as before.
* M10 Every dashboard starts at layout revision 1.
* M7  Filters: no group and not on by default, so every filter still
      combines with AND and starts switched off, exactly as in 1.0.0.
      Personal filters keep their domain text and are evaluated through the
      one domain helper. No dashboard has filterable fields or drill-down
      levels yet, so every chart reads its own axis as before.
* M12 Menus follow everyone who may open the dashboard: every published
      dashboard gets its hidden menu group and the menu's groups are
      recomputed (audience groups, Dashboard Administrators and the menu
      group; the menu group alone for a dashboard of one company). Run last,
      after M2 and M4. Databases already on 19.0.1.1.0 get the same from
      ``data/dashboard_menu_sync.xml``, which runs on every update.
* 6.3 The noupdate trap: the four 1.0.0 rules that 1.1.0 replaces under new XML
      ids are deleted here, because an upgrade neither updates nor removes
      noupdate records on its own.
"""

import logging

from odoo import SUPERUSER_ID, api
from odoo.fields import Command

_logger = logging.getLogger(__name__)

REPLACED_RULES = (
    'rule_dashboard_widget_company',
    'rule_dashboard_filter_read',
    'rule_dashboard_filter_own',
    'rule_dashboard_filter_designer',
)


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    Board = env['dashboard.board'].with_context(active_test=False)

    # M2
    cr.execute("UPDATE dashboard_board SET menu_published = (menu_id IS NOT NULL)")
    Board.invalidate_model(['menu_published'])
    published = Board.search_count([('menu_published', '=', True)])
    outside = Board.search([('menu_outside_policy', '=', True)])
    _logger.info("kx_dashboard_designer: %s dashboards keep their menu", published)
    for board in outside:
        _logger.warning(
            "kx_dashboard_designer: dashboard %s (%s) keeps its menu under %s, "
            "which the 1.1.0 policy would not allow; only a dashboard "
            "administrator can change it",
            board.id, board.name, board.parent_menu_id.complete_name)

    # M3
    _logger.info("kx_dashboard_designer: %s dashboards restricted to groups, "
                 "audiences unchanged",
                 Board.search_count([('group_ids', '!=', False)]))

    # M4
    designer = env.ref('kx_dashboard_designer.group_dashboard_designer')
    admin = env.ref('kx_dashboard_designer.group_dashboard_admin')
    users = env['res.users'].with_context(active_test=False).search(
        [('all_group_ids', 'in', designer.ids)])
    promoted = users.filtered(lambda user: admin not in user.all_group_ids)
    if promoted:
        promoted.write({'group_ids': [Command.link(admin.id)]})
        _logger.warning(
            "kx_dashboard_designer: %s designers could change every dashboard "
            "in 1.0.0 and were made dashboard administrators to keep that: %s",
            len(promoted), ', '.join('%s (%s)' % (u.name, u.login) for u in promoted))

    # 6.3
    for name in REPLACED_RULES:
        rule = env.ref('kx_dashboard_designer.%s' % name, raise_if_not_found=False)
        if rule:
            rule.unlink()
            _logger.info("kx_dashboard_designer: removed 1.0.0 rule %s", name)

    # M8, M9
    from odoo.addons.kx_dashboard_designer.models import domain_tools
    from odoo.addons.kx_dashboard_designer.models.dashboard_widget import (
        FIELD_POINTERS, ICON_PATTERN,
    )
    widgets = env['dashboard.widget'].with_context(active_test=False).search([])
    for widget in widgets:
        reason = domain_tools.policy_refusal(env, widget.model_name)
        if reason:
            _logger.warning("kx_dashboard_designer: widget %s (%s) on board %s "
                            "is kept but will show: %s",
                            widget.id, widget.name, widget.board_id.id, reason)
        for name, types, role in FIELD_POINTERS:
            field = widget[name]
            if field and (field.model != widget.model_name or not field.store
                          or field.ttype not in types):
                _logger.warning("kx_dashboard_designer: widget %s (%s) has a "
                                "%s field the 1.1.0 checks would refuse: %s",
                                widget.id, widget.name, role, field.name)
        if widget.icon and not ICON_PATTERN.match(widget.icon):
            _logger.warning("kx_dashboard_designer: widget %s (%s) has an icon "
                            "that is not drawn any more: %r",
                            widget.id, widget.name, widget.icon)

    # M5, M6 - the ORM filled the new columns with their defaults when it added
    # them; this says so explicitly (a column added by hand before the upgrade
    # would otherwise keep NULLs) and then sets what 1.0.0 meant.
    cr.execute("""
        UPDATE dashboard_widget
           SET decimals = COALESCE(decimals, 'auto'),
               unit = COALESCE(unit, 'none'),
               legend = COALESCE(legend, 'auto'),
               refresh_interval = COALESCE(refresh_interval, 'inherit'),
               sort_order = COALESCE(sort_order, 'auto'),
               target_display = COALESCE(target_display, 'none'),
               higher_is_better = COALESCE(higher_is_better, TRUE),
               page_size = LEAST(GREATEST(COALESCE("limit", 12), 1), 50),
               period_mode = CASE
                   WHEN date_field_id IS NULL THEN 'ignore'
                   WHEN period = 'custom' THEN 'range'
                   WHEN period IS NOT NULL THEN 'preset'
                   ELSE 'follow' END
    """)
    _logger.info("kx_dashboard_designer: %s widgets given 1.0.0-equivalent "
                 "display options (M5)", cr.rowcount)
    cr.execute("SELECT count(*) FROM dashboard_widget WHERE period = 'custom'")
    pinned_custom = cr.fetchone()[0]
    cr.execute("SELECT count(*) FROM dashboard_board WHERE period = 'custom'")
    board_custom = cr.fetchone()[0]
    if pinned_custom or board_custom:
        _logger.info("kx_dashboard_designer: %s dashboards and %s widgets on "
                     "Between Two Dates without dates stay unbounded and now "
                     "say \"custom range not set\" (M6)", board_custom, pinned_custom)

    # M10
    cr.execute("UPDATE dashboard_board SET layout_revision = 1 "
               "WHERE layout_revision IS NULL OR layout_revision < 1")

    # M7 - filter groups and defaults (step C). The ORM created the columns
    # empty; stated explicitly so a column added by hand keeps no stray value.
    cr.execute("""
        UPDATE dashboard_filter
           SET default_active = FALSE
         WHERE default_active IS NULL OR default_active
    """)
    cr.execute("""
        UPDATE dashboard_filter SET filter_group = NULL
         WHERE filter_group IS NOT NULL
    """)
    cr.execute("SELECT count(*), count(user_id) FROM dashboard_filter")
    total, personal = cr.fetchone()
    _logger.info("kx_dashboard_designer: %s filters (%s personal) keep their "
                 "behaviour: no group, off by default (M7)", total, personal)

    # M12 - last: needs M2's menu_published and M4's administrators.
    count = env['dashboard.board']._sync_published_menus()
    _logger.info("kx_dashboard_designer: %s published menus now shown to "
                 "everyone who may open their dashboard (M12)", count)
