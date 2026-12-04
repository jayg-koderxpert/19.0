# Runs inside `odoo-bin shell` on a COPY of the upgraded database: uninstalls the
# module (and the wallboard module that depends on it) and checks that no menu
# points at a missing client action and that the module's tables are gone.
menu_groups = env['dashboard.board'].with_context(active_test=False).search(
    [('menu_group_id', '!=', False)]).menu_group_id.ids
mods = env['ir.module.module'].search([('name', 'in', ('kx_dashboard_designer',))])
mods.button_immediate_uninstall()
env.cr.execute("""
    SELECT m.id FROM ir_ui_menu m
     WHERE m.action LIKE 'ir.actions.client,%%'
       AND NOT EXISTS (SELECT 1 FROM ir_act_client a
                        WHERE a.id = split_part(m.action, ',', 2)::int)
""")
orphans = env.cr.fetchall()
env.cr.execute("""
    SELECT table_name FROM information_schema.tables
     WHERE table_name LIKE 'dashboard\\_%%'
""")
tables = env.cr.fetchall()
left = env['res.groups'].browse(menu_groups).exists().ids
print('DASHBOARD_DESIGNER_UNINSTALL orphans=%s tables=%s menu_groups=%s/%s left' % (
    orphans, tables, len(left), len(menu_groups)))
print('DASHBOARD_DESIGNER_UNINSTALL_%s' % (
    'PASS' if not orphans and not tables and menu_groups and not left else 'FAIL'))
env.cr.commit()
